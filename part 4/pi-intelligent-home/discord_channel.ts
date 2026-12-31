/**
 * discord_channel.ts: the Discord part of the Home Gateway. Everything that talks to Anthropic's Discord
 * channel server lives in this file, and after connect(), the Discord token is gone from process.env.
 *
 * Anthropic's server is an MCP server that Claude Code normally starts. Here the gateway starts it as a child
 * process and acts as its MCP client: the server pushes each inbound message to us as a notification
 * ("notifications/claude/channel"), and we call its reply, react, and edit_message tools to answer.
 * Think of this file as a small adapter class that hides one (1) API behind 4 methods.
 */
import { mkdirSync, renameSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { z } from "zod";

const HOME_DIR = process.env.HOME_DIR ?? join(homedir(), "pi-intelligent-home");
const SERVER_CMD = (process.env.DISCORD_SERVER_CMD ?? "bun server.ts").split(" ");
const SERVER_DIR = process.env.DISCORD_SERVER_DIR ?? join(HOME_DIR, "discord-server");
const STATE_DIR = process.env.DISCORD_STATE_DIR ?? join(HOME_DIR, "discord-state");

// The shape of 1 inbound message, checked at runtime (zod plays the part of a Java record plus its validation).
const ChannelNotification = z.object({
	method: z.literal("notifications/claude/channel"),
	params: z.object({ content: z.string(), meta: z.object({ chat_id: z.string(), message_id: z.string(),
		user: z.string(), user_id: z.string() }).passthrough() }),
});
export type InboundMessage = z.infer<typeof ChannelNotification>["params"];

const client = new Client({ name: "home_gateway", version: "1.0.0" });

/** Write the server's allowlist: the owner, and nobody else. The server re-reads this file on every message. */
export function allowOnly(ownerId: string) {
	const file = join(STATE_DIR, "access.json");
	const access = { dmPolicy: "allowlist", allowFrom: [ownerId], groups: {}, pending: {} };  // "allowlist": a stranger gets no answer, not even a pairing code
	mkdirSync(STATE_DIR, { recursive: true, mode: 0o700 });
	writeFileSync(file + ".tmp", JSON.stringify(access, null, 2) + "\n", { mode: 0o600 });
	renameSync(file + ".tmp", file);  // written whole, the way the server writes it, so the server never reads half a file
}

/** Start Anthropic's server and hand it the Discord token. After this call, the token is gone from process.env. */
export async function connect() {
	await client.connect(new StdioClientTransport({ command: SERVER_CMD[0], args: SERVER_CMD.slice(1), cwd: SERVER_DIR,  // its messages (a failed login, say) go to our log
		env: { ...process.env, OPENROUTER_API_KEY: undefined } as Record<string, string>, stderr: "inherit" }));  // the Discord token, but no OpenRouter key
	delete process.env.DISCORD_BOT_TOKEN;  // the server holds it now, so Pi, which the gateway starts next, finds none in process.env
	client.onclose = () => { console.log(`${new Date().toISOString()} the Discord channel server stopped, so the gateway stops too`); process.exit(1); };  // the wrapper starts both again
}

/** Before a planned stop: the server is about to go too, and that's no reason to log a fault. */
export function quiet() { client.onclose = undefined; }

/** From now on, hand every inbound message to the handler (a listener, in Java terms). */
export function onMessage(handler: (message: InboundMessage) => void) {
	client.setNotificationHandler(ChannelNotification, (n) => handler(n.params));
}

/** Call one of the server's tools and return its answer. A failure comes back marked isError, and becomes an exception here. */
export async function send(tool: "reply" | "react" | "edit_message", args: Record<string, unknown>) {
	const result: any = await client.callTool({ name: tool, arguments: args });
	if (result?.isError) throw new Error(result.content?.[0]?.text ?? `${tool} failed`);
	return result?.content?.[0]?.text ?? "ok";
}
