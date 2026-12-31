#!/bin/sh
# com.dsh.watcher: the mail door (Part 10). The same pattern as bridge.sh, with 3 secrets and the mail settings.
HOME_DIR="${HOME_DIR:-$HOME/dsh-intelligent-home}"
: "${HOME_MAIL_USER:?set HOME_MAIL_USER in the plist}"   # the home's own Gmail address
: "${HOME_MAIL_ALLOW:?set HOME_MAIL_ALLOW in the plist}" # who may send the home mail, for example you@example.com
: "${HOME_OWNER_ID:?set HOME_OWNER_ID in the plist}"
cd "$HOME_DIR" || exit 78

. "$HOME_DIR/jobs/secrets.sh"
DISCORD_BOT_TOKEN="$(secret 'Discord bot')" || exit 78   # first, because the bridge reads this item too
HOME_MAIL_PASSWORD="$(secret 'Gmail app password')" || exit 78
READER_OPENROUTER_API_KEY="$(secret 'OpenRouter reader')" || exit 78
export HOME_MAIL_PASSWORD READER_OPENROUTER_API_KEY DISCORD_BOT_TOKEN HOME_DIR
unset OP_SERVICE_ACCOUNT_TOKEN

trap 'kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; exit 0' TERM INT HUP
while :; do
  /opt/homebrew/bin/uv run --locked watcher.py &
  child=$!
  wait "$child"
  echo "watcher.sh: the watcher stopped with exit code $?, and starts again in ${HOME_RESTART_PAUSE:-60} seconds" >&2
  sleep "${HOME_RESTART_PAUSE:-60}" &
  child=$!
  wait "$child"
done
