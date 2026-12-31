/**
 * home-tools.ts: the Intelligent Home's own Pi extension.
 *
 * Two (2) jobs, both small:
 *   1. The 3 Discord tools (discord_reply, discord_react, discord_edit). Pi never finds the Discord token in
 *      its environment. Each tool sends a JSON line to the Home Gateway over a Unix socket, and the gateway's
 *      Discord code does the talking. Think of it as a remote interface: the model calls a method, and the
 *      gateway does the work (for the gateway's own session, that's the very same process).
 *   2. A tool_call allowlist. The built-in tools are already off, and this is the second lock:
 *      any tool name that is not in HOME_TOOLS_ALLOW is blocked before it runs.
 *
 * Environment (set by the Home Gateway, or by the launchd job that starts Pi):
 *   HOME_GATEWAY_SOCKET  path of the gateway's Unix socket (default ~/pi-intelligent-home/run/gateway.sock)
 *   HOME_TOOLS_ALLOW     comma-separated tool names the agent may call
 *   HOME_DISCORD_TOOLS   "1" to register the 3 Discord tools (the reader never gets them)
 */
import { connect } from "node:net";
import { homedir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

const SOCKET = process.env.HOME_GATEWAY_SOCKET ?? join(homedir(), "pi-intelligent-home", "run", "gateway.sock");
const ALLOW = new Set((process.env.HOME_TOOLS_ALLOW ?? "").split(",").map((s) => s.trim()).filter(Boolean));

/** Send a JSON request to the Home Gateway and wait for its JSON reply (a tiny RPC over a socket). */
function askGateway(request: Record<string, unknown>): Promise<Record<string, any>> {
	return new Promise((resolve, reject) => {
		const socket = connect(SOCKET);
		let data = "";
		socket.setTimeout(15000, () => { socket.destroy(); reject(new Error("the Home Gateway did not answer in 15s")); });
		socket.on("connect", () => socket.write(JSON.stringify(request) + "\n"));
		socket.on("data", (chunk) => { data += chunk.toString(); if (data.includes("\n")) socket.end(); });
		socket.on("error", reject);
		socket.on("close", () => { try { resolve(JSON.parse(data.trim())); } catch (e) { reject(e); } });
	});
}

/** Wrap the gateway's answer as a tool result the model can read. A refusal is marked as an error, so nobody takes it for a delivery. */
function toolResult(answer: Record<string, any>) {
	const text = answer.ok ? String(answer.result ?? "ok") : `the Home Gateway refused: ${answer.error}`;
	return { content: [{ type: "text" as const, text }], details: answer, isError: !answer.ok };
}

export default function (pi: ExtensionAPI) {
	// Lock 2: the allowlist. Lock 1 is that the built-in tools were never loaded.
	pi.on("tool_call", async (event) => {
		if (ALLOW.size > 0 && !ALLOW.has(event.toolName)) {
			return { block: true, reason: `Tool ${event.toolName} is not on this agent's allowlist` };
		}
		return undefined;
	});

	if (process.env.HOME_DISCORD_TOOLS !== "1") return;

	pi.registerTool({
		name: "discord_reply",
		label: "Discord reply",
		description: "Send your answer to the owner on Discord. chat_id comes from the <channel> tag of the message you are answering; use \"owner\" to reach the owner's DM.",
		parameters: Type.Object({
			chat_id: Type.String({ description: "Discord channel id from the <channel> tag, or \"owner\"" }),
			text: Type.String({ description: "The message to send, in plain sentences" }),
			reply_to: Type.Optional(Type.String({ description: "Message id to thread under" })),
		}),
		async execute(_id, params) {
			return toolResult(await askGateway({ op: "reply", ...params }));
		},
	});

	pi.registerTool({
		name: "discord_react",
		label: "Discord reaction",
		description: "Add one emoji reaction to a message, for example a check mark when a note is saved.",
		parameters: Type.Object({
			chat_id: Type.String(), message_id: Type.String(),
			emoji: Type.String({ description: "A single Unicode emoji" }),
		}),
		async execute(_id, params) {
			return toolResult(await askGateway({ op: "react", ...params }));
		},
	});

	pi.registerTool({
		name: "discord_edit",
		label: "Discord edit",
		description: "Edit a message the home sent earlier, for example to replace 'working on it' with the result.",
		parameters: Type.Object({
			chat_id: Type.String(), message_id: Type.String(), text: Type.String(),
		}),
		async execute(_id, params) {
			return toolResult(await askGateway({ op: "edit", ...params }));
		},
	});
}
