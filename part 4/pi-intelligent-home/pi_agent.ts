/**
 * pi_agent.ts: the agent part of the Home Gateway. Pi runs here as a library, inside the gateway's own Node
 * process, through createAgentSession() from Pi's SDK (think of a JAR on your classpath, rather than a second
 * program at the other end of a pipe). This file knows nothing about Discord.
 *
 * The gateway calls 5 functions: startSession, stopSession, runTurn, useModel, and status.
 */
import { homedir } from "node:os";
import { join } from "node:path";
import { type AgentSession, createAgentSession, createMcpExtension, DefaultResourceLoader, ModelRuntime, SessionManager, SettingsManager } from "@earendil-works/pi-coding-agent";

const HOME_DIR = process.env.HOME_DIR ?? join(homedir(), "pi-intelligent-home");
const AGENT_DIR = (process.env.PI_CODING_AGENT_DIR ??= join(homedir(), ".pi-home"));  // Pi's MCP extension finds mcp.json through this variable, so it must be set
const PROVIDER = process.env.HOME_PROVIDER ?? "openrouter";
const bare = (slug: string) => slug.replace(new RegExp(`^${PROVIDER}/(?=.+/)`), "");  // "openrouter/qwen/x" becomes "qwen/x", the id in Pi's catalog; "openrouter/auto" stays
export const MODEL = bare(process.env.HOME_MODEL ?? "qwen/qwen3.8-flash");       // the daily model
export const THINKER = bare(process.env.HOME_THINKER ?? "moonshotai/kimi-k3");  // the hard-reasoning model, for !think
const log = (msg: string) => console.log(`${new Date().toISOString()} ${msg}`);

let models: ModelRuntime | undefined;  // Pi's model catalog, plus auth.json and models.json from the agent directory
let session: AgentSession | undefined;
let lastTokens = 0;                     // the size of the last prompt in tokens (the cached part too), for the rollover rule

/** Look a model up in Pi's catalog. The catalog is built on first use, so no Pi function runs before the gateway asks. */
async function model(id: string) {
	models ??= await ModelRuntime.create();
	return models.getModel(PROVIDER, id) ?? Promise.reject(new Error(`Model not found: ${PROVIDER}/${id}`));
}

/** Open the session with this name (a restart finds its file again), or create it. Returns the session's name. */
export async function startSession(id: string) {
	const settings = SettingsManager.create(HOME_DIR, AGENT_DIR, { projectTrusted: false });  // like print mode by default: a .pi/ folder in the home folder gets no say
	const resources = new DefaultResourceLoader({ cwd: HOME_DIR, agentDir: AGENT_DIR, settingsManager: settings, extensionFactories: [createMcpExtension()],
		appendSystemPrompt: ["SOUL.md", "IDENTITY.md", "USER.md", "MEMORY.md"].map((f) => join(HOME_DIR, f)) });
	await resources.reload();  // finds SYSTEM.md, AGENTS.md, and extensions/home-tools.ts, the same files that the pi command finds
	const daily = await model(MODEL), file = SessionManager.findById(HOME_DIR, id);
	({ session } = await createAgentSession({ cwd: HOME_DIR, agentDir: AGENT_DIR, modelRuntime: models, model: daily, settingsManager: settings,
		resourceLoader: resources, noTools: "builtin", sessionManager: file ? SessionManager.open(file) : SessionManager.create(HOME_DIR, undefined, { id }) }));
	await session.bindExtensions({});  // starts the extensions, and with them the Home Database server from mcp.json
	lastTokens = 0;
	session.subscribe((e) => { if (e.type !== "message_end" || e.message.role !== "assistant") return;
		const u = e.message.usage; lastTokens = (u ? u.input + u.cacheRead + u.cacheWrite : 0) || lastTokens;  // input alone leaves out the cached part
		if (e.message.errorMessage) log(`model error: ${e.message.errorMessage}`); });
	log(`pi session ${session.sessionId}, model ${PROVIDER}/${session.model?.id}`);
	return session.sessionId;
}

/** Close the session. The shutdown event stops its MCP servers, which dispose() alone would leave running. */
export async function stopSession() {
	if (!session) return;
	await session.extensionRunner.emit({ type: "session_shutdown", reason: "quit" });
	session.dispose(); session = undefined;
}

/** A prompt goes in, and a turn comes out: the model's final text, and the names of the tools that ran without an error. */
export async function runTurn(prompt: string) {
	const s = session; if (!s) throw new Error("no Pi session: send !new, or restart the gateway");
	let text = ""; const tools: string[] = []; let timer: NodeJS.Timeout | undefined;
	const off = s.subscribe((e) => {
		if (e.type === "message_update" && e.assistantMessageEvent.type === "text_delta") text += e.assistantMessageEvent.delta;
		if (e.type === "tool_execution_end" && !e.isError) tools.push(e.toolName);  // a reply that Discord refused doesn't count
	});
	const turn = s.prompt(prompt); turn.catch(() => {});  // handled here as well, so a turn that fails after the timeout can't end the gateway
	try { await Promise.race([turn, new Promise((_, no) => { timer = setTimeout(() => no(new Error("Timeout after 180 seconds")), 180000); })]); }
	catch (err: any) { if (/^Timeout/.test(err.message)) await Promise.race([s.abort().catch(() => {}), new Promise((done) => setTimeout(done, 10000))]);
		throw Object.assign(err, { tools }); }  // abort() waits until Pi is idle (10 seconds at most), and the caller learns which tools already ran
	finally { clearTimeout(timer); off(); }
	return { text: text.trim(), tools };
}

/** Switch the live session to another model, for example the thinker for a single turn. */
export async function useModel(id: string) { await session!.setModel(await model(id)); }

/** What !status reports. */
export function status() {
	return { id: session?.sessionId ?? "none", messages: session?.messages.length ?? 0, model: session?.model?.id ?? "none", tokens: lastTokens };
}
