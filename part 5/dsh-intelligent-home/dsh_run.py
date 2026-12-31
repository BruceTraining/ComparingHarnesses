#!/usr/bin/env python3
"""dsh_run.py: start dsh once, hand it one message, and report what really happened.

Every door of the Intelligent Home (the mailbox, Discord, and the clock) calls ask() in this file.
dsh has no long-running program for us to talk to, so each message is one headless run: the text
goes in on standard input, and dsh prints one JSON object per line on standard output.

For a Java developer: ask() is a static method that returns a small value object (Result).
Try it by hand:   uv run dsh_run.py home < question.txt
"""
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field

HOME_DIR = os.environ.get("HOME_DIR", os.path.expanduser("~/dsh-intelligent-home"))
DSH_BIN = os.environ.get("DSH_BIN", os.path.join(HOME_DIR, "node_modules", ".bin", "dsh"))
# macOS has no `timeout` command, so Python holds the stopwatch. dsh itself has no turn budget.
TIMEOUT = int(os.environ.get("HOME_RUN_TIMEOUT", "180"))

# One entry per profile: its dsh home, the folder it runs in, and the variable that holds its key.
PROFILES = {
    "home": {"dsh_home": "dsh/home", "cwd": ".", "key": "OPENROUTER_API_KEY"},
    "reader": {"dsh_home": "dsh/reader", "cwd": "reader", "key": "READER_OPENROUTER_API_KEY"},
}


@dataclass
class Result:
    ok: bool = False          # True only when dsh exited with 0 AND printed a final answer
    final: str = ""           # the answer text
    session_id: str = ""      # hand it back to ask() to continue the same conversation
    tools_done: list = field(default_factory=list)  # names of the tool calls that completed
    error: str = ""           # one line that says why a run failed


def read_events(stdout: str, result: Result) -> None:
    """Fill in a Result from the event lines that dsh printed (one JSON object per line)."""
    calls = {}  # callId -> tool name, so that each result can be matched to its call
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue  # not an event line
        kind = event.get("type")
        if kind == "session":
            result.session_id = event.get("sessionId", "")
        elif kind == "tool_call":
            calls[event.get("callId")] = event.get("tool", "")
        elif kind == "tool_result" and event.get("status") == "completed":
            result.tools_done.append(calls.get(event.get("callId"), ""))
        elif kind == "status" and event.get("reason", {}).get("kind") == "error":
            err = event["reason"].get("error", {})
            result.error = f"{err.get('code', 'ERROR')}: {err.get('message', '')}"
        elif kind == "final":
            result.final = event.get("text", "")


def run_once(profile: str, text: str, session_id: str = "") -> Result:
    p = PROFILES[profile]
    # The child gets a short, explicit environment. It never sees the mail password or the Discord token.
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", ""),
        "DSH_HOME": os.path.join(HOME_DIR, p["dsh_home"]),
        "DSH_TELEMETRY_DISABLED": "1",
        "OPENROUTER_API_KEY": os.environ.get(p["key"], ""),
    }
    cmd = [DSH_BIN, profile, "--json"] + (["--session-id", session_id] if session_id else [])
    result = Result(session_id=session_id)
    workdir = os.path.join(HOME_DIR, p["cwd"])
    os.makedirs(workdir, exist_ok=True)  # git does not keep an empty folder, so a fresh clone lacks reader/
    try:
        proc = subprocess.run(cmd, input=text, capture_output=True, text=True, env=env,
                              cwd=workdir, timeout=TIMEOUT)
    except subprocess.TimeoutExpired as stopped:
        partial = stopped.stdout or ""  # what dsh printed before the stopwatch ran out
        read_events(partial if isinstance(partial, str) else partial.decode(errors="replace"), result)
        result.error = f"timeout: dsh ran longer than {TIMEOUT} seconds and was stopped"
        return result
    read_events(proc.stdout, result)
    result.ok = proc.returncode == 0 and bool(result.final)
    if not result.ok and not result.error:
        last = (proc.stderr.strip().splitlines() or ["no message"])[-1]
        result.error = f"dsh exited with code {proc.returncode}: {last[:200]}"
    return result


def ask(profile: str, text: str, session_id: str = "") -> Result:
    """Run dsh once, and try one more time after a failure.

    dsh does not retry an error that arrives inside the model's answer stream, so we do, once.
    We do NOT retry after a timeout, and we do NOT retry when a tool call already completed,
    because a second run after a completed record_bill would record the same bill twice.
    """
    result = run_once(profile, text, session_id)
    if not result.ok and not result.tools_done and not result.error.startswith("timeout"):
        print(f"dsh_run: first try failed ({result.error}), trying once more", file=sys.stderr)
        result = run_once(profile, text, session_id)
    return result


if __name__ == "__main__":
    answer = ask(sys.argv[1], sys.stdin.read())
    print(answer.final if answer.ok else f"FAILED: {answer.error}")
    sys.exit(0 if answer.ok else 1)
