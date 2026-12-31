#!/usr/bin/env python3
"""clock.py: the Intelligent Home's clock door, for the DeepSeek Harness.

OpenClaw had a heartbeat and a cron scheduler. dsh's own scheduler is an experimental add-on that
posts every run into 1 conversation that keeps growing, so this home's clock is launchd, and this
small program is what its 2 clock jobs run: 1 fresh dsh session, with a file of orders as the message.

  uv run clock.py heartbeat    the standing orders in HEARTBEAT.md; news for the owner goes to the outbox
  uv run clock.py weekly       the Monday summary in WEEKLY.md, which always goes to the outbox
  uv run clock.py deliver      send what waits in the outbox to the owner, 1 message at a time

jobs/clock.sh runs a job, and runs deliver only when the outbox holds something, so a quiet hour never
asks 1Password for the Discord token. The exit code is 1 when something went wrong, and 0 otherwise.

For a Java developer: fcntl.flock() is like a FileLock from java.nio. The operating system lets go
of it when the process ends, even after a crash or a power cut, so an old lock can't block the clock.
"""
import datetime
import fcntl
import json
import os
import sys

from dsh_run import HOME_DIR, ask   # one headless dsh run, with a time limit and one retry
from mail_gate import clean         # 1 short line of outside text, for the log

RUN = os.path.join(HOME_DIR, "run")
OUTBOX = os.path.join(RUN, "outbox.jsonl")      # 1 message per line, waiting until Discord has taken it
BROKEN = os.path.join(RUN, "clock_broken.txt")  # exists while the owner already knows that the clock is broken
NOTED = "__add_note"                            # in a heartbeat, the only reason to save a note is an alert


def log(msg: str) -> None:
    print(f"{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')} clock: {msg}", flush=True)


def broken(why: str) -> str:
    """Tell the owner once that the clock is broken (not every hour), and log it every time."""
    log(why)
    if os.path.exists(BROKEN):
        return ""
    open(BROKEN, "w").write(why + "\n")
    return f"Clock: {why} I'll stay quiet about this until a run works again."


def run(job: str) -> tuple[str, bool]:
    """One run of one job. Returns the message for the owner ("" for none) and whether the run was healthy."""
    orders = open(os.path.join(HOME_DIR, job.upper() + ".md")).read()   # HEARTBEAT.md or WEEKLY.md
    # dsh tells the model nothing about the date (that clock belongs to the experimental schedule bundle).
    day = datetime.date.today()
    result = ask("home", f"Today is {day:%A, %B} {day.day}, {day.year}.\n\n{orders}")  # no session ID: a fresh run
    noted = any(t.endswith(NOTED) for t in result.tools_done)
    if not result.ok and noted:  # the home saved an ALERT note and then failed: never let that alert vanish
        log(f"the {job} saved an ALERT note and then failed ({clean(result.error)})")
        return f"Clock: the {job} saved an ALERT note and then failed ({clean(result.error)}), so look at your latest bills.", False
    if not result.ok:
        return broken(f"the {job} failed ({clean(result.error)})."), False
    # Do not take the home's word for it: the orders need the database, so a database tool must have completed.
    if not any(t.startswith("mcp__home_db__") for t in result.tools_done):
        return broken(f"the {job} ran without a single Home Database tool, so check the server (Part 12)."), False
    if os.path.exists(BROKEN):
        os.remove(BROKEN)
        log("a run worked again")
    answer = result.final.strip()
    if job == "weekly":
        return answer, True
    if answer.lstrip("*_#> ").upper().startswith("ALERT"):  # "**ALERT**" and "Alert:" count too
        if not noted:
            answer += "\n(The home did not save its ALERT note, so this alert may come again in an hour.)"
        return answer, True
    if noted:  # a note was saved, so an alert was meant, whatever the answer looks like
        return f"Clock: the heartbeat saved an ALERT note, and then it answered: {clean(answer, 1500)}", True
    if not answer.lstrip("*_#> ").upper().startswith("HEARTBEAT_OK"):
        log(f"the heartbeat said something else, and nothing was sent: {clean(answer, 300)}")
    return "", True  # all is well: no message


def deliver() -> bool:
    """Send the outbox, 1 message at a time, and keep only what Discord has not taken yet."""
    from tell_owner import send     # needs DISCORD_BOT_TOKEN, which jobs/clock.sh reads only for this step
    waiting = []
    for line in open(OUTBOX) if os.path.exists(OUTBOX) else []:
        if not line.strip():
            continue                # the empty line in front of each new message (see the end of this file)
        try:
            waiting.append(json.loads(line))
        except ValueError:          # a message that a power cut left unfinished: send what's there, not nothing
            log(f"found a damaged line in the outbox: {clean(line)}")
            waiting.append(f"Clock: a damaged message from the outbox, as far as it got: {clean(line, 1500)}")
    while waiting:
        try:
            send(waiting[0])
        except Exception as err:    # Discord is down, or the token is wrong: the rest waits for the next run
            log(f"could not tell the owner ({type(err).__name__}), so {len(waiting)} message(s) wait in the outbox")
            return False
        waiting.pop(0)
        with open(OUTBOX + ".new", "w") as f:   # write the rest aside, and then swap it in, all in 1 step
            f.writelines(json.dumps(m) + "\n" for m in waiting)
        os.replace(OUTBOX + ".new", OUTBOX)
        log("sent a message to the owner")
    if os.path.exists(OUTBOX):
        os.remove(OUTBOX)
    return True


if __name__ == "__main__":
    job = sys.argv[1] if len(sys.argv) == 2 else ""
    if job not in ("heartbeat", "weekly", "deliver"):
        sys.exit("usage: clock.py heartbeat|weekly|deliver")
    os.makedirs(RUN, exist_ok=True)
    lock = open(os.path.join(RUN, "clock.lock"), "w")
    try:  # 1 clock job at a time. A heartbeat skips its turn, and the other 2 wait for theirs.
        fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if job == "heartbeat" else 0))
    except OSError:  # somebody else holds the lock (Python raises BlockingIOError, a kind of OSError)
        log("skipped the heartbeat, because another clock job is still running")
        sys.exit(0)
    if job == "deliver":
        sys.exit(0 if deliver() else 1)
    try:
        news, healthy = run(job)
    except Exception as err:  # a missing file of orders, a missing dsh: the owner hears about it
        news, healthy = broken(f"the {job} crashed ({type(err).__name__}: {clean(str(err))})."), False
    if news:  # the newline in front keeps this message off a line that a power cut left unfinished
        with open(OUTBOX, "a") as f:
            f.write("\n" + json.dumps(news) + "\n")
    sys.exit(0 if healthy else 1)
