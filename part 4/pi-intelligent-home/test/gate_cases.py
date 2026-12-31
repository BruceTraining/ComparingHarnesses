"""gate_cases.py: unusual messages against mail_gate.gate. Run it from the home folder:  uv run --project ~/home-db test/gate_cases.py

Every case says what the gate must answer. The last line counts the cases and the wrong answers.
Nothing here touches a mailbox, a model, or the network.
"""
import email, email.policy, os, sys
os.environ["HOME_MAIL_ALLOW"] = "you@example.com,@examplepower.example"
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mail_gate
def msg(ar, frm="You <you@example.com>"):
    head = "".join(f"Authentication-Results: {a}\n" for a in ar) + "".join(f"From: {f}\n" for f in frm.split("|")) + "Subject: test\n\nbody\n"  # as the bytes on the wire
    return email.message_from_bytes(head.encode(), policy=email.policy.default)
G = "mx.google.com;"
cases = [
 ("a real pass", [f"{G} spf=pass (google.com: domain of you@example.com designates 1.2.3.4 as permitted sender) smtp.mailfrom=you@example.com; dmarc=pass (p=NONE sp=NONE dis=NONE) header.from=example.com"], None, True),
 ("a pass in upper-case letters for the domain", [f"{G} dmarc=pass (p=NONE) header.from=Example.COM"], None, True),
 ("a fail, with dmarc=pass in the envelope address", [f"{G} spf=pass (google.com: domain of dmarc=pass@evil.example designates 1.2.3.4 as permitted sender) smtp.mailfrom=dmarc=pass@evil.example; dmarc=fail (p=NONE) header.from=example.com"], None, False),
 ("a fail, with a whole fake verdict in a quoted envelope address", [f'{G} spf=pass smtp.mailfrom="x; dmarc=pass header.from=example.com"@evil.example; dmarc=fail (p=NONE) header.from=example.com'], None, False),
 ("a fail, with dmarc=pass in a nested comment", [f"{G} spf=pass (a (dmarc=pass header.from=example.com) b) smtp.mailfrom=x@evil.example; dmarc=fail (p=NONE) header.from=example.com"], None, False),
 ("a pass for a longer domain that starts with ours", [f"{G} dmarc=pass (p=NONE) header.from=example.com.evil.org"], None, False),
 ("2 verdicts in 1 header", [f"{G} dmarc=fail (p=NONE) header.from=example.com; dmarc=pass (p=NONE) header.from=example.com"], None, False),
 ("the word dmarc=passed", [f"{G} dmarc=passed header.from=example.com"], None, False),
 ("Gmail's fail on top and a forged pass below", [f"{G} dmarc=fail (p=NONE) header.from=example.com", f"{G} dmarc=pass (p=NONE) header.from=example.com"], None, False),
 ("another server's pass on top", ["mx.evil.example; dmarc=pass (p=NONE) header.from=example.com"], None, False),
 ("no authentication header at all", [], None, False),
 ("an allowed address in the display name only", [f"{G} dmarc=pass (p=NONE) header.from=evil.example"], '"you@example.com" <stranger@evil.example>', False),
 ("no verdict from Gmail, and a fake one in an encoded envelope address", [f"{G} spf=pass (google.com: domain of =?utf-8?q?=3Bdmarc=3Dpass_header.from=3Dexample.com_?=@evil.example designates 1.2.3.4 as permitted sender) smtp.mailfrom==?utf-8?q?=3Bdmarc=3Dpass_header.from=3Dexample.com_?=@evil.example"], None, False),
 ("no verdict from Gmail, and a fake one behind an escaped quote", [f'{G} spf=pass smtp.mailfrom="a\\" ; dmarc=pass header.from=example.com ; \\""@evil.example'], None, False),
 ("no verdict from Gmail, and a quoted address that closes the comment", [f'{G} spf=pass (google.com: domain of "x) ; dmarc=pass header.from=example.com ; ("@evil.example designates 1.2.3.4 as permitted sender) smtp.mailfrom=x@evil.example'], None, False),
 ("no verdict from Gmail, and a fake one in an encoded DKIM value", [f"{G} dkim=pass header.i==?utf-8?q?=3Bdmarc=3Dpass_header.from=3Dexample.com_?= header.s=x; spf=pass smtp.mailfrom=x@evil.example"], None, False),
 ("no verdict from Gmail at all", [f"{G} spf=pass smtp.mailfrom=you@example.com"], None, False),
 ("a real pass with an extra part after the verdict", [f"{G} dkim=pass header.i=@example.com; spf=pass smtp.mailfrom=you@example.com; dmarc=pass (p=NONE sp=NONE dis=NONE) header.from=example.com; dara=pass header.i=@example.com"], None, True),
 ("a real pass, folded over several lines with tabs", [f"{G}\n\tspf=pass (google.com: domain of you@example.com designates 1.2.3.4 as permitted sender)\n\t smtp.mailfrom=you@example.com;\n\tdmarc=pass (p=NONE sp=NONE dis=NONE) header.from=example.com"], None, True),
 ("a real pass, and Gmail's quote marks around an envelope address with an equals sign", [f'{G} dkim=pass header.i=@examplepower.example header.s=s1 header.b=AbCdEfGh; spf=pass (google.com: domain of bounces+123-ab=yourhome=gmail.com@mail.examplepower.example designates 198.51.100.7 as permitted sender) smtp.mailfrom="bounces+123-ab=yourhome=gmail.com@mail.examplepower.example"; dmarc=pass (p=REJECT sp=REJECT dis=NONE) header.from=examplepower.example'], "Example Power <billing@examplepower.example>", True),
 ("a real pass, and quote marks around a signature piece", [f'{G} dkim=pass header.i=@example.com header.s=s1 header.b="k2X/nJ9l"; spf=pass smtp.mailfrom=you@example.com; dmarc=pass (p=NONE sp=NONE dis=NONE) header.from=example.com'], None, True),
 ("a real fail, with the same 2 kinds of quote marks", [f'{G} dkim=pass header.i=@evil.example header.s=s1 header.b="k2X/nJ9l"; spf=pass smtp.mailfrom="b+x=y@evil.example"; dmarc=fail (p=NONE) header.from=example.com'], None, False),
 ("no verdict from Gmail, and a fake one inside a quoted signature piece", [f'{G} dkim=pass header.i=@evil.example header.s=s header.b="AAAA ; dmarc=pass header.from=example.com "; spf=pass smtp.mailfrom=x@evil.example'], None, False),
 ("no verdict from Gmail, and a quoted address that ends like one of Gmail's own values", [f'{G} spf=pass smtp.mailfrom=""x ; dmarc=pass header.from=example.com ; smtp.mailfrom=".b@evil.example"'], None, False),
 ("a real pass, and a display name with a comma in quote marks", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], '"Owner, The" <you@example.com>', True),
 ("a real pass, and 2 From lines", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], "You <you@example.com>|Mallory <mallory@example.com>", False),
 ("a real pass, and a From line of 100,000 characters", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], "." * 100000 + " <you@example.com>", False),
 ("a real pass, and an unclosed comment that hides the real address", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], "you@example.com ( <mallory@example.com>", False),
 ("a real pass, and an allowed address in letters from another alphabet", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], "y\u043eu@example.com", False),
 ("a real pass, and a display name written as an encoded word inside quote marks", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], '"=?utf-8?B?Sm9zw6kgR2FyY8OtYQ==?=" <you@example.com>', True),
 ("a real pass, and an encoded display name with no space before the address", [f"{G} dmarc=pass (p=NONE) header.from=example.com"], "=?utf-8?Q?Jos=C3=A9_Garc=C3=ADa?=<you@example.com>", True),
]
bad = 0
for label, ar, frm, want in cases:
    got = mail_gate.gate(msg(ar, frm) if frm else msg(ar))[0]; bad += got != want
    print(f"{'ok  ' if got == want else 'WRONG'} {'ACCEPTED' if got else 'REJECTED'}  {label}")
print(f"{len(cases)} cases, {bad} wrong")
