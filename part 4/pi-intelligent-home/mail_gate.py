#!/usr/bin/env python3
"""mail_gate.py: the lock on the Intelligent Home's email door. No model runs before this file says yes.

It asks 2 questions about a message: is the sender on the allowlist, and did Gmail itself verify
DMARC for that sender's domain? watcher.py calls gate() for every unread message, and you can call it
by hand:   HOME_MAIL_ALLOW=you@example.com uv run --project ~/home-db mail_gate.py test/forged.eml

For a Java developer: gate() returns a pair (accepted, reason), like a small record with 2 fields.
"""
import email
import email.policy
import os
import re
import sys
import unicodedata
from email.utils import parseaddr

# The allowlist: full addresses, or a whole domain written like @examplepower.example (an exact match).
ALLOW = [a.strip().lower() for a in os.environ.get("HOME_MAIL_ALLOW", "").split(",") if a.strip()]


def clean(text: str, limit: int = 200) -> str:
    """Outside text for a log line or a report: 1 short line, with no control or formatting characters."""
    kept = "".join(" " if unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") else c
                   for c in str(text))
    return " ".join(kept.split())[:limit]


def header(msg, name: str, limit: int = 2000) -> str:
    """The 1 header of this name, or "" when it is missing, repeated, or longer than any honest one.
    (Python needs minutes to parse a From line of 100,000 characters, and a stranger is free to send one.)"""
    raw = [value for key, value in msg.raw_items() if key.lower() == name.lower()]
    return str(msg.get(name, "")) if len(raw) == 1 and len(raw[0]) <= limit else ""


# Gmail puts quote marks around an envelope address with an equals sign in it (smtp.mailfrom), and it may do the
# same with a signature piece (header.b). Neither shape can hold a space, a semicolon, or a parenthesis.
GMAIL_QUOTES = re.compile(r'\b(header\.b=)"([A-Za-z0-9+/=]+)"'
                          r'|\b(smtp\.mailfrom=)"([A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+)"')


def dmarc_pass(top: str, domain: str) -> bool:
    """True only when the 1 DMARC verdict in Gmail's header is a pass for exactly this domain.

    The header also holds text that a sender chose (the envelope address), so this function does not
    search it. It takes Gmail's own quote marks off those 2 kinds of values, refuses a header that
    still has a quote mark or a backslash (the tools for smuggling in a fake verdict), drops the
    comments, cuts the rest at the semicolons, and reads the 1 part whose first word is the verdict.
    With no verdict, or with more than 1, the answer is no. All of this holds while Gmail writes its
    own header at the top, and while no sender's text in it can be read as a bare space or semicolon.
    """
    top = GMAIL_QUOTES.sub(lambda m: (m.group(1) or m.group(3)) + (m.group(2) or m.group(4)), top)
    if '"' in top or "\\" in top:
        return False
    while re.search(r"\([^()]*\)", top):
        top = re.sub(r"\([^()]*\)", " ", top)
    verdicts = [part.split() for part in top.split(";")[1:] if part.split() and part.split()[0].startswith("dmarc=")]
    if len(verdicts) != 1:
        return False
    words = [word.lower() for word in verdicts[0]]
    return words[0] == "dmarc=pass" and f"header.from={domain}" in words


def gate(msg) -> tuple[bool, str]:
    """The 2 checks. Returns (accepted, reason). Display names never count; only the address does."""
    written = parseaddr(header(msg, "From"))[1]
    sender = clean(written.lower())
    if not sender or not ALLOW:
        return False, "no usable From line or empty allowlist"
    # The address must stand in the From line itself, as plain ASCII text: either as the whole line, or in the
    # angle brackets at its end. (What stands in front of the brackets is the display name, and it never counts.)
    line = " ".join(next(value for name, value in msg.raw_items() if name.lower() == "from").split())
    shown = re.fullmatch(r"(?:[^<>]*< ?([^<>\s]+) ?>|([^<>\s]+))(?: ?\([^()<>@]*\))?", line)
    seen = (shown.group(1) or shown.group(2)).lower() if shown else ""
    if seen != sender or sender != written.lower() or not written.isascii():
        return False, f"sender {sender} has a From line that is not plain"
    domain = sender.rsplit("@", 1)[-1]
    if sender not in ALLOW and f"@{domain}" not in ALLOW:
        return False, f"sender {sender} is not on the allowlist"
    # A receiving mail server puts its own Authentication-Results header at the TOP of a message (RFC 8601),
    # so the gate reads only the top one, and it must be Gmail's. A header that a sender forged sits lower.
    # raw_items() hands back the header exactly as it was written, with nothing decoded.
    raw = [value for name, value in msg.raw_items() if name.lower() == "authentication-results"]
    top = " ".join(raw[0].split()) if raw and len(raw[0]) <= 10000 else ""  # Gmail's own header is far shorter
    if top.startswith("mx.google.com;") and dmarc_pass(top, domain):
        return True, f"sender {sender} allowed, dmarc=pass for {domain}"
    return False, f"sender {sender} allowed but no dmarc=pass for {domain}"


if __name__ == "__main__":
    message = email.message_from_bytes(open(sys.argv[1], "rb").read(), policy=email.policy.default)
    print(gate(message))
