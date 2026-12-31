"""Play DEMO 2 and DEMO 6 through the real servers over stdio, and print spare C before and after.
Run it from the folder that holds the 3 servers and a home.db that seed.py just wrote:
    HOME_DB_PATH=./home.db uv run seed.py --end <today> --seed 42
    uv run demo6_test.py
Each server starts the way the harnesses start it: uv run --locked --project <this folder> <server file>.
"""
import asyncio, os, re, shutil
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
HERE=os.path.dirname(os.path.abspath(__file__)); DB=os.path.join(HERE,"home.db"); UV=shutil.which("uv") or "/opt/homebrew/bin/uv"
async def call(role, tool, args):
    p=StdioServerParameters(command=UV, args=["run","--locked","--project",HERE,os.path.join(HERE,f"home_db_{role}.py")], env={"HOME_DB_PATH":DB,"PATH":os.environ["PATH"],"HOME":os.environ.get("HOME","")})
    async with stdio_client(p) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize(); res=await s.call_tool(tool,args); return res.content[0].text
def parse(path):
    t=open(path).read(); g=lambda k: re.search(k+r": (.*)", t).group(1)
    ps,pe=g("Service period").split(" to ")
    return t, ps, pe, g("Payment due date")
async def main():
    print("== spare C before:", (await call("chat","bill_trend",{"category":"water"})).split("\n")[0])
    print("== spare A (electric) before:", (await call("chat","bill_trend",{"category":"electric","months":24})).split("\n")[0])
    t,ps,pe,due=parse("staged_bill_txu.txt")
    amt=float(re.search(r"Total amount due: \$([\d.]+)",t).group(1)); kwh=float(re.search(r"Electricity used: ([\d,]+)",t).group(1).replace(",",""))
    print("DEMO 2 record:", await call("mail","record_bill",dict(vendor="TXU Energy",category="electric",amount=amt,period_start=ps,period_end=pe,usage_qty=kwh,usage_unit="kWh",due_date=due,source_sender="you@example.com",source_subject="Fwd: TXU")))
    print("== spare C after DEMO 2 (unchanged):", (await call("chat","bill_trend",{"category":"water"})).split("\n")[0])
    t,ps,pe,due=parse("staged_bill_dwu.txt")
    amt=float(re.search(r"Total amount due: \$([\d.]+)",t).group(1)); gal=float(re.search(r"Water consumption: ([\d,]+)",t).group(1).replace(",",""))
    print("DEMO 6 record:", await call("mail","record_bill",dict(vendor="Dallas Water Utilities",category="water",amount=amt,period_start=ps,period_end=pe,usage_qty=gal,usage_unit="gal",due_date=due,source_sender="you@example.com",source_subject="Fwd: water bill")))
    out=await call("chat","bill_trend",{"category":"water"})
    print("== spare C after DEMO 6:\n"+"\n".join(out.split("\n")[:4]))
asyncio.run(main())
