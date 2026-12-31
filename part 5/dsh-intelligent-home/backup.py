#!/usr/bin/env python3
"""backup.py: the Intelligent Home's nightly backup, for the DeepSeek Harness (Part 14).

dsh has no backup, export, or import command, so this small program does the job, and launchd runs it
at 3 AM (com.dsh.backup). It needs no secret at all, so it never asks 1Password for anything. In order:

  1. It takes the clock's lock, so that no heartbeat and no Monday summary runs while it works.
  2. It writes the Home Database as SQL text (home.sql) with sqlite3 .dump, and never copies the file.
  3. It commits the repository and pushes it to your private remote (the repository holds no secret).
  4. It copies both dsh homes to ~/home-backups/<date>, without their secrets, and keeps 7 nights.
  5. It deletes the sessions that nobody has written to in 30 days, because dsh never deletes any.
  6. It restarts the web window, if that job is loaded (Part 8), so that each morning shows yesterday.

Anything that goes wrong becomes a message in the clock's outbox, and the next heartbeat delivers it.
For a Java developer: shutil.copytree is a recursive copy, and fcntl.flock is a FileLock (see clock.py).
"""
import datetime
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time

HOME_DIR = os.environ.get("HOME_DIR", os.path.expanduser("~/dsh-intelligent-home"))
DB = os.environ.get("HOME_DB_PATH", os.path.join(HOME_DIR, "home-db", "home.db"))
COPIES = os.environ.get("HOME_BACKUPS", os.path.expanduser("~/home-backups"))
RUN = os.path.join(HOME_DIR, "run")
KEEP_NIGHTS, OLD_DAYS = 7, 30
NOT_COPIED = shutil.ignore_patterns(".credentials.yaml*", ".env", "logs")  # secrets and crash reports stay put


def log(msg: str) -> None:
    print(f"{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')} backup: {msg}", flush=True)


def git(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=HOME_DIR, capture_output=True, text=True, timeout=300)
    except (subprocess.TimeoutExpired, OSError) as err:  # a push that hangs must not stop the copy and the restart
        return subprocess.CompletedProcess(["git", *args], 1, "", f"{type(err).__name__}: {err}")


def first_line(text: str) -> str:
    return (text.strip().splitlines() or [""])[0][:200]


def dump() -> int:
    """home.sql, written next to the old one and then swapped in, so a failure never leaves half a file."""
    new = os.path.join(HOME_DIR, "home.sql.new")
    try:
        with open(new, "w") as f:  # -readonly: a missing database is an error, and not a new, empty file
            subprocess.run(["sqlite3", "-readonly", DB, ".dump"], stdout=f, stderr=subprocess.PIPE, check=True, timeout=600)
        if "CREATE TABLE bills" not in open(new).read():
            raise RuntimeError(f"{DB} has no bills table")
        os.replace(new, os.path.join(HOME_DIR, "home.sql"))
    finally:
        if os.path.exists(new):  # only after a failure: the last good home.sql stays as it was
            os.remove(new)
    return sum(1 for _ in open(os.path.join(HOME_DIR, "home.sql")))


def copy_homes(today: str) -> str:
    """Both dsh homes as they are tonight. dsh writes each session as an append-only log, and its reader
    keeps every complete record of a log whose last write was cut short, so a copy taken mid-write is safe."""
    target = os.path.join(COPIES, today)
    shutil.rmtree(target, ignore_errors=True)  # a second run on the same night replaces that night's copy
    for name in ("home", "reader"):
        shutil.copytree(os.path.join(HOME_DIR, "dsh", name), os.path.join(target, "dsh-" + name), ignore=NOT_COPIED)
    for old in sorted(d for d in os.listdir(COPIES) if re.fullmatch(r"\d{4}-\d\d-\d\d", d))[:-KEEP_NIGHTS]:
        shutil.rmtree(os.path.join(COPIES, old))
    return target


def prune_sessions() -> int:
    """Delete each session folder with no write in 30 days, and its line in the web window's cache."""
    cutoff, removed = time.time() - OLD_DAYS * 86400, 0
    for name in ("home", "reader"):
        root = os.path.join(HOME_DIR, "dsh", name, "sessions")
        cache = os.path.join(HOME_DIR, "dsh", name, "storages", "session_projcache", "sessions")
        for project in os.listdir(root) if os.path.isdir(root) else []:
            for sid in os.listdir(os.path.join(root, project)):
                folder = os.path.join(root, project, sid)
                times = [os.path.getmtime(os.path.join(d, f)) for d, _, files in os.walk(folder) for f in files]
                if not times or max(times) > cutoff:
                    continue
                with open(os.path.join(folder, "session.lock"), "a") as lock:
                    try:  # dsh holds this same kind of lock while a session is open, and then we leave it alone
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except OSError:
                        continue
                    shutil.rmtree(folder)
                if os.path.exists(os.path.join(cache, sid + ".json")):
                    os.remove(os.path.join(cache, sid + ".json"))
                removed += 1
    return removed


def tell_owner(text: str) -> None:
    """The same outbox as clock.py: jobs/clock.sh delivers it at the end of the next heartbeat."""
    with open(os.path.join(RUN, "outbox.jsonl"), "a") as f:
        f.write("\n" + json.dumps("Backup: " + text) + "\n")


def main() -> int:
    os.makedirs(RUN, exist_ok=True)
    lock = open(os.path.join(RUN, "clock.lock"), "w")
    start = time.monotonic()
    fcntl.flock(lock, fcntl.LOCK_EX)  # waits for a heartbeat that is still running, and then holds the clock
    if time.monotonic() - start > 1:
        log(f"waited {time.monotonic() - start:.0f} seconds for a clock job to finish")
    today, problems = datetime.date.today().isoformat(), []
    try:
        log(f"home.sql has {dump()} lines")
    except Exception as err:
        problems.append(f"the Home Database could not be written as text ({type(err).__name__}: {err})")
    git("add", "-A")
    done = git("commit", "-q", "-m", f"nightly {today}")
    if done.returncode == 0:
        log(f"committed {git('rev-parse', '--short', 'HEAD').stdout.strip()}")
    elif "nothing to commit" in done.stdout:
        log("nothing changed since the last commit")
    else:
        problems.append(f"the commit failed ({first_line(done.stderr or done.stdout)})")
    pushed = git("push", "-q")
    if pushed.returncode == 0:
        log("pushed to the private remote")
    else:
        problems.append(f"the push to your private remote failed ({first_line(pushed.stderr)}), so it may be missing your newest commits")
    try:
        log(f"copied both dsh homes to {copy_homes(today)}")
    except Exception as err:
        problems.append(f"the copy of the dsh homes failed ({type(err).__name__}: {err})")
    try:
        log(f"deleted {prune_sessions()} session(s) with no write in {OLD_DAYS} days")
    except Exception as err:
        problems.append(f"the cleanup of old sessions failed ({type(err).__name__}: {err})")
    web = subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/com.dsh.web"], capture_output=True)
    log("restarted the web window" if web.returncode == 0 else "the web window isn't loaded, so there was nothing to restart")
    for problem in problems:
        log(problem)
        tell_owner(problem + ".")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
