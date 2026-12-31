#!/bin/sh
# com.pi.backup: nightly at 2 AM. Stop the gateway, dump the database as text, commit, push, restart.
set -e
HOME_DIR="${HOME_DIR:-$HOME/pi-intelligent-home}"; DB="${HOME_DB_PATH:-$HOME/home-db/home.db}"
AGENT="gui/$(id -u)/com.pi.gateway"
cd "$HOME_DIR"
if command -v launchctl >/dev/null; then launchctl bootout "$AGENT" 2>/dev/null || true; fi
sqlite3 "$DB" .dump > home.sql                     # text, not a copy of a live database file
git add -A && git commit -q -m "nightly $(date -u +%F)" || echo "nothing changed today"
git push -q || echo "$(date -u +%FT%TZ) push failed; the local commit is safe"
if command -v launchctl >/dev/null; then launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.pi.gateway.plist"; fi
echo "$(date -u +%FT%TZ) backup done: $(wc -l < home.sql) lines in home.sql"
