#!/usr/bin/env python3
"""home_bridge.py: the Intelligent Home's Discord door, for the DeepSeek Harness.

OpenClaw and Hermes shipped a Discord channel. dsh ships no chat channel at all, so this small
program is the door: it keeps one connection to Discord open, accepts a direct message from
exactly one person (the owner), runs dsh once for that message, and sends the answer back.

For a Java developer: discord.Client is an event loop with callbacks. on_message() below is the
listener, `async def` marks a method that may wait without blocking the loop, and `await` is
where it waits.

Environment (launchd sets it; the secrets come from 1Password through jobs/secrets.sh):
  DISCORD_BOT_TOKEN    the bot's token            HOME_OWNER_ID   your numeric Discord user ID
  OPENROUTER_API_KEY   the home's own key
"""
import asyncio
import datetime
import json
import os

import discord                      # the discord.py library, pinned in pyproject.toml and uv.lock

from dsh_run import HOME_DIR, ask   # one headless dsh run, with a time limit and one retry

OWNER_ID = int(os.environ["HOME_OWNER_ID"])
STATE = os.path.join(HOME_DIR, "run", "discord_session.json")
LIMIT = 1900                        # Discord refuses a message longer than 2,000 characters
one_at_a_time = asyncio.Lock()      # dsh refuses a second run on a session that is still busy


def log(msg: str) -> None:
    print(f"{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')} {msg}", flush=True)


def todays_session() -> str:
    """The session ID of today's conversation, or '' when the day's first message has not come yet.
    A new day starts a new session, so no conversation grows for weeks and gets expensive."""
    try:
        state = json.load(open(STATE))
    except (OSError, ValueError):
        return ""
    return state["session_id"] if state.get("day") == datetime.date.today().isoformat() else ""


def remember_session(session_id: str) -> None:
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump({"day": datetime.date.today().isoformat(), "session_id": session_id}, open(STATE, "w"))


def accepted(message) -> bool:
    """The door's only rule: a direct message (never a server channel), from a human, who is the owner."""
    is_dm = message.guild is None and isinstance(message.channel, discord.DMChannel)
    return is_dm and not message.author.bot and message.author.id == OWNER_ID


async def answer(text: str) -> str:
    """Run dsh for one message and return the text to send back. No Discord in here, so it is easy to test."""
    if not text.strip():
        return "I can only read text, so please type your question."  # a photo with no words, for example
    async with one_at_a_time:
        session = todays_session()
        result = await asyncio.to_thread(ask, "home", text, session)  # ask() blocks, so it gets a thread
        if result.ok:
            remember_session(result.session_id)
            return result.final.strip() or "(I had nothing to say to that.)"
        if session:  # a broken session must not block the door; the next message starts a new one
            remember_session("")
    log(f"dsh failed: {result.error}")
    fresh = " I also started a new conversation, so tell me again what we were talking about." if session else ""
    return f"I could not answer that ({result.error}). Please ask me again.{fresh}"


intents = discord.Intents.none()
intents.dm_messages = True          # direct messages only; this bot never listens in a server
client = discord.Client(intents=intents)


@client.event
async def on_ready():
    log(f"connected to Discord as {client.user}; the owner is {OWNER_ID}")


@client.event
async def on_message(message):
    if not accepted(message):
        if message.guild is None and not message.author.bot:
            log(f"ignored a direct message from {message.author.id}, who is not the owner")
        return
    log(f"owner asked: {message.content[:80]!r}")
    async with message.channel.typing():  # the "home is typing" indicator while dsh runs
        reply = await answer(message.content)
    for i in range(0, len(reply), LIMIT):
        await message.channel.send(reply[i:i + LIMIT])
    log(f"answered with {len(reply)} characters")


if __name__ == "__main__":
    client.run(os.environ["DISCORD_BOT_TOKEN"])
