#!/bin/sh
# com.pi.watcher: the mail door. The same pattern as gateway.sh, with the two (2) secrets that this door needs.
HOME_DIR="${HOME_DIR:-$HOME/pi-intelligent-home}"
cd "$HOME_DIR" || exit 1

. "$HOME_DIR/jobs/secrets.sh"
HOME_MAIL_PASSWORD="$(secret 'Gmail app password')" || exit 1
OPENROUTER_API_KEY="$(secret OpenRouter)" || exit 1   # not for the watcher: for the mail reader that it starts
export HOME_MAIL_PASSWORD OPENROUTER_API_KEY
unset OP_SERVICE_ACCOUNT_TOKEN

trap 'kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; exit 0' TERM INT HUP
while :; do
  /opt/homebrew/bin/uv run --locked --project "$HOME/home-db" watcher.py &   # the home's one (1) Python, from ~/home-db
  child=$!
  wait "$child"
  echo "watcher.sh: the watcher stopped with exit code $?, and starts again in ${HOME_RESTART_PAUSE:-60} seconds" >&2
  sleep "${HOME_RESTART_PAUSE:-60}" &
  child=$!
  wait "$child"
done
