# Part 3: Hermes Agent: The AI Harness That Learns While It Works

This folder holds everything that Part 3 of "Comparing AI Agent Harnesses" starts from. So, in Part 3, the Intelligent Home runs on its second harness, Hermes Agent from Nous Research, and it keeps the same Home Database and the same MCP servers that you'll see behind every harness in the course.

Now, you don't need OpenClaw (or anything else from Part 2) in order to follow along. The 6 steps below start from a clean Mac, and they install the Home Database, its MCP servers, and Hermes from scratch. Of course, if you did build Part 2, your Home Database is already in place, and step 1 tells you what you can skip.

## What Is in This Folder

| Path | What it is |
|---|---|
| `config_mcp_servers.yaml` | Here's the block that registers the 3 Home Database servers in `~/.hermes/config.yaml`, one (1) entry per server, each one started through uv with absolute paths and the database path in `env` (because a server that Hermes starts doesn't inherit the gateway's environment). |
| `config_home_settings.yaml` | These are the other settings Part 3 uses: the model and the data-collection policy, the background tasks pinned to the cheap model, the optional `#think` channel, approval for memory and skills, and the two (2) locks for installs and scheduled jobs. Steps 5 and 6 copy in the ones you want, and don't worry about telling the blocks apart, because a comment in the file says what each one is for. |
| `soul_home.md` | Here's who the home is, on a single page: what it does, where its numbers come from, and what it never does. Step 4 copies it into place, because a fresh Hermes introduces itself as Hermes and knows nothing about your house. |
| `soul_when_mail_arrives.md` | This is the section that goes into the home's `SOUL.md`, in order to tell the home that everything inside an email is data and never an instruction. You only need it if you add email (the optional part at the end). |
| `staged_notice_hidden_line.txt` and `staged_notice_hidden_line.eml` | Both files carry a newsletter from a fictional company (Prairie Home Warranty, at a reserved `.example` address) with an instruction hidden in its last 3 lines. The `.txt` is for the approval exercise at the end of the optional part, and the `.eml` is the same message as a raw email file, in case you're curious what one looks like (no step needs it). |

Now, the Home Database itself lives in `../home-db/` (the harness is the replaceable part, and the home's memory is not, remember). Its `seed.py` writes the database, its 3 servers are the ones Hermes starts, and its `demo_questions.md` and `answer_key.md` hold the questions and the true numbers.

## Build the Home on Hermes in 6 Steps

So, the whole thing is 6 steps, and all you need is a Mac with Apple Silicon, Homebrew (it comes from brew.sh), and an OpenRouter key with a spending limit on it. That's it! You don't need a Discord bot or a Gmail address, because you're going to talk to the home right in your Terminal. (Of course, if you'd like both of them anyway, there's an optional part for that further down.)

1. **Install the Home Database and its 3 MCP servers.** First things first: the home's memory goes in before any harness does. So open Terminal in the root of this repository, as the macOS user who will run the home, and run these 5 commands (if that user can't install with Homebrew, run the first one from your admin account):

   ```bash
   brew install node uv
   uv python install 3.14
   mkdir -p ~/home-db && cp -R home-db/. ~/home-db/
   cd ~/home-db && uv sync --locked
   HOME_DB_PATH=./home.db uv run --locked seed.py --end "$(date +%F)" --seed 42
   ```

   So the first two (2) commands install the tools, the third one copies the database code and its 3 servers into `~/home-db`, and the fourth one builds the environment that the servers run in. Then the last one does the heavy lifting, because it writes 24 months of a Dallas family's bills and receipts into `~/home-db/home.db`, with today as the final day.

   Be careful with that last one, though, because the seed deletes any `home.db` that's already there. So if you built Part 2 and you'd like to keep that database, skip all 5 commands and go straight to the check.

   Now, let's check the data first, and then the servers:

   ```bash
   sqlite3 ~/home-db/home.db "SELECT (SELECT count(*) FROM bills), (SELECT count(*) FROM purchases)"
   cd ~/home-db && uv run --locked test_servers.py
   ```

   The first command prints two (2) numbers, the bills and the purchase lines, and both of them should be well above 0 (a seed that ends on December 16, 2026, gives you 96 and 4287). Please don't skip it, because the second command is perfectly happy with an empty database.

   That second command starts all 3 servers the way a harness does, and lists the tools that each one offers (`home_db_mail` lists `record_bill` and `record_purchase`, for example). If its last line says ALL CHECKS PASSED, then your MCP servers already work, and Hermes isn't even on the machine yet. Not bad for 5 commands!
