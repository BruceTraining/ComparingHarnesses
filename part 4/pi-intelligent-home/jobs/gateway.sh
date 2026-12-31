#!/bin/sh
# com.pi.gateway: ask 1Password for two (2) secrets once, and then keep the Home Gateway running.
HOME_DIR="${HOME_DIR:-$HOME/pi-intelligent-home}"
cd "$HOME_DIR" || exit 1

. "$HOME_DIR/jobs/secrets.sh"
DISCORD_BOT_TOKEN="$(secret 'Discord bot')" || exit 1
OPENROUTER_API_KEY="$(secret OpenRouter)" || exit 1
export DISCORD_BOT_TOKEN OPENROUTER_API_KEY
unset OP_SERVICE_ACCOUNT_TOKEN          # the gateway never needs the 1Password token, so it does not get it

# From here on, this script is a small supervisor, like a while (true) loop around a child process:
# when the gateway stops, it starts the gateway again after a pause, and it does not ask 1Password again.
# launchd stops the job with TERM. The trap passes that on to the child, and waits until the child is gone.
trap 'kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; exit 0' TERM INT HUP
while :; do
  node --experimental-strip-types home_gateway.ts &
  child=$!
  wait "$child"
  echo "gateway.sh: the gateway stopped with exit code $?, and starts again in ${HOME_RESTART_PAUSE:-60} seconds" >&2
  sleep "${HOME_RESTART_PAUSE:-60}" &     # the pause is a child too, so that TERM does not have to wait for it
  child=$!
  wait "$child"
done
