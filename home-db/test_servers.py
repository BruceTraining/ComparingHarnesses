"""test_servers.py: check the 3 Home Database servers the way the harnesses start them.

Run it from the folder that holds the servers and a home.db that seed.py just wrote:
    uv run test_servers.py

For each server it starts `uv run --locked --project <this folder> <server file>` over stdio, lists the tools,
and calls one (1) of them. Then it checks the 2 copies of the 4 read tools (in home_db_chat.py and in
home_db_readonly.py): their code must match line for line, and they must give the same answers. Last, it
checks that the read-only server refuses to start without a database, and that it doesn't create one.
"""
import ast
import asyncio
import os
import shutil
import subprocess

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "home.db")
UV = shutil.which("uv") or "/opt/homebrew/bin/uv"
READERS = ("spend_on", "bill_trend", "query_sql", "export_csv")
CALLS = [("spend_on", {"item": "milk"}), ("bill_trend", {"category": "water"}),
         ("bill_trend", {"category": "electric", "months": 24}), ("query_sql", {"sql": "SELECT COUNT(*) AS n FROM bills"}),
         ("query_sql", {"sql": "DELETE FROM bills"}), ("export_csv", {"table": "notes"}), ("export_csv", {"table": "passwords"})]


def command(server, db=DB):
    return StdioServerParameters(command=UV, args=["run", "--locked", "--project", HERE, os.path.join(HERE, server + ".py")],
                                 env={"HOME_DB_PATH": db, "PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")})


async def visit(server, calls):
    async with stdio_client(command(server)) as (r, w):
        async with ClientSession(r, w) as s:
            init = await s.initialize()
            names = sorted(t.name for t in (await s.list_tools()).tools)
            answers = [(await s.call_tool(name, args)).content[0].text for name, args in calls]
            return init.server_info.name, names, answers


def sources(path):
    """The source text of each top-level function in a file."""
    text = open(path, encoding="utf-8").read()
    return {n.name: ast.get_source_segment(text, n) for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}


async def main():
    name, names, _ = await visit("home_db_mail", [])
    print(f"{name:17} {names}")
    name, names, chat = await visit("home_db_chat", CALLS)
    print(f"{name:17} {names}\n    bill_trend(water) -> {chat[1].splitlines()[0]}")
    name, names, readonly = await visit("home_db_readonly", CALLS)
    print(f"{name:17} {names}\n    spend_on(milk) -> {readonly[0][:70]}")

    a, b = sources(os.path.join(HERE, "home_db_chat.py")), sources(os.path.join(HERE, "home_db_readonly.py"))
    same_code = [t for t in READERS if a.get(t) == b.get(t)]
    same_answers = sum(x == y for x, y in zip(chat, readonly))
    print(f"the 2 copies of the read tools: code identical for {len(same_code)} of {len(READERS)}, "
          f"answers identical for {same_answers} of {len(CALLS)} calls")

    missing = os.path.join(HERE, "no-such-folder", "home.db")
    p = subprocess.run([UV, "run", "--locked", "--project", HERE, os.path.join(HERE, "home_db_readonly.py")],
                       env={"HOME_DB_PATH": missing, "PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")},
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    print(f"readonly, missing db: exit {p.returncode}: {p.stderr.strip().splitlines()[-1]}")
    print("missing db file created by the readonly server?", os.path.exists(missing))
    ok = len(same_code) == len(READERS) and same_answers == len(CALLS) and p.returncode != 0 and not os.path.exists(missing)
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    raise SystemExit(0 if ok else 1)


asyncio.run(main())
