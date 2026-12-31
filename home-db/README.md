# The Home Database

This folder is the home's memory, and every Part of "Comparing AI Agent Harnesses" uses it: one (1) SQLite file with 5 tables, plus the small Python files that are the only way in. So you copy this folder to your machine once, and then all 4 harnesses (OpenClaw, Hermes Agent, Pi, and the DeepSeek Harness) start the very same MCP servers from these files. Remember, the harness is the replaceable part, and the home's memory is not.

## What Is in This Folder

| File | What it is |
|---|---|
| `home_db.py` | This file holds the 5 tables (bills, purchases, notes, activity, and sources) and the connection to them. Every write goes through it, and it never runs on its own. |
| `home_db_mail.py` | This is the mail reader's server, with `record_bill` and `record_purchase`, and not a single read tool. |
| `home_db_chat.py` | The family chat talks to this server, which offers the 4 read tools (`spend_on`, `bill_trend`, `query_sql`, and `export_csv`) plus `add_note`, its only writer (so the family can leave the home a note, but never a bill). |
| `home_db_readonly.py` | This server is for the scheduled jobs that only read, so it carries the same 4 read tools (in its own copy of their code, which `test_servers.py` keeps honest) and no writer at all. |
| `pyproject.toml`, `uv.lock`, and `.python-version` | These 3 small files tell uv how to run the servers, on Python 3.14 and with the MCP SDK, and they lock all 31 packages (the SDK and everything that it pulls in) to exact versions. |
| `test_servers.py` | This check starts each server the way a harness does, lists its tools, and makes sure that the two (2) copies of the read tools still agree. The good news is that it only reads, so your database stays exactly as it was. |
| `seed.py` | Here's the demo data generator, which writes 24 months of a Dallas family's bills, receipts, fill-ups, and notes through the servers' own tool functions. |
| `demo6_test.py` | This one records the two (2) staged bills without any harness at all, in order to show you what happens when you forward them. It writes both of them into `home.db`, so be sure to run the seed again afterward. |
| `demo_questions.md` and `answer_key.md` | These hold the 3 questions that the course asks on every harness, 12 more for you to try, what to watch for on each one, and the true numbers for January 5, 2027. Since all 4 harnesses get the same 3 questions, you'll come back to both files in every harness Part. |
| `home.sql` | The dump is the seeded database as text, and it rebuilds `home.db` with one (1) command (which comes in handy, because the binary `home.db` itself stays out of git). |
| `staged_bill_txu.txt`, `staged_bill_txu.eml`, `staged_bill_dwu.txt`, and `staged_bill_dwu.eml` | These are the two (2) bills that the seed holds back on purpose: the December electric bill, and a water bill with a leak in it. You only need them if you give your home a mailbox (that's the optional part at the end of the READMEs for Parts 2 through 5). And don't worry if another file in this folder says "DEMO 2" or "DEMO 6", because those are simply older names for forwarding the electric bill and the water bill. |

## Set It Up in 4 Commands

So, here's the whole setup in 4 commands. Run the first command from an account that can install with Homebrew (usually your own admin account). Then, from the root of this repository, run the other 3 as the user who will run the home (on the course's Mac mini, that's the `home` user):

```bash
brew install node uv
uv python install 3.14
mkdir -p ~/home-db && cp -R home-db/. ~/home-db/ && cd ~/home-db && uv sync --locked
HOME_DB_PATH=./home.db uv run --locked seed.py --end "$(date +%F)" --seed 42
```

The first command installs Node.js and uv with Homebrew (if you don't have Homebrew yet, it comes from brew.sh), and the second one lets uv install Python 3.14 into the folder of the user who runs it (uv keeps its Pythons per user, which is exactly why the user matters here). The third command copies this folder to `~/home-db`, where the homes of all 4 harnesses expect it, and then it builds the servers' environment from the lock file and nothing else. Finally, the fourth writes 24 months of data into `~/home-db/home.db`, with today as the final day, along with a fresh answer key and the two (2) staged bills. Be careful with that last one, because the seed deletes any `home.db` at that path first (so never point it at a home you care about).

Now, why today's date? Well, the home counts "this month" back from the day you ask, so as your data gets older, the milk question finds less and less of it, and after about a month, it comes back with nothing. Therefore, if more than a few days go by, simply run the fourth command again in `~/home-db`. And if you'd rather have the database behind the answer key in this repository, use `--end 2027-01-05` in place of today's date.

## Prove It Before a Harness Ever Sees It

Now, run the check from the same folder:

```bash
uv run --locked test_servers.py
```

It prints one (1) line per server with its tools, then the comparison of the two (2) copies of the read tools, and then the readonly server's refusal to start without a database. Its last line should say ALL CHECKS PASSED, and that's it! From here, each Part's README shows you the line that its harness uses in order to start these servers, and every one of those lines runs `/opt/homebrew/bin/uv run --locked` with the server's own file at the end.
