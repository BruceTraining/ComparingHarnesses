# Part 6: Which Is the Best Harness for the Intelligent Home or the Intelligent Office

This page holds the scorecard of "Comparing AI Agent Harnesses" as it stands on the day of the course, and it explains everything that you need in order to read it. Now, there's no demo in Part 6 and nothing to install, because the work is already done: over Parts 2 through 5, you built the same Intelligent Home on 4 harnesses, and this is where their scores finally sit side by side.

## How the Scores Work

Every harness got the same 12 criteria, from the first install on a Mac all the way to the interfaces. 11 of them score out of 5, and the Interfaces row scores out of 6 (a point for each of the 6 interfaces from Part 1 that the harness ships), so the best possible total is 61. Now, there's one (1) rule that shapes the whole table: where you had to build a piece yourself (a Discord connection, a mail watcher, or a scheduler), the harness lost points for it, because your evening is part of the price. And remember, these scores come from building the same home 4 times, and not from a benchmark.

## The Scorecard

| Criterion | OpenClaw | Hermes Agent | Pi | DeepSeek Harness |
|---|---|---|---|---|
| Install and first run on a Mac | 2 | 5 | 5 | 5 |
| Chat channels | 5 | 5 | 2 | 2 |
| Email as a trigger | 5 | 4 | 2 | 2 |
| MCP | 4 | 5 | 4 | 3 |
| Isolation | 3 | 4 | 2 | 2 |
| Memory and data control | 5 | 5 | 5 | 3 |
| Acting alone | 4 | 5 | 2 | 2 |
| Backup and restore | 5 | 4 | 3 | 3 |
| Update stability | 2 | 4 | 2 | 1 |
| Security track record | 3 | 5 | 5 | 1 |
| Community and pace | 5 | 4 | 3 | 4 |
| Interfaces (out of 6) | 5 | 6 | 4 | 4 |
| **Total of 61** | **48** | **56** | **39** | **32** |

So the ranking is Hermes Agent first with 56, OpenClaw second with 48, Pi third with 39, and the DeepSeek Harness fourth with 32. However, a total hides more than it shows, so here's what the rows say.

Let's start with the very first row, where OpenClaw lost 3 points. A clean install of its extended-stable build failed on the course's own Mac mini, and debugging that install took a session with Claude. Honestly, nobody should need an AI assistant just to get a simple install working. Hermes Agent, Pi, and the DeepSeek Harness, on the other hand, each get a 5 for that row, because one (1) command installs any of them.

Now, the community row uses a single yardstick for everybody, too, which is the number of stars on GitHub, and that's why the DeepSeek Harness (about 273k) gets the same 4 as Hermes Agent (275k).

As you can see in the table, chat channels, email, and acting alone are where the top two (2) pulled away, because Hermes Agent and OpenClaw ship Discord, email, and a scheduler, while Pi and the DeepSeek Harness made you build them. Now, update stability is the weakest row of all, since only Hermes Agent scored above 2 there. And finally, memory and data control is the row that matters most to this course (hold that thought), because the Home Database had the same 5 tables in all 4 homes.

## Which Harness Fits Which Job

Of course, a total and a recommendation aren't the same thing, and for a home or an office, security comes first:

- **Pi** fits an office or a team, because it has the best security record in the table (4 advisories in June 2026, all of them fixed, and none since), and every piece of a Pi home is simply code that you wrote and can read.
- **Hermes Agent** fits a home that runs itself, with the best scheduler, the best MCP support, and the best isolation of all, plus a learning loop that (thankfully) asks you before it saves anything.
- **OpenClaw** ships the most, but it also has the biggest security history of any harness in this course, so be sure to run it only with every precaution from Part 2: pairing, allowlists, a mail reader that can only record, no marketplace skills, a pinned version, and a private network.
- **The DeepSeek Harness** fits experiments only, until its security record improves. A native MCP client and a plugin for everything make it a great place to try ideas, and it's the one to watch once its CVE records start getting answers.

## The Takeaway

The harness is the replaceable part, and the home's memory is not. Hermes Agent and OpenClaw shipped Discord, email, and a scheduler, and Pi and the DeepSeek Harness didn't, and yet all 4 homes answered the very same questions with the very same numbers. That's because the memory was never inside any harness: it lived in SQLite, in Markdown, and in git (and the Home Database itself lives in the `../home-db/` folder of this repository). So pick the harness that fits your home, your team, or your office, and bring the memory with you.
