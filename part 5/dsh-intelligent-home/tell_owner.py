#!/usr/bin/env python3
"""tell_owner.py: send one Discord direct message to the owner, and do nothing else.

The watcher and the scheduled jobs use it, so an alert never depends on the bridge being up.
It needs no Discord library: 2 plain HTTPS calls open the DM channel and post the message.

Environment:  DISCORD_BOT_TOKEN (from 1Password)   HOME_OWNER_ID (your numeric Discord user ID)
By hand:      uv run tell_owner.py "The home says hello."
"""
import json
import os
import sys
import urllib.request

API = os.environ.get("DISCORD_API", "https://discord.com/api/v10")
LIMIT = 1900  # Discord refuses a message longer than 2,000 characters, so we cut below that


def post(path: str, payload: dict) -> dict:
    request = urllib.request.Request(
        API + path, data=json.dumps(payload).encode(), method="POST",
        headers={"Authorization": "Bot " + os.environ["DISCORD_BOT_TOKEN"],
                 "Content-Type": "application/json",
                 "User-Agent": "DiscordBot (https://example.com/dsh-intelligent-home, 1.0)"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def send(text: str) -> int:
    """DM the owner. Returns how many messages went out (a long text is cut into pieces)."""
    channel = post("/users/@me/channels", {"recipient_id": os.environ["HOME_OWNER_ID"]})
    pieces = [text[i:i + LIMIT] for i in range(0, len(text), LIMIT)] or ["(empty message)"]
    for piece in pieces:  # no mention in the text may ping anybody, and no link in it gets a preview (flag 4)
        post(f"/channels/{channel['id']}/messages", {"content": piece, "allowed_mentions": {"parse": []}, "flags": 4})
    return len(pieces)


if __name__ == "__main__":
    print(f"sent {send(' '.join(sys.argv[1:]) or sys.stdin.read())} message(s) to the owner")
