# Part 4: Pi: The Minimal AI Harness With No Gateway

This page covers everything that Part 4 of "Comparing AI Agent Harnesses" adds, and it points you to everything else. In Part 4, the Intelligent Home runs on its third harness, Pi, which does only one (1) of a gateway's 4 jobs: it runs the agent (and only when something starts it). Now, the good news is that a single job is plenty for the demo on this page, because you start Pi yourself and talk to the home right in your Terminal.

As for the other 3 jobs (keeping the channels open, keeping the schedule, and holding the state), Pi leaves them to you, so the course wrote a few small programs that take care of them. The demo doesn't need any of those programs. However, if you'd like this home to answer you in Discord and read its own mail, the optional part further down this page shows you how to switch on the ones that you need for that.

## What This Part Uses

| Path | What it is |
|---|---|
| `../home-db/home_db_chat.py` | This is the server that the home starts on Pi, with the 4 readers and `add_note`. It's the same file that OpenClaw and Hermes used for the family's chat (the harness is the replaceable part, and the home's memory is not, remember). |
| `pi-intelligent-home/` | This folder holds every other file of the Pi home: the settings of its two (2) agents (in `agent-dirs/`), the identity files, and the files for the optional part (the Home Gateway, the mail watcher, the job scripts, the launchd files, and a few tests). All of them come from the course's Pi guide, and they already use the course's folder names, so you only fill in what's yours (the steps below show you where). The link to the guide lands on this page as soon as the guide has a public address. |
| `../home-db/seed.py` | Here's the course's seed, which fills `home.db` with 24 months of household data and puts an answer key beside it. You only run it if you don't have a Home Database yet. |
| `../home-db/demo_questions.md` and `answer_key.md` | The first one holds the questions (the 3 that you're about to ask, plus 12 more to try), and the second one holds the true numbers for January 5, 2027, so you can check what the home tells you. |
| `../home-db/home_db_mail.py`, `staged_bill_dwu.txt`, and `staged_bill_dwu.eml` | These are only for the optional part: the mail reader's server, and a water bill with a leak in it for you to forward. |

## Build the Home on Pi in 6 Steps

So, the whole thing is 6 steps, and all you need is a Mac with Apple Silicon and an OpenRouter key with a spending limit on it. You don't need a Discord bot or a Gmail address for any of them.

1. **Install the course's Node.js and Python.** The course uses one (1) Node.js 26 and one (1) Python 3.14 for every harness (Hermes is the single exception, because its installer keeps its own copies of both inside `~/.hermes`), so if you built an earlier Part, you have them already. If not, install Homebrew from brew.sh, run `brew install node uv`, and then let uv install Python 3.14 with `uv python install 3.14`, as the user who will run the home (uv keeps its Pythons in each user's own folder).
2. **Have the Home Database ready.** If you built Part 2 or Part 3, then you already have it in `~/home-db`, and you can go straight to step 3. That's the best way to do it, too, because all the homes read the very same file, and you get to compare their answers. (Just keep in mind that the data stops on the day you seeded it, so if that was more than a few days ago, run the last command below again in `~/home-db`.)

   However, if this is your first home, its memory has to go in before anything else, so run these 3 commands from the root of this repository:

   ```bash
   mkdir -p ~/home-db && cp -R home-db/. ~/home-db/
   cd ~/home-db && uv sync --locked
   HOME_DB_PATH=./home.db uv run --locked seed.py --end "$(date +%F)" --seed 42
   ```

   The last one writes 24 months of a Dallas family's bills and receipts into `~/home-db/home.db`, with today as the final day. Be careful with it, because the seed deletes any `home.db` that's already there.
3. **Copy the home's files in, and put your own folder into the paths.** First, be sure to go back to the root of this repository in your Terminal (step 2 may have left you in `~/home-db`), because that's where the second command looks for `part 4/pi-intelligent-home`. (By the way, the course's Pi guide calls this folder `~/intelligent-home`, but the files in this repository already use the new name, so don't worry when the two (2) don't match.) Then the `sed` line puts your own home folder in place of `/Users/home` in every path, so you don't have to hunt those paths down by hand (and the last line simply cleans up the backup copies that `sed` leaves behind):

   ```bash
   mkdir -p ~/pi-intelligent-home
   cp -R "part 4/pi-intelligent-home/." ~/pi-intelligent-home/
   cd ~/pi-intelligent-home
   sed -i.bak -E "s#/Users/home([/<])#$HOME\1#g" agent-dirs/*/mcp.json launchd/*.plist
   rm agent-dirs/*/*.bak launchd/*.bak
   ```

   Don't worry, none of this switches anything on. You now have the home's files where the course keeps them, and that's it.
4. **Install Pi, pinned to one (1) exact version.** Pi ships a release about once a week, and a minor release can carry breaking changes, so the home pins its version inside its own folder. The folder already has a `package.json` (it came along in step 3), so please don't run `npm init` in there. These 3 lines are all you need:

   ```bash
   cd ~/pi-intelligent-home
   npm install --save-exact --ignore-scripts @earendil-works/pi-coding-agent@1.10.0
   ./node_modules/.bin/pi --version
   ```

   Now, don't worry when npm reports a few vulnerabilities at the end. There were 3 when we tested this version on December 21, 2026 (one (1) low and two (2) moderate), and they come from two (2) small packages underneath Pi. So if npm offers you `npm audit fix`, please turn it down, because with `--force`, it can swap the version that you just pinned for another one.

   Then add the home's `node_modules/.bin` folder (that's where the `pi` command lives) to your path, in order to make `pi` mean this pinned copy in every command below:

   ```bash
   echo 'export PATH="$HOME/pi-intelligent-home/node_modules/.bin:$PATH"' >> ~/.zshrc
   source ~/.zshrc && pi --version
   ```
5. **Give the home its agent folder, and connect the Home Database.** Pi keeps everything that belongs to an agent in one (1) folder, and this home gets `~/.pi-home`, with 4 small files in it. Step 3 already put those 4 on your Mac (they're in `agent-dirs/home/`), so now you only have to copy them over:

   ```bash
   mkdir -p ~/.pi-home
   cp ~/pi-intelligent-home/agent-dirs/home/* ~/.pi-home/
   ```

   Take a look at them, because these 4 files are what turns a coding agent into a house manager:

   - `settings.json` holds the model, and it starts out with `qwen/qwen3.8-flash` on OpenRouter (the same one that the files of Part 5 use). You'll pick yours from a menu in step 6, and Pi saves your choice in this file for you. Be sure to notice the empty `defaultTools` list in there, too, because that's the line that takes the shell and the file tools away from the agent. After all, a house manager has no business running shell commands.
   - `SYSTEM.md` tells the agent who it is. Pi introduces itself as a coding assistant until you tell it otherwise, so this file replaces that prompt with the home's own.
   - `mcp.json` connects the Home Database through Pi's own MCP client. Pi has had MCP built in since version 0.99.0 (the same Pi whose creator once wrote a post called "What if you don't need MCP at all?"), so there's nothing to install. The course's slide shows the mail reader's version of this file, by the way, and you'll find that one in `agent-dirs/reader/`.
   - `models.json` asks OpenRouter to use only the providers that don't collect your data, and it does that on every request, no matter which model you pick in step 6. There's one (1) exception, though, because Pi talks to the Claude models in a different format, and this rule doesn't go along with it. So if you ever pick one of those, be sure to set the same rule in the privacy settings of your OpenRouter account.

   The good news is that you don't have to edit any of the 4 by hand. However, if you ever do, be careful with the quotes and the commas. If Pi can't read `settings.json`, it ignores the whole file, and that includes the line that keeps the shell and the file tools away from the agent. So if Pi ever starts with a line that says `Warning: Invalid settings file`, leave it with `/quit`, and fix the file before you ask anything. The same goes for `Warning: models.json error`, because that's the file with your data policy in it.

   Now check the connection, with no model involved at all:

   ```bash
   PI_CODING_AGENT_DIR=~/.pi-home pi mcp list
   ```

   You should see `home_db` connected, with 5 tools. However, if it isn't connected, open `~/.pi-home/mcp.json` and look at the paths, because Pi starts the server with exactly what that file says. If they still say `/Users/home`, go back to `~/pi-intelligent-home`, run the last two (2) lines of step 3, and then copy `mcp.json` again with `cp agent-dirs/home/mcp.json ~/.pi-home/` (please leave the other 3 files alone, so you don't lose your model if you've already picked one). And the file looks for uv where Homebrew puts it on Apple Silicon, so if `which uv` prints another path, be sure to use that one instead.
6. **Open Pi, pick your model, and ask the home.** From here on, Pi's own menus guide you. So first, open Pi in the home's folder:

   ```bash
   cd ~/pi-intelligent-home
   PI_CODING_AGENT_DIR=~/.pi-home pi
   ```

   Now, why that folder? Well, Pi reads the house rules from the `AGENTS.md` file in there, all by itself, every time you start it. The second line matters just as much, because it tells Pi to keep your key and your model in `~/.pi-home`. So please don't open this home by typing `pi` alone.

   The first time, Pi greets you with a warning that starts with `No models available. Use /login`. Don't worry, because that's simply Pi asking you for a key. If you don't see it, then Pi already found an AI key somewhere on your Mac, but the steps are still the same. And you only have to do these 3 things once:

   1. **Give Pi your OpenRouter key.** Type `/login openrouter`, and press Enter twice (the first one only accepts Pi's suggestion). Next, use the arrow keys in order to go down to `Sign in with an API key`, and press Enter. Then paste your key, and press Enter again. Just be careful if somebody else can see your screen, because Pi shows the key in plain sight until that last Enter.
   2. **Pick your model.** Please don't skip this one! As soon as Pi has your key, it picks a model on its own (a coding model called `moonshotai/kimi-k2.7-code`) and saves that one as your default. So type `/model`, press Enter, and type `qwen3.8-flash` in order to find the course's model on the list. If you built Part 2 or Part 3 with another Qwen model, look for that one instead, so you can compare the homes on the same model. Now press Control-S, and not Enter. (Enter picks the model for this session only, while Control-S makes it your default.) Pi confirms it with a line that starts with `Default model:`.
   3. **Check the Home Database.** Type `/mcp`, press Enter, and you'll see it on the list. Then press Escape in order to close that list.

   Now look for your Qwen model's name at the bottom of the screen. If it's there, type the 3 questions from the next section, and that's it, you're in business! When you're done, `/quit` takes you back to your shell. And the next time, the two (2) lines at the top of this step are all you need, because Pi remembers both your key and your model.

   Of course, a few things may look odd along the way, so here's what they mean:

   - You may see a line that says it's downloading `fd`, but only the first time. That's just a small helper that Pi uses in order to find files.
   - If you see `Error: 401` instead of an answer, then OpenRouter didn't accept your key. Pi saves whatever you paste without checking it first, so type `/login openrouter` again, and paste the right one.
   - Pi keeps your key in `~/.pi-home/auth.json`, and it's in plain text. Only your own user can open that file, but please never share it or put it into git (and this is where that spending limit helps you sleep at night). If you'd rather not leave the key there, `/logout` takes it out again.

## The Demo, Word for Word

**Ask the Home Again, This Time on Pi.** Type these 3 questions into Pi, one at a time. They're the same 3 questions that the course asks on every harness, word for word, so you can compare the answers:

1. How much did we spend on milk this month?
2. How much did we spend on gasoline last year, and what did we pay per gallon?
3. Is my power bill going up?

## What the Results Should Look Like

If you kept the Home Database from an earlier Part, the answers should match what that home gave you, because it's the very same file. (Of course, that only holds if you ask on the same day, and if you haven't forwarded a bill to any of your homes since then.) And if you ran the seed in step 2, it wrote a fresh `~/home-db/answer_key.md` for today, so look under questions 1, 6, and 9.

The copy of the key in this repository, `../home-db/answer_key.md`, was computed for January 5, 2027, and here's what it says for that day:

- **Milk:** 13 purchases and $65.30 for the last 30 days (and a good home tells you which window it used, because "this month" could mean the calendar month as well).
- **Gasoline:** 78 fill-ups in 2026, $2,658.05 for 896.4 gallons, or about $2.97 per gallon (that's all the dollars divided by all the gallons, and not the average of the prices at the pump).
- **The power bill:** the latest bill is $130.82, which is 36.5 percent below the 12-month average of $206.03, because it's a fall bill. However, that average is up about 6.1 percent over the year before, because the rate went up in March 2026.

Of course, most answers measure their window from the day you ask, so a different number is the calendar talking, not a bug. What you really want to look for is the tool call, because Pi shows it to you right on the screen. If there isn't one, then the home answered from memory (no matter how good the numbers look), so type `/new` and ask again.

## Optional: Add Discord and Email

Now, the course explains the 3 jobs that Pi leaves to you, but the demo above doesn't need them, so these steps are for you if you'd like to message the home from your phone, or forward it a real bill. You'll need a Discord bot for the home, the home's own Gmail address with an app password, and a 1Password service account with its command-line tool (`brew install 1password-cli`), because the home's job scripts (the ones in `jobs/`) read their secrets from there.

The good news is that you don't have to write any code, because step 3 of the build already put the course's programs into `~/pi-intelligent-home` (all but the mail reader's server, `home_db_mail.py`, which lives in `~/home-db` with the other servers). And if you'd like to know why a certain line is there, the course's Pi guide explains every line, so most of the steps below tell you which Part of it to read. (Of course, those are the guide's Part numbers and not this course's, and so are the ones in the comments of the files. And where the guide's job names start with `com.home`, the ones in this repository start with `com.pi`, so you can always tell them apart from the jobs of another harness.)

1. **Put the secrets in 1Password.** The jobs look for 3 items in a vault named `Home`, and in each one, they read the field named `credential` (so be sure to create them as API Credential items, because that type comes with the field). The items are `OpenRouter`, `Discord bot`, and `Gmail app password`. Next, create the service account, and let it read that vault and nothing else. Then copy its token and run these two (2) lines, because the Keychain is where the jobs look for it:

   ```bash
   security add-generic-password -U -s home-op-token -a home -w "$(pbpaste)"
   pbcopy < /dev/null
   ```

   The second line simply empties your clipboard, so that the token doesn't sit there for the rest of the day (Part 6 of the guide has the whole story). Now, there's one (1) more thing to know about the OpenRouter key. The Home Gateway shares `~/.pi-home` with the demo, and Pi always uses the key that you saved there with `/login` before the one from 1Password. So if you ever change your key, be sure to change it in both places.
2. **Give the mail reader an agent folder of its own.** The agent that reads your mail isn't the one that answers you, so it gets its own folder, `~/.pi-reader`, with its own prompt and its own `mcp.json`. That one starts `home_db_mail.py` and lists only `record_bill` and `record_purchase`, so the reader can write a bill down, but it can't look anything up. Then both agents get `home-tools.ts`, a 94-line extension that gives the home its Discord tools and checks every tool call against a list:

   ```bash
   mkdir -p ~/.pi-reader/extensions ~/.pi-home/extensions
   cp ~/pi-intelligent-home/agent-dirs/reader/* ~/.pi-reader/
   cp ~/pi-intelligent-home/home-tools.ts ~/.pi-reader/extensions/
   cp ~/pi-intelligent-home/home-tools.ts ~/.pi-home/extensions/
   PI_CODING_AGENT_DIR=~/.pi-reader pi mcp list
   ```

   As soon as that last line shows you `home_db` with two (2) tools, your reader is ready. (If it doesn't connect, look at the paths again, the same way as in step 5 of the build, except that this time, the file is `~/.pi-reader/mcp.json`. And if you had to change the path of uv over there, change it in this file as well, and in `~/pi-intelligent-home/jobs/watcher.sh`.)
3. **Switch on the Home Gateway for Discord.** Pi has no chat channel of its own, so the home brings a small gateway: 3 TypeScript files that run on top of Anthropic's Discord channel server (Part 9 of the guide walks you through every one of them). Now, that server is Anthropic's and not ours, so it isn't in this repository. Here's how you fetch it from theirs (it's about 1,000 lines of somebody else's code, and they can change it at any time, so feel free to read it before you go on):

   ```bash
   mkdir -p ~/pi-intelligent-home/discord-server && cd ~/pi-intelligent-home/discord-server
   for f in server.ts package.json ACCESS.md; do
     curl -fsSO https://raw.githubusercontent.com/anthropics/claude-plugins-official/main/external_plugins/discord/$f
   done
   npm install --ignore-scripts
   ```

   Next, it's the bot's turn. In the Discord Developer Portal, turn on its Message Content Intent (that's the switch that lets a bot read what people write), and be sure that the bot is in a Discord server that you're in, too, because it can't receive a DM from you otherwise. Then there are 3 things left for you to do by hand:

   - In `~/pi-intelligent-home/launchd/com.pi.gateway.plist`, put your numeric Discord user ID in place of `&lt;your snowflake&gt;` (a snowflake is simply Discord's word for an ID). And if you picked another model in step 6 of the build, look for `HOME_MODEL` in the same file, and put your model's slug in place of `qwen/qwen3.8-flash` there (the `openrouter/` in front of it stays), because that's where the gateway takes its model from.
   - In `~/pi-intelligent-home`, open `IDENTITY.md` and `USER.md`, and fill in the home's name, your own, and your family's. While you're in `USER.md`, be sure to put your email address in place of `you@example.com`, because the gateway hands both files to the agent at the start of every session (and that's how the home knows who it works for).
   - At the end of `~/.pi-home/SYSTEM.md`, add this sentence: "Reply in Discord with the discord_reply tool." Be careful with that one, though, because the demo in your Terminal reads the very same file, and it may try to answer you in Discord from then on. So if you'd like to repeat the demo later, take that sentence out first.

   Of course, if another harness is still answering your bot (OpenClaw or Hermes), stop it before you go on, because a bot token can serve only one (1) harness at a time. On OpenClaw, you do that with `openclaw gateway stop --disable` (without that flag, the Gateway comes back the next time you log in), and on Hermes, it's `hermes gateway stop`. Now you can switch on the Home Gateway:

   ```bash
   mkdir -p ~/Library/Logs/pi ~/Library/LaunchAgents
   cp ~/pi-intelligent-home/launchd/com.pi.gateway.plist ~/Library/LaunchAgents/
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.pi.gateway.plist
   tail -f ~/Library/Logs/pi/gateway.log
   ```

   Once the log says `home gateway up`, press Control-C in order to leave it, and send your bot a DM: "Hello?" Please don't skip that one, because your first message is how the home finds out where to reach you.
4. **Switch on the mail watcher.** Two (2) small Python files, `mail_gate.py` and `watcher.py`, look at the home's Gmail every 60 seconds. A message reaches the reader only when two (2) things are true: it comes from your address, and Gmail verified that it really does (Gmail's check is called DMARC, and it looks at the sender's domain). That means a stranger's mail never reaches a model at all. You don't have to take my word for it, though, because there's a test that throws 31 unusual messages at `mail_gate.py`:

   ```bash
   cd ~/pi-intelligent-home
   uv run --project ~/home-db test/gate_cases.py
   ```

   Its last line should say `31 cases, 0 wrong`. Next, in `~/pi-intelligent-home/launchd/com.pi.watcher.plist`, put the home's Gmail address into `HOME_MAIL_USER` and your own address into `HOME_MAIL_ALLOW`. Then mark everything in the home's inbox as read, because the watcher reads every unread message the moment it starts, and switch it on:

   ```bash
   cp ~/pi-intelligent-home/launchd/com.pi.watcher.plist ~/Library/LaunchAgents/
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.pi.watcher.plist
   ```

   Now take a look at `~/Library/Logs/pi/watcher.log`. If it says that it's `watching` the home's address `every 60 seconds`, and there's no `poll failed` right below that line, then the home is reading its own mail (Part 10 of the guide has the rest). As for the other 3 launchd files (the hourly check, the Monday summary, and the nightly backup), please leave them in their folder for now, because launchd loads every file that it finds in `~/Library/LaunchAgents` the next time you log in, and the backup wants a git repository that you don't have yet.
5. **Forward a water bill with a leak in it.** In order to see all of it work together, start with a question in Discord: "Is my water bill going up?" Well, with the data for January 5, 2027, the answer is no, because the sprinklers stop in September, so the fall bills drop every year. (On any other day, look up spare C in your answer key first, because the test needs a no before the leak.)

   Then open a new email from your own address to the home's address, paste in the text of the fresh copy that the seed wrote beside `home.db` (that's `~/home-db/staged_bill_dwu.txt`), and send it. However, don't send the `.eml` file as it is, because its From line is the utility's, and the watcher drops mail that doesn't really come from you.

   Within a minute or so, the DM should show a confirmation like "Recorded bill 95: Dallas Water Utilities, water, 172.6 USD." (the number and the amount depend on your own database). Now ask the same question again, and this time it should come back with a yes: the new bill is about 40 percent above the 12-month average, it shows more than twice the water of the same month last year, and the home can tell you why, because the bill itself names a leak. Not bad for a harness that can't hold a bot connection or watch a mailbox on its own, huh?
