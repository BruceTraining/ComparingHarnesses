/**
 * stub_channel_server.ts: a stand-in for Anthropic's Discord channel server, for tests.
 *
 * It speaks the same MCP protocol as the real server: it pushes inbound messages as
 * "notifications/claude/channel" and it offers reply, react, and edit_message tools.
 * Instead of Discord, it reads inbound messages from STUB_INBOX (one per line,
 * "user_id|user|chat_id|text") and appends every tool call that it accepts to STUB_OUTBOX.
 */
import { appendFileSync, existsSync, readFileSync } from "node:fs";
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { CallToolRequestSchema, ListToolsRequestSchema } from "@modelcontextprotocol/sdk/types.js";

const INBOX = process.env.STUB_INBOX ?? "/tmp/stub_inbox.txt";
const OUTBOX = process.env.STUB_OUTBOX ?? "/tmp/stub_outbox.txt";
let seen = 0; // number of inbox lines already delivered
let nextId = 1000;

const server = new Server({ name: "discord", version: "stub" }, {
	capabilities: { tools: {}, experimental: { "claude/channel": {} } },
});

const tools = [
	{ name: "reply", description: "Send to a channel", inputSchema: { type: "object", properties: {
		chat_id: { type: "string" }, text: { type: "string" }, reply_to: { type: "string" } }, required: ["chat_id", "text"] } },
	{ name: "react", description: "Add an emoji reaction", inputSchema: { type: "object", properties: {
		chat_id: { type: "string" }, message_id: { type: "string" }, emoji: { type: "string" } }, required: ["chat_id", "message_id", "emoji"] } },
	{ name: "edit_message", description: "Edit a message the bot sent", inputSchema: { type: "object", properties: {
		chat_id: { type: "string" }, message_id: { type: "string" }, text: { type: "string" } }, required: ["chat_id", "message_id", "text"] } },
];
server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools }));
server.setRequestHandler(CallToolRequestSchema, async (req) => {
	const chat = String(req.params.arguments?.chat_id);  // a chat that starts with "blocked" gets the real server's kind of refusal
	if (chat.startsWith("blocked")) return { content: [{ type: "text", text: `${req.params.name} failed: channel ${chat} is not allowlisted` }], isError: true };
	const id = String(nextId++);
	appendFileSync(OUTBOX, JSON.stringify({ tool: req.params.name, args: req.params.arguments, sent_id: id }) + "\n");
	return { content: [{ type: "text", text: `sent ${id}` }] };
});

async function main() {
	await server.connect(new StdioServerTransport());
	for (const ev of ["end", "close"]) process.stdin.on(ev, () => process.exit(0));  // like Anthropic's server: when the gateway goes, the stub goes too
	process.stderr.write("stub channel: connected (no Discord, reading " + INBOX + ")\n");
	setInterval(() => {
		if (!existsSync(INBOX)) return;
		const lines = readFileSync(INBOX, "utf8").split("\n").filter(Boolean);
		while (seen < lines.length) {
			const [user_id, user, chat_id, ...rest] = lines[seen++].split("|");
			void server.notification({
				method: "notifications/claude/channel",
				params: { content: rest.join("|"), meta: { chat_id, message_id: String(nextId++), user, user_id, ts: new Date().toISOString() } },
			});
		}
	}, 500);
}
main();
