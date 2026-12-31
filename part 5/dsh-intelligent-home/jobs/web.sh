#!/bin/sh
# com.dsh.web: the dsh web UI on 127.0.0.1:3080. Tailscale Serve is the only way in from outside (Part 8).
HOME_DIR="${HOME_DIR:-$HOME/dsh-intelligent-home}"
: "${HOME_TAILNET_NAME:?set HOME_TAILNET_NAME in the plist}"   # checked first, before 1Password is asked
cd "$HOME_DIR" || exit 78

. "$HOME_DIR/jobs/secrets.sh"
OPENROUTER_API_KEY="$(secret 'OpenRouter home')" || exit 78
export OPENROUTER_API_KEY
unset OP_SERVICE_ACCOUNT_TOKEN          # dsh never needs the 1Password token, so it does not get it
export DSH_HOME="$HOME_DIR/dsh/home" DSH_TELEMETRY_DISABLED=1

# From here on this script is a small supervisor, like a while (true) loop around a child process:
# when dsh stops, it starts dsh again after a pause, and it does not ask 1Password a second time.
# launchd stops the job with TERM. The trap passes that on to the child, and waits until the child is gone.
trap 'kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; exit 0' TERM INT HUP
while :; do
  # The web UI builds its session list 1 time and does not add the sessions that the doors make later.
  # With its list file gone, it builds the list again from the session logs, at every start.
  rm -f "$DSH_HOME/storages/workspace.json"
  ./node_modules/.bin/dsh web --no-open --trusted-host "$HOME_TAILNET_NAME" &
  child=$!
  wait "$child"
  echo "web.sh: dsh web stopped with exit code $?, and starts again in ${HOME_RESTART_PAUSE:-60} seconds" >&2
  sleep "${HOME_RESTART_PAUSE:-60}" &     # the pause is a child too, so that TERM does not have to wait for it
  child=$!
  wait "$child"
done
