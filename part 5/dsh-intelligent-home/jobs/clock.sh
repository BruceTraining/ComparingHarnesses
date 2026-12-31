#!/bin/sh
# com.dsh.heartbeat and com.dsh.weekly: run 1 clock job 1 time, and exit (Part 13). launchd starts this
# script on a schedule, with the job's name as its only argument, so it needs no supervisor loop.
JOB="${1:?usage: clock.sh heartbeat|weekly}"
HOME_DIR="${HOME_DIR:-$HOME/dsh-intelligent-home}"
: "${HOME_OWNER_ID:?set HOME_OWNER_ID in the plist}"
cd "$HOME_DIR" || exit 78

. "$HOME_DIR/jobs/secrets.sh"
OPENROUTER_API_KEY="$(secret 'OpenRouter home')" || exit 78
export OPENROUTER_API_KEY HOME_DIR
OP_TOKEN="$OP_SERVICE_ACCOUNT_TOKEN"; unset OP_SERVICE_ACCOUNT_TOKEN   # kept in this shell only, for later

/opt/homebrew/bin/uv run --locked clock.py "$JOB"; status=$?   # any news for the owner lands in run/outbox.jsonl
[ -s run/outbox.jsonl ] || exit $status       # a quiet run: no Discord, and no second read from 1Password

export OP_SERVICE_ACCOUNT_TOKEN="$OP_TOKEN"
DISCORD_BOT_TOKEN="$(secret 'Discord bot')" || exit 78
export DISCORD_BOT_TOKEN; unset OP_SERVICE_ACCOUNT_TOKEN
/opt/homebrew/bin/uv run --locked clock.py deliver || status=1
exit $status
