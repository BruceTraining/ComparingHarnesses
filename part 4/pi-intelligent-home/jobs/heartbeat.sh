#!/bin/sh
# com.pi.heartbeat: run the standing orders once, one run at a time, and stay quiet when all is well.
# launchd starts this every 60 minutes. The lock is a directory, because mkdir is atomic on macOS.
HOME_DIR="${HOME_DIR:-$HOME/pi-intelligent-home}"
LOCK="$HOME_DIR/run/heartbeat.lock"
find "$LOCK" -maxdepth 0 -mmin +120 -exec rmdir {} \; 2>/dev/null  # a lock older than 2 hours was left behind by a power cut
mkdir "$LOCK" 2>/dev/null || { echo "$(date -u +%FT%TZ) skipped: the previous heartbeat is still running"; exit 0; }
trap 'rmdir "$LOCK"' EXIT
export PI_CODING_AGENT_DIR="${PI_CODING_AGENT_DIR:-$HOME/.pi-home}"
export HOME_DISCORD_TOOLS=1 HOME_GATEWAY_SOCKET="$HOME_DIR/run/gateway.sock"
export HOME_TOOLS_ALLOW="mcp__home_db__bill_trend,mcp__home_db__spend_on,mcp__home_db__add_note,discord_reply"
. "$HOME_DIR/jobs/secrets.sh"; OPENROUTER_API_KEY="$(secret OpenRouter)" || exit 1
export OPENROUTER_API_KEY; unset OP_SERVICE_ACCOUNT_TOKEN; cd "$HOME_DIR" || exit 1
OUT=$("$HOME_DIR/node_modules/.bin/pi" -p --no-session --no-builtin-tools --no-skills \
      --model "${HOME_MODEL:-openrouter/qwen/qwen3.8-flash}" \
      --append-system-prompt "$HOME_DIR/HEARTBEAT.md" "Run the standing orders now." < /dev/null 2>&1)
case "$OUT" in *HEARTBEAT_OK*) exit 0 ;; esac
echo "$(date -u +%FT%TZ) heartbeat said: $OUT"