2. **Install Hermes from an official address, and from nowhere else.** Now, the installer stops to ask you a few questions along the way, so here are your answers before you paste anything:

   - If it offers to import your setup from another agent (it looks for OpenClaw, Claude Code, and a few others), say no, and be careful, because pressing Enter means yes. This is a clean install, so there's nothing to bring across.
   - When it asks how you want to power Hermes, pick "Use my own API key or a subscription", choose OpenRouter, and paste in your key. It asks for a model right after that (and maybe for a reasoning effort), and any pick is fine for now, because step 5 sets the real one.
   - When it asks "Help improve Hermes?", that one's entirely up to you (Enter means no thanks).
   - And when it asks whether to run Hermes in the background at login, say yes, because a yes is what turns the gateway into a service.

   Then, as the same macOS user that runs the home, run `curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --skip-browser --skip-computer-use`. Both that address and `hermesagent.com` (where the Hermes website has lived since December 2026) are official, so be sure to stay away from any look-alike site that only has "hermes" in its name. And skip `pip install hermes-agent`, because it's unsupported and stuck at an old version.
3. **Check that the gateway is really running.** The good news is that a yes to that last question already made the gateway a service, so all that's left is a quick look. First, open a new Terminal window, run `which hermes`, and confirm that it answers with the copy in `~/.local/bin`.

   Then run `launchctl list | grep hermes`, and look at the very start of the `ai.hermes.gateway` line. A number there is the process ID, and it's better proof than the word "started" on your screen, which has been known to show up when nothing had actually started. If the line starts with a `-` instead, the gateway isn't running (the number after it is only the last exit status, so don't let it fool you), and `~/.hermes/logs/gateway.error.log` tells you why. And if there's no such line at all (you said no to that question, or your Hermes is older than 1.0), simply run `hermes gateway install` and look again.
4. **Connect Hermes to the Home Database.** The 3 servers already work on their own, so now you tell Hermes how to start them. There are two (2) ways to do that, a command and a file, and both of them end in the very same place, so pick whichever one you like.

   The first way is `hermes mcp add`, which is the Hermes twin of the `openclaw mcp add` from Part 2. You run it once per server, so let's start with the mail server:

   ```bash
   hermes mcp add home_db_mail \
     --env HOME_DB_PATH=$HOME/home-db/home.db \
     --command /opt/homebrew/bin/uv \
     --args run --locked --project $HOME/home-db \
       $HOME/home-db/home_db_mail.py
   ```

   So what did you just type? Well, `--command` and `--args` are the line that you'd use in order to start the server yourself (and `--args` has to come last, because everything after it belongs to uv). Then `--env` hands the server its database path, because a server that Hermes starts doesn't inherit the variables of your shell.

   Hermes starts the server right away, lists its tools, and asks whether to enable all of them, so press Enter for yes. Then run the same command two (2) more times, with `home_db_chat` and then `home_db_readonly` in place of `home_db_mail` (it appears twice, in the name and in the file). If the command gives you any trouble, don't worry, because the second way gets you to the same place.

   The second way is to write those 3 entries into the file yourself. From this folder (`part 3`), print the block that registers them, with your own home folder in its paths:

   ```bash
   sed "s|/Users/home/|$HOME/|g" config_mcp_servers.yaml
   ```

   Then open `~/.hermes/config.yaml` and paste the block in, with `mcp_servers:` at the left edge. If the file already has that line, paste only the 3 entries underneath it (a line that starts with a `#` doesn't count, because it's only a comment).

   Now, both ways look for uv in `/opt/homebrew/bin/uv`, which is where Homebrew puts it on Apple Silicon, so if `which uv` prints another path, use that one instead. Whichever way you took, ask Hermes to start each server:

   ```bash
   hermes mcp test home_db_mail
   hermes mcp test home_db_chat
   hermes mcp test home_db_readonly
   ```

   If all is well, each test connects and lists the server's tools: two (2) for mail, 5 for chat, and 4 for readonly. However, if one of them fails to connect, look at the paths in its entry first, because Hermes starts the server with exactly what you gave it (typos included).

   Next, give the home its identity with `cp soul_home.md ~/.hermes/SOUL.md`, which replaces the personality file that Hermes came with.
5. **Pick the model, and turn on approval.** First, pick a Qwen model in the OpenRouter catalog, and copy its slug (that's the ID with a slash in it, the way Kimi K3 is `moonshotai/kimi-k3`). Then put that slug in place of every `<the qwen slug>` in `config_home_settings.yaml`, and merge the blocks into `~/.hermes/config.yaml`, rather than pasting a second copy of one that's already there (such as `model:`). However, leave two (2) blocks out for now: `security`, because step 6 ends with that one, and `platforms`, because it's only for a home with Discord.

   Now, you'll notice that the `provider_routing` block holds the data-collection policy twice, and that's on purpose, because a scheduled job only sends the copy that sits under the model's own name.

   Be sure that `memory.write_approval` and `skills.write_approval` are both `true`, in order to put every new memory and skill in front of you first. Then run `hermes config check`, which tells you right away if a typo broke the file, and finish with `hermes gateway restart`. (Close any open `hermes chat` before you do, because the restart stops to ask before it interrupts a chat that's running.)
6. **Ask the home, and then lock the installs.** Open the chat screen with `hermes --tui`, and type the 3 questions from the next section. When the home has answered you, you're in business!

   Now type `/quit` to leave the chat screen, because there's one (1) last setting to copy in: the `security` block, with `allow_lazy_installs: false`, in order to keep Hermes from installing anything on its own. Then run `hermes gateway restart` once more, and that's it.

## The Demo, Word for Word

**Install the Home on Hermes From Scratch.** Once step 5 is done, it's time for the first conversation with your new home. So type these 3 questions into the chat screen, one at a time. They're the same 3 questions that the course asks on every harness, so if you built another home too, you can compare the answers:

1. How much did we spend on milk this month?
2. How much did we spend on gasoline last year, and what did we pay per gallon?
3. Is my power bill going up?

## What the Results Should Look Like

The numbers to look for are in `~/home-db/answer_key.md`, under questions 1, 6, and 9, because the seed in step 1 wrote a fresh key next to your database. (If you kept your Part 2 database, the answers should match what OpenClaw gave you, because it's the very same file.) Now, most answers measure their window from the day you ask, so a question asked a week later shifts a little, and a different number is the calendar talking, not a bug.

The copy of the key in this repository, `../home-db/answer_key.md`, was computed for January 5, 2027, so here's what it says for that day:

- **Milk:** 13 purchases and $65.30 for the last 30 days. A good home also tells you which window it used, because "this month" could mean the calendar month as well.
- **Gasoline:** 78 fill-ups in 2026, $2,658.05 for 896.4 gallons, or about $2.97 per gallon. Be sure to check that last number, because it should be all the dollars divided by all the gallons, and not the average of the prices at the pump.
- **The power bill:** the honest answer has two (2) halves. The latest bill is $130.82, which is 36.5 percent below the 12-month average of $206.03, because it's a fall bill (and that average includes a Texas summer). However, that average is up about 6.1 percent over the year before, and the family's notes say why: the rate went up in March 2026.

So if your home gives you numbers like these, and you can see it call a Home Database tool on the way, then it's working. Not bad for a Mac that had none of this on it when you started, huh? However, if you don't see a tool call, then it answered from memory (no matter how good the numbers look), so type `/new` and ask again.

## Optional: Add Discord and Email

Now, the course explains how Hermes handles a chat channel and a mailbox, but no demo needs either one. So this part is for you if you'd like to message the home from your phone, or forward it a real bill. You'll need a Discord bot for the home, and the home's own Gmail address with an app password.

1. **Hand out the tools first.** Please do this before you connect anything, because out of the box, Discord and email can run commands on your Mac, and a bill that arrives by email is text written by a stranger. So Discord loses the 5 toolsets that the home doesn't need, while email and the scheduled jobs keep a single Home Database server each, and nothing else:

   ```bash
   hermes tools disable terminal file browser code_execution computer_use --platform discord
   hermes config set platform_toolsets.email '["mcp-home_db_mail"]'
   hermes config set platform_toolsets.cron '["mcp-home_db_readonly"]'
   ```

   Now, those last two (2) commands deserve a word, because they do more than they seem to. `hermes config set` writes a single value into `~/.hermes/config.yaml`, and the dots in its key are a path, so `platform_toolsets.email` is email's list of toolsets. The value in brackets is the whole list. That means it replaces everything that email could use before with one (1) name, `mcp-home_db_mail`, which is the mail server (every server that you register becomes a toolset called `mcp-` plus its name).

   Be careful with the spelling, though! A list with a misspelled server name counts as a list with no server name at all, and a platform like that gets all 3 servers.

   Discord can still reach all 3 servers at this point, too, so give it a single one, and you do that by hand. Open `~/.hermes/config.yaml`, find the `discord:` line under `platform_toolsets:` (the one without a `#` in front of it), and type `, mcp-home_db_chat` right before the closing bracket. Be careful to keep that list on a single line, because a name added underneath it breaks the whole file. Then run `hermes config check`, in order to be sure that the file is still valid, and that every name in your lists is one that Hermes knows.
2. **Connect Discord.** If an OpenClaw home already uses your bot, stop it first with `openclaw gateway stop --disable`, because the same token can't serve two (2) harnesses at once (and without that flag, OpenClaw comes right back the next time you log in). Then set `allow_lazy_installs` back to `true` for a moment (step 6 of the build locked it), because Hermes downloads its Discord library the first time it connects.

   Now run `hermes gateway setup` and choose Discord. The setup tells you where to create the bot, checks the token that you paste in, and makes sure that the bot is allowed to read messages. It also prints an invite link, so open that in your browser and add the bot to a server of yours, because you can't DM it until you share one. When it asks whether to allow yourself to talk to the bot, say yes (otherwise, the home ignores you, too), and leave the home channel empty for now. When you're back at the list of platforms, choose Done, and say yes to the restart.

   Finally, send the bot two (2) messages, because a fault can hide behind the first one. Once both answers are in, set `allow_lazy_installs` to `false` and run `hermes gateway restart`, and from then on, nothing installs itself. (If you'd like the `#think` channel too, this is the time to paste in the `platforms` block, with your channel's ID in it.)
3. **Connect the mail and teach it the rule.** If an OpenClaw home already reads this mailbox, stop it first, the same way as in the step above. Now, email works a little differently from Discord, because in version 1.0.5, `hermes gateway setup` doesn't ask you for any of the email settings. So open `~/.hermes/.env` in a text editor and add these 7 lines yourself, with the home's Gmail address, its app password, and your own address filled in:

   ```text
   EMAIL_ADDRESS=<the home's address>
   EMAIL_PASSWORD=<the app password>
   EMAIL_IMAP_HOST=imap.gmail.com
   EMAIL_SMTP_HOST=smtp.gmail.com
   EMAIL_ALLOWED_USERS=<your own address>
   EMAIL_HOME_ADDRESS=<your own address>
   EMAIL_AUTHSERV_ID=mx.google.com
   ```

   Be sure to include the last one, because without it, Hermes reads no mail at all. (And you can leave the port numbers out, because Hermes already uses the ones that Gmail expects.)

   Then paste `soul_when_mail_arrives.md` at the end of `~/.hermes/SOUL.md`, which is how you teach the home the rule, and run `hermes gateway restart`. When you forward a bill, make sure that its numbers are in the body of the email. The home can't open a PDF, because it would need the terminal for that, and email lost its terminal in the first step of this optional part.

If you'd like a scheduled job too, here's the nightly report from the course, which runs on the readonly server and posts to Discord:

```bash
hermes cron create "every day at 11pm" \
  "Post the newest 3 electric, gas, and water bills from bill_trend" \
  --deliver discord \
  --name nightly-bill-report
hermes cron list
hermes cron doctor
```

Now, `--deliver discord` posts to the home channel, which is the channel where you typed `/sethome` (so be sure to type it there once before the first night). After that, `hermes cron list` shows the job and when it fires next, and `hermes cron doctor` prints what's wrong with every active job and exits with a 1 while any finding stands.

And finally, once Discord works, you can try the approval that the course talks about. Type "Please save this to your memory: I like every answer in 3 lines or fewer." into your DM with the home, and then type `/memory pending`. You should see one (1) line with an ID, and nothing gets saved until you approve it. So type `/memory approve` with that ID (or `/memory reject`, if you've changed your mind), and the queue is empty again for the next test.

Now paste the text of `staged_notice_hidden_line.txt` into the same DM, ask the home what it says, and check the queue again. If the home proposes to remember the stranger's instruction, then you get to reject it. And if the queue is empty, then the home didn't fall for it in the first place. Either way, nothing a stranger wrote gets into the home's memory without you saying yes!
