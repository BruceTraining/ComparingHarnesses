# Comparing AI Agent Harnesses

Welcome to the repository for the O'Reilly live course "Comparing AI Agent Harnesses" by Bruce Hopkins. In this course we build the same thing 4 times (once per harness): the Intelligent Home, an agent with its own Gmail address, its own Discord account, and its own memory. So we build it first on OpenClaw, then on Hermes Agent, then on Pi, and finally on the DeepSeek Harness. Now, the harness is the replaceable part and the home's memory is not, which is why the files in this repository are organized the way they are.

## What Is in Each Folder

Every harness Part of the course has a folder of its own, and inside each one, `README.md` gives you the steps to try that Part's demo yourself (with every demo prompt word for word), right next to any file that belongs to that Part alone. Parts 1 and 6 are the exceptions, of course, because neither one has a demo. So the folder of Part 1 holds a single page that walks you through the code in `home-db/` and tells you what to carry into Part 2, and the folder of Part 6 holds the scorecard.

However, the home's memory belongs to every Part at once, so it lives in a folder of its own at the top of this repository: `home-db/`. You copy it to your machine once, and from then on, every harness starts the very same MCP servers from those files.

| Folder | What it holds |
|---|---|
| `home-db/` | This is the Home Database that every Part shares: `home_db.py` and its 3 small MCP servers, the 3 files that tell uv how to run them, a check for the servers, the demo data generator, the demo questions with their answer key, and two (2) staged bills that you can forward to a home of your own. Its own README walks you through the whole setup in 4 commands, so be sure to start there. (You only set it up once, but the last of the 4 commands is worth a second trip on any later day, because it brings the data up to date.) |
| `part 1/` | Part 1 is The Intelligent Home Isn't the Smart Home, and it has no demo: it holds the idea, the 3 identities, the 6 types of interfaces that every later Part counts, and a guided read through the code of the Home Database and its 3 MCP servers in `home-db/`. |
| `part 2/` | Part 2 is OpenClaw 2.0: The All-in-One Gateway, and it is where the home is born. So the folder holds the steps that build the Home Database and register its servers with OpenClaw, and then you ask the home 3 questions about milk, gasoline, and the power bill. Hold on to those 3, because every harness after this one gets them too. |
| `part 3/` | Part 3 is Hermes Agent: The AI Harness That Learns While It Works. Here, you install the same home on its second harness from scratch, with the same Home Database underneath. So this folder holds the Hermes files that the home needs: the 3 MCP entries, the settings, the file that tells the home who it is, and a newsletter with an instruction hidden in it (which you can show to the home on purpose, if you add Discord). |
| `part 4/` | Part 4 is Pi: The Minimal AI Harness With No Gateway. Pi runs the agent and nothing else, so you talk to the home right in your Terminal. The folder holds the steps, plus a subfolder called `pi-intelligent-home/` with the files of this home, and that includes the small programs that give it Discord and email (in case you want more than the demo). |
| `part 5/` | Part 5 is DeepSeek Harness: Everything Is a Plugin. The same home comes together a fourth time, assembled from plugins, and this time, you talk to it in a web window. So the folder holds the steps, plus a subfolder called `dsh-intelligent-home/` with the files of this home (dsh itself comes from npm, of course, and the Home Database stays in `home-db/`, because every Part shares that one). |
| `part 6/` | Part 6 is the scorecard and the close, and it is where the 4 harnesses (and the same home, built 4 times over) are finally added up side by side. |

## Before You Start

So, what do you need in order to follow along? The good news is that the list is short:

- You should be comfortable with the command line, and you should have a basic familiarity with Python and Node.js (OpenClaw itself runs on Node.js, and the Home Database is 4 small Python files, 3 of them MCP servers).
- You should have used an AI assistant such as ChatGPT or Claude as a user, because at the end of the day the home talks the same way. You type a question, and it answers in plain English.
- You need a virtual machine or a spare computer if you want to build the home yourself (a Mac mini is what the course uses, and the steps in every Part are written for a Mac with Apple Silicon).
- You need Node.js 26 and Python 3.14 in every Part, and you install each of them once, because all 4 harnesses in this course share the same two (2). Well, almost: Hermes's installer keeps private copies of the same release lines for its own use (and Hermes runs only on 3.14, which is why the course pins it). On a Mac, Homebrew (from brew.sh) installs Node.js and a small tool called uv (`brew install node uv`), and then uv installs Python 3.14 with `uv python install 3.14` (run that one as the user who runs the home, because uv keeps its Pythons in each user's own folder). From then on, uv runs every Python program in the course, so the Home Database travels unchanged from harness to harness.
- You need an OpenRouter account with a spending limit on its key, and that's the only account that the demos ask for. After all, you talk to each home in its own chat screen, so there's no Discord and no Gmail to set up first (unless you want them, of course).
- If you'd like to message the home from your phone, or forward it your bills, then you'll also need a Discord account and a brand new Gmail address for the home (not yours, and never yours), plus a 1Password service account for Pi and the DeepSeek Harness. Don't worry about any of those now, though, because they belong to the optional part at the end of the READMEs for Parts 2 through 5.

That's it! Everything else is explained in the Part that needs it.
