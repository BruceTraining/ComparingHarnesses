# Part 1: The Intelligent Home Isn't the Smart Home

Part 1 of "Comparing AI Agent Harnesses" introduces the idea that the rest of the course builds 4 times (once per harness). Then it opens up the single piece that never changes: the Home Database and its 3 small MCP servers. Since all 4 harnesses share that code, it lives in `home-db/` at the top of this repository, so this folder holds nothing but the page you're reading right now.

## What Part 1 Leaves You With

Every later Part leans on the 4 ideas below, so here they are, in the same order that the slides teach them.

1. **An agent harness** is the software that wraps a language model and gives it hands: channels to talk through, tools to call, memory to keep, and a schedule to run on. In other words, if the model is the engine, the harness is the car around it. OpenClaw, Hermes Agent, Pi, and the DeepSeek harness are the 4 we compare, and they differ on security, on memory, and (quite a bit) on how much they do without asking you first.
2. **The 6 types of interfaces** are the 6 ways that you (or a program) can reach a harness. So, first of all, the Command Line is a program that reads a command, prints its answer, and exits, and the TUI is a program that takes over the whole terminal, like vim or tmux. The GUI is a windowed application with no commands to remember, and the Web is a web server bound to a port, reached from any browser.

   Then there are the two (2) interfaces for programs. The SDK is a package you import, so the agent runs inside your own program, and the API is an interface that a separate program calls from the outside in order to drive the agent. Now, every harness Part counts which of the 6 the harness ships itself, and the scorecard in Part 6 adds them up.
3. **The Intelligent Home** is a house manager, not a remote control. Simply stated, it has its own Gmail address, its own Discord account, and its own memory (the Home Database, one (1) SQLite file with 5 tables). It reads, remembers, reasons, and speaks up, and it never buys anything. Remember this line, because you'll see every Part come back to it: the harness is the replaceable part, and the home's memory is not.
4. **The Home Database and its 3 MCP servers** are 4 small Python files: `home_db.py` holds the schema for the 5 tables and the connection, and the 3 server files import it. `home_db_mail.py` gives the mail reader its two (2) writers, and `home_db_chat.py` gives the family's chat 4 readers plus a single writer for notes. Then `home_db_readonly.py` gives the 4 readers, and nothing else, to the scheduled jobs that only read. Every harness starts the servers it needs in the same way (as a subprocess that speaks MCP over stdio), so you'll see only the wiring change from one harness to the next.

## Read the Code in the Same Order as the Slides

Now, the slides trim the code in order to fit it on screen, so here's the order to read the full files in, along with what to look for in each one.

| Step | File | What to look for |
|---|---|---|
| 1 | `home_db.py` | The `SCHEMA` string holds the 5 CREATE TABLE statements, and the `source_id` column in bills and in purchases points at the sources table (those are the green arrows in the tables diagram). |
| 2 | `home_db.py` | `connect()` opens the database in two (2) ways: a writer creates the tables when they're missing, and a reader is read-only twice, first with `mode=ro` and then with `PRAGMA query_only` (so a reader would have to get past two (2) locks in order to change a row). |
| 3 | `home_db.py` | `log()` leaves a trail behind every write, `add_source()` keeps the email behind every bill and purchase, and their `?` placeholders keep a model's text out of the SQL itself (be sure to notice that neither one pastes a value into the SQL string). |
| 4 | `home_db_mail.py` | Simply stated, the `MCPServer` line, the `@server.tool()` decorator, and `server.run()` are what make this file an MCP server, and the `__main__` guard lets `seed.py` import the tools without starting one. |
| 5 | `home_db_mail.py` | In `record_bill`, the name, the docstring, and the type hints are everything the model sees before it calls the tool, and the string that it returns is what the model reads back (word for word, so it's worth writing carefully). |
| 6 | `home_db_mail.py` | In `record_purchase`, `item_raw` keeps the receipt's own text, and `item` is the model's clean name for that line, saved in lowercase (and that pair is the secret behind the milk question). |
| 7 | `home_db_chat.py` | Notice that `spend_on` and `bill_trend` both open the database read-only, and that `spend_on` answers in a single sentence, while `bill_trend` gives a summary line and then one (1) line per bill, newest first. |
| 8 | `home_db_chat.py` | `query_sql` refuses anything but a SELECT and returns up to 200 rows, which keeps the model's answers short. `export_csv`, on the other hand, checks the table name against the list of 5 before it builds any SQL, and then it hands back every row of that table (just as its docstring promises). |
| 9 | `home_db_chat.py` | `add_note` is the only writer on the family's server, and it writes to the notes table (plus the activity row that every write gets) and nowhere else. |
| 10 | `home_db_readonly.py` | The same 4 readers as the chat server sit here with no writer at all, and the last lines refuse to create an empty database (so if `home.db` is missing, it fails loudly instead of answering from nothing). |

## Try It, If You'd Like

Nothing in Part 1 needs to run. However, if you'd like to see the servers answer before Part 2, set up `home-db/` with the 4 commands in its own README, and then be sure to run its check from `~/home-db`:

```bash
uv run --locked test_servers.py
```

It starts each server the way a harness does, lists its tools (two (2) for the mail server, 5 for the chat server, and 4 for the readonly server), and ends with ALL CHECKS PASSED. The good news is that it only reads, so your database stays exactly as it was. Then, when you get to Part 2, `part 2/README.md` connects two (2) of those very same servers (the mail server and the chat server) to OpenClaw.
