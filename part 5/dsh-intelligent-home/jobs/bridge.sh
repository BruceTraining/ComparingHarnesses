#!/bin/sh
# com.dsh.bridge: the Discord door (Part 9). It follows web.sh: the secrets 1 time, and then a supervisor loop.
HOME_DIR="${HOME_DIR:-$HOME/dsh-intelligent-home}"
: "${HOME_OWNER_ID:?set HOME_OWNER_ID in the plist}"     # your numeric Discord user ID, which is not a secret
cd "$HOME_DIR" || exit 78

. "$HOME_DIR/jobs/secrets.sh"
DISCORD_BOT_TOKEN="$(secret 'Discord bot')" || exit 78
OPENROUTER_API_KEY="$(secret 'OpenRouter home')" || exit 78
export DISCORD_BOT_TOKEN OPENROUTER_API_KEY HOME_DIR
unset OP_SERVICE_ACCOUNT_TOKEN          # the door never needs the 1Password token again

# launchd stops the job with TERM. The trap passes that on to the child, and waits until the child is gone.
trap 'kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; exit 0' TERM INT HUP
while :; do
  /opt/homebrew/bin/uv run --locked home_bridge.py &
  child=$!
  wait "$child"
  echo "bridge.sh: the bridge stopped with exit code $?, and starts again in ${HOME_RESTART_PAUSE:-60} seconds" >&2
  sleep "${HOME_RESTART_PAUSE:-60}" &
  child=$!
  wait "$child"
done
