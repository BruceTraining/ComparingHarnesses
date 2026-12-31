/**
 * home_gateway.ts: the Home Gateway, a micro gateway for the Intelligent Home on Pi.
 *
 * OpenClaw and Hermes ship a gateway: one (1) long-running program that keeps the chat connection open, runs the
 * agent, keeps the schedule, and holds the state. Pi ships none, so the home gets a small one of its own, in 3 files:
 *   discord_channel.ts   everything that talks to Anthropic's Discord channel server
 *   pi_agent.ts          the Pi agent session, run as a library inside this process
 *   home_gateway.ts      this file: it starts both, hands the owner's messages to the agent one at a time,
 *                        answers the owner's ! commands, keeps the gateway's state, and opens a Unix socket so
 *                        that the jobs (the heartbeat, the weekly summary, the mail watcher) can speak on Discord too.
 * The schedule and the mail door live elsewhere, in launchd and in the mail watcher (Part 2 has the whole map).
 *
 * The delivery rule: the model owns delivery and replies with discord_reply. If a turn ends without a reply that
 * got through, the gateway posts the final text itself, so the owner is never left in silence.
 */
import { chmodSync, existsSync, mkdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { homedir } from "node:os";
import { join } from "node:path";
import * as discord from "./discord_channel.ts";
import * as pi from "./pi_agent.ts";

// Configuration comes from the environment: the plist in Part 9 sets it, and the wrapper adds the secrets.
const HOME_DIR = process.env.HOME_DIR ?? join(homedir(), "pi-intelligent-home");
const OWNER_ID = process.env.DISCORD_OWNER_ID ?? "";  // the owner's Discord snowflake, and the only person that the home answers
const RESTART_AT_TOKENS = Number(process.env.HOME_RESTART_AT_TOKENS ?? 150000);
const STATE_FILE = join(HOME_DIR, "run", "gateway-state.json");
const SOCKET = (process.env.HOME_GATEWAY_SOCKET = join(HOME_DIR, "run", "gateway.sock"));  // home-tools.ts, which Pi loads into this process, reads it too
// The model's tools, read by home-tools.ts: 5 from the Home Database, and the 3 Discord tools, which HOME_DISCORD_TOOLS switches on.
Object.assign(process.env, { HOME_DISCORD_TOOLS: "1", HOME_TOOLS_ALLOW: "mcp__home_db__spend_on,mcp__home_db__bill_trend,mcp__home_db__query_sql,mcp__home_db__export_csv,mcp__home_db__add_note,discord_reply,discord_react,discord_edit" });
const log = (msg: string) => console.log(`${new Date().toISOString()} ${msg}`);

// The gateway's state: the owner's DM (learned from the owner's first message) and the name of the current session.
mkdirSync(join(HOME_DIR, "run"), { recursive: true }); chmodSync(join(HOME_DIR, "run"), 0o700);  // the socket lives here, so only the home user gets in
const state: { ownerChat?: string; session?: string } = (() => { try { return JSON.parse(readFileSync(STATE_FILE, "utf8")); }
	catch { return existsSync(STATE_FILE) ? { session: `home-discord-${Date.now()}` } : {}; } })();  // damaged: a fresh session, not the first one
const save = () => { writeFileSync(STATE_FILE + ".tmp", JSON.stringify(state)); renameSync(STATE_FILE + ".tmp", STATE_FILE); };  // written whole, like access.json

/** Speak on Discord. The chat id "owner" stands for the owner's DM, so the jobs never need to know it. */
async function speak(tool: "reply" | "react" | "edit_message", args: Record<string, unknown>) {
	const chat_id = args.chat_id === "owner" ? state.ownerChat : args.chat_id;
	if (!chat_id) throw new Error("no owner DM known yet: the owner must DM the home once");
	return discord.send(tool, { ...args, chat_id });
}

/** Start (or continue) a Pi session, and remember its name, so that a restart continues it and not the first one. */
async function startPi(name = state.session ?? "home-discord") {
	state.session = await pi.startSession(name); save();
}

// Messages are handled one at a time, in order, and the first ones wait behind the start of the session.
let chain: Promise<unknown> = Promise.resolve();
function handleInbound(m: discord.InboundMessage) {
	chain = chain.then(async () => {
		const { chat_id, message_id, user, user_id } = m.meta;
		if (user_id !== OWNER_ID) return log(`ignored a message from ${user}`);  // the allowlist stops strangers first; this is the second lock
		if (!state.ownerChat) { state.ownerChat = chat_id; save(); }
		if (m.content.startsWith("!")) return ownerCommand(m.content, chat_id).catch((err) => {
			log(`command failed: ${err.message}`); return speak("reply", { chat_id, text: "That command failed. The log has the details." }); });
		log(`message from ${user} in ${chat_id}: ${m.content.slice(0, 60)}`);
		try {
			const { text, tools } = await pi.runTurn(`<channel chat_id="${chat_id}" message_id="${message_id}" user="${user}">${m.content}</channel>`);
			if (!tools.includes("discord_reply")) await speak("reply", { chat_id, text: text || "The home could not answer that one." });
			const { tokens } = pi.status();
			if (tokens > RESTART_AT_TOKENS) { log(`session at ${tokens} tokens, starting a fresh one`); await pi.stopSession(); await startPi(`home-discord-${Date.now()}`); }
		} catch (err: any) {
			log(`turn failed: ${err.message}`);  // no error line when the model's own reply already went out
			if (!err.tools?.includes("discord_reply")) await speak("reply", { chat_id, text: "The home hit an error and could not answer. The log has the details." });
		}
	}).catch((err) => log(`handler failed: ${err.message}`));
}

/** The owner's 3 commands. Anything else that starts with ! is ignored on purpose. */
async function ownerCommand(cmd: string, chat_id: string) {
	const [name, ...rest] = cmd.slice(1).split(" ");
	if (name === "status") { const s = pi.status(); return speak("reply", { chat_id, text: `session ${s.id}, ${s.messages} messages, model ${s.model}, last context ${s.tokens} tokens` }); }
	if (name === "new") { await pi.stopSession(); await startPi(`home-discord-${Date.now()}`); return speak("reply", { chat_id, text: "Fresh session started." }); }
	if (name === "think") { let text = "", tools: string[] = [];  // the finally brings the daily model back, even when the switch or the turn fails
		try { await pi.useModel(pi.THINKER); ({ text, tools } = await pi.runTurn(`<channel chat_id="${chat_id}" user="owner">${rest.join(" ")}</channel>`)); }
		catch (err: any) { tools = err.tools ?? []; log(`think failed: ${err.message}`); } finally { await pi.useModel(pi.MODEL); }
		if (!tools.includes("discord_reply")) await speak("reply", { chat_id, text: text || "The thinker could not answer that one." }); }
}

// The socket that home-tools.ts and the jobs talk to: one (1) JSON line in, one (1) JSON line out.
if (existsSync(SOCKET)) unlinkSync(SOCKET);
createServer((sock) => {
	let buf = ""; sock.on("error", () => {});  // a client that hangs up before it reads the answer must not end the gateway
	sock.on("data", async (d) => { buf += d.toString(); if (!buf.includes("\n")) return;
		try { const req = JSON.parse(buf.trim());  // inside the try, so a line that is not JSON gets an error back and nothing else
			const tool = ({ reply: "reply", react: "react", edit: "edit_message" } as const)[req.op as "reply" | "react" | "edit"];
			if (!tool) throw new Error(`unknown op ${req.op}`);
			const { op: _op, ...args } = req; sock.end(JSON.stringify({ ok: true, result: await speak(tool, args) }) + "\n");
		} catch (err: any) { log(`socket: ${err.message}`); sock.end(JSON.stringify({ ok: false, error: err.message }) + "\n"); } });
}).listen(SOCKET);

// Start everything, in this order: the allowlist, Anthropic's server (which takes the token away), and then Pi.
if (!OWNER_ID) { log("DISCORD_OWNER_ID is not set, and the owner is the only person that the home answers"); process.exit(1); }
discord.allowOnly(OWNER_ID);
for (const sig of ["SIGINT", "SIGTERM"] as const) process.on(sig, async () => { log("stopping"); discord.quiet(); await pi.stopSession(); process.exit(0); });
await discord.connect();
chain = startPi();
discord.onMessage(handleInbound);
await chain;
log(`home gateway up: socket ${SOCKET}, owner ${OWNER_ID}, restart at ${RESTART_AT_TOKENS} tokens`);
