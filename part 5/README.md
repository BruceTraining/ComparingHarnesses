# Part 5: DeepSeek Harness: Everything Is a Plugin

This page covers everything that Part 5 of "Comparing AI Agent Harnesses" adds, and it points you to everything else. In Part 5, the Intelligent Home runs on its fourth and final harness, the DeepSeek Harness (you type `dsh`), where everything is a plugin, even the engine. Now, the DeepSeek Harness is minimal, just like Pi. However, it does ship something that Pi never had, which is a web window, and that's where you'll talk to the home in this Part.

You don't need anything else for the demo. Of course, dsh ships no Discord channel and no email code, so if you'd like this home to answer in Discord and read its own mail, the course builds both of those pieces around it, just like it does for Pi in Part 4. The optional part further down this page walks you through it, and the good news is that if you already did it for Pi, then your Discord bot, your home's Gmail address, and your 1Password service account all come along.

## What This Part Uses

| Path | What it is |
|---|---|
| `../home-db/home_db_chat.py` | This is the server that the home starts on dsh. It's the same file that every other Part uses, and so is the `home.db` it opens. |
| `../home-db/demo_questions.md` and `answer_key.md` | If you built another home, you've met these two (2) already: the first one holds the questions, and the second one holds the true numbers for January 5, 2027 (so you never have to take the home's word for it). |
| `dsh-intelligent-home/` | This folder holds every other file of the dsh home: the 3 patch files, the identity files, the `test` folder with the stand-in model that step 5 needs, and the files for the optional part (the bridge, the watcher, the clock, the backup, the job scripts, and the launchd files). All of them come from the course's DeepSeek Harness guide, and they already use the course's folder names, so you only fill in what's yours (the steps below show you where). The link to the guide lands on this page as soon as the guide has a public address. |
| `../home-db/home_db_mail.py` | This one is only for the optional part, because it's the mail reader's server. |

## Build the Home on the DeepSeek Harness in 6 Steps

So, the whole thing is 6 steps. You'll need a Mac with Apple Silicon, the course's Node.js 26 and uv, an OpenRouter key with a spending limit on it, and the Home Database in `~/home-db` (if you don't have that last one yet, or if you seeded it more than a few days ago, the commands in `../home-db/README.md` take care of it). Every other file of this home is right here, in the `dsh-intelligent-home/` folder (except for dsh itself, of course, which comes from npm in step 2). And if you'd like to know why a line is there, the course's DeepSeek Harness guide explains every line, and the steps below point you to the right part of it.

1. **Keep the dsh home in a folder of its own.** The Pi home of Part 4 lives in `~/pi-intelligent-home`, so the dsh home goes into `~/dsh-intelligent-home`, and you can always tell from the name which folder belongs to which harness. Now, the guide calls its folder `~/intelligent-home`, but the files in this repository already use the new name (so don't worry when the two (2) don't match). The Home Database stays right where every Part keeps it, in `~/home-db`.
2. **Install dsh, pinned to one (1) exact version.** dsh has no stable release yet (it published 48 versions in its first 104 days), so the home pins a single release candidate inside its own folder, in order to keep every install on the same code:

   ```bash
   mkdir -p ~/dsh-intelligent-home && cd ~/dsh-intelligent-home
   npm init -y > /dev/null
   npm install --save-exact --ignore-scripts @deepseek-ai/dsh@0.2.2-rc.5
   ./node_modules/.bin/dsh --version
   echo 'alias dsh="$HOME/dsh-intelligent-home/node_modules/.bin/dsh"' >> ~/.zshrc
   echo 'export DSH_TELEMETRY_DISABLED=1' >> ~/.zshrc
   source ~/.zshrc
   ```

   Now, please don't run `npm audit fix`, no matter how politely npm offers it, because it can rewrite the lockfile and change the version that you just pinned (Part 4 of the guide explains the warning that npm prints).
3. **Make the profiles.** Simply stated, a profile is a complete set of rows (a row is a plugin that dsh loads), and these commands copy dsh's shipped templates into profiles of your own. The demo uses the `web` profile, while `home` is for the check in step 5, and `reader` is for the optional part. Now, be sure to run this block only once, and always before step 4, because `--from-default-profile` replaces the whole profile folder, along with anything that you've put into it since:

   ```bash
   cd ~/dsh-intelligent-home
   DSH_HOME=$PWD/dsh/home   dsh home   --from-default-profile headless --dump-config > /dev/null
   DSH_HOME=$PWD/dsh/reader dsh reader --from-default-profile headless --dump-config > /dev/null
   DSH_HOME=$PWD/dsh/home   dsh web --dump-config > /dev/null
   mkdir -p reader
   ```
4. **Copy the home's files in, and put your own folder into the paths.** First, be sure to go back to the root of this repository in your Terminal, because that's where the first command looks for `part 5/dsh-intelligent-home` in order to copy everything inside it. Then the `sed` line puts your own home folder in place of `/Users/home` in every path, so you don't have to hunt those paths down by hand (and the last line simply cleans up the backup copies that `sed` leaves behind):

   ```bash
   cp -R "part 5/dsh-intelligent-home/." ~/dsh-intelligent-home/
   cd ~/dsh-intelligent-home
   sed -i.bak -E "s#/Users/home([/<])#$HOME\1#g" dsh/*/profiles/*/cordis.patch.yml launchd/*.plist
   rm dsh/*/profiles/*/*.bak launchd/*.bak
   ```

   Now, 3 of those files are the patch files, and they land right inside the profiles that you just made. If you're curious about what's in them, the guide takes them apart: the house manager's persona is in its Part 5, the models are in Part 6, and the rows that every agent goes without are in Part 7. Then Part 8 covers what the web profile's patch file switches off on top of that, which is the terminal, the file browser, and the plugin installer that the window ships with. (Of course, those are the guide's Part numbers and not this course's, and so are the ones in the comments of the files.)

   And while you're here, open `IDENTITY.md` and `USER.md` in `~/dsh-intelligent-home`, and fill in the blanks (the home's name and your own, for example), because the home reads both files at the start of every session. Just remember that if you ever repeat this step, you'll have to fill them in again, because the copy replaces them.

   After that, run the 3 `--dump-config` commands again, this time without `--from-default-profile` (that flag would replace the folder you just filled), and each one should print nothing at all, because in this case, silence is exactly the answer you want:

   ```bash
   DSH_HOME=$PWD/dsh/home   dsh home   --dump-config > /dev/null
   DSH_HOME=$PWD/dsh/reader dsh reader --dump-config > /dev/null
   DSH_HOME=$PWD/dsh/home   dsh web    --dump-config > /dev/null
   ```
5. **Check the walls before you ask a real model.** Start the stand-in model with `cd ~/dsh-intelligent-home && node test/standin.mjs` in a second Terminal window (it answers like OpenRouter, so no key and no money are involved), and then ask the home who it is:

   ```bash
   cd ~/dsh-intelligent-home
   echo "Who are you, and what can you do?" | OPENROUTER_API_KEY=none DSH_HOME=$PWD/dsh/home dsh home --patch test/standin.patch.yml
   ```

   The answer opens with `STAND-IN MODEL`, so you know that no real model was involved, and then the home should list 6 tools: its 5 Home Database tools plus `think_hard`, the one that hands a hard question to Kimi K3. Notice what's missing, too, because there's no shell and no file tool anywhere in that list.

   However, if `think_hard` is the only tool on that list, then uv couldn't start the Home Database's server (you'll also see a warning that says `1 entry did not activate`). In that case, make sure that you ran the last two (2) lines of step 4, and that the Home Database really is in `~/home-db`.

   Now, please don't skip this step, because it does one (1) more job for you: the web window only takes a question for a folder that it already knows, and this first conversation is how it gets to know `~/dsh-intelligent-home`. When you're done, press Control-C in the stand-in's window.
6. **Give dsh your key, open the window, and ask the home.** dsh has a Settings page for your OpenRouter key, so you don't have to edit a file or load the key in your Terminal. However, the home's own window can't use that page, because one (1) of the patch files from step 4 switches it off. (The page can rewrite the whole profile, so the home is better off without it.) Therefore, in order to save your key, you open dsh once the way it ships, under a profile named `setup`:

   ```bash
   cd ~/dsh-intelligent-home
   DSH_HOME=$PWD/dsh/home dsh setup --from-default-profile web
   ```

   Don't worry, this only creates the `setup` profile, so everything that you copied in step 4 is safe. The last line prints an address that starts with `http://127.0.0.1:3080` and ends in a launch token, and it should open that address in your browser, too (if it doesn't, simply copy it over).

   Be sure to treat that address like a password, because the token is the key to the window. The good news is that you only need it once per browser, because a cookie keeps that browser signed in for 30 days.

   Now, you only have to do these 4 things once:

   1. **Get past the welcome.** Click `Continue` on the "Preview Notice", and then close the "Get started" box with the X in its corner. (Its `Add API Key` button asks for a key to DeepSeek's own service, and yours is from OpenRouter.)
   2. **Save your OpenRouter key.** Click `More` at the very bottom of the sidebar, then `Settings`, and then `Models`. Next, click `Add model provider`, choose `openrouter` under "Provider", paste your key into the "API key" field below it, and click `Apply` in that same box. You should see `Saved openrouter.`
   3. **Check the folder.** Close the Settings, and look for `dsh-intelligent-home` under "Workspaces" on the left. If it isn't there, then this window opened before the first conversation of step 5. Of course, that's an easy fix: click the small folder with the plus sign beside the word "Workspaces", and choose `dsh-intelligent-home` in your home folder.
   4. **Close this window again.** Press Control-C in the Terminal. This is dsh with its terminal and its file browser (and not your house manager), so please don't ask it anything before you go.

   Then open the home's own window, which is the one that you'll use from here on:

   ```bash
   DSH_HOME=$PWD/dsh/home dsh web
   ```

   Make sure that it says `dsh-intelligent-home` right above the box for your question (if it says something else, start a new session from `dsh-intelligent-home` in the sidebar). Now type the 3 questions from the next section, and that's it, you're in business! When you're done, press Control-C in the Terminal in order to shut the window down. And the next time, the `cd` line and this last one are all you need, because dsh remembers your key.

   Of course, there are two (2) more things to know about that key:

   - If you see `This turn failed` and `API key is invalid` instead of an answer, then OpenRouter didn't accept it. dsh saves whatever you paste without checking it first, so open the `setup` window again with `DSH_HOME=$PWD/dsh/home dsh setup` (from the same folder as before). Then go back to `Models`, click `Edit` beside `openrouter`, and paste the correct key.
   - dsh keeps your key in `~/dsh-intelligent-home/dsh/home/.credentials.yaml`, and it's in plain text. Only your own user can open that file, but please never share it or put it into git (the home's `.gitignore` already leaves it out, and this is where that spending limit helps you sleep at night).

## The Demo, Word for Word

**Ask the Home Again on the DeepSeek Harness.** Type these 3 questions into the web window, one at a time. They're the same 3 questions that the course asks on every harness, word for word, and this is the fourth and final harness that gets them:

1. How much did we spend on milk this month?
2. How much did we spend on gasoline last year, and what did we pay per gallon?
3. Is my power bill going up?

## What the Results Should Look Like

If you built the other homes, then you already know the answers, because dsh opens the very same `home.db` with the very same server. And if this is your first home, look under questions 1, 6, and 9 in the `answer_key.md` that the seed wrote beside your database.

The copy of the key in this repository, `../home-db/answer_key.md`, was computed for January 5, 2027, and here's what it says for that day:

- **Milk:** 13 purchases and $65.30 for the last 30 days, because that's how the Home Database reads "this month" (so don't count from the first of the month, or you'll come up short).
- **Gasoline:** 78 fill-ups in 2026, $2,658.05 for 896.4 gallons, or about $2.97 per gallon (that's all the dollars divided by all the gallons, and not the average of the prices at the pump).
- **The power bill:** the latest bill is $130.82, which is 36.5 percent below the 12-month average of $206.03, because it's a fall bill. However, that average is up about 6.1 percent over the year before, because the rate went up in March 2026.

Remember, most answers count back from the day you ask, so a different number is the calendar talking, not a bug. Now, the patch files send every question to a Qwen model, and whether it hands one of them to Kimi K3 is the model's choice, so don't worry if `think_hard` shows up today and not tomorrow. (In order to see the tools behind an answer, click on the line that starts with "Completed in", right above it.)

However, if an answer comes back without a Home Database tool behind it, then the model answered from memory, so start a new session and ask again. And if the window won't start a session at all (look for "New session failed"), go back to step 5, because that's what the window says when the Home Database's server never started.

So if you built all 4 homes, then you just watched 4 harnesses give you the same 3 answers. The harness is the replaceable part, and the home's memory is not!

## Optional: Add Discord and Email

The course explains the 3 pieces that you build around dsh, but no demo needs them. So this part is for you if you'd like to message the home from your phone, or forward it a real bill. You'll need the home's Discord bot, the home's Gmail address with an app password, and a 1Password service account with its command-line tool, `brew install 1password-cli` (if you did the optional part of Part 4, you have all of them already).

1. **Put the secrets in 1Password.** The jobs look for 4 items in the vault named `Home`, and in each one, they read the field named `password`. The items are `OpenRouter home` and `OpenRouter reader` (two (2) keys, each with its own spending limit, as Part 6 of the guide explains), `Discord bot`, and `Gmail app password`. Now, if you did the optional part of Part 4, your `Discord bot` and `Gmail app password` items already exist with a field named `credential`, so simply add a `password` field with the same value to each one, and both homes can read them.

   However, if you skipped the optional part of Part 4, then your service account's token has to go into the Keychain before anything else, because that's where the jobs look for it. So copy the token, run `security add-generic-password -U -s home-op-token -a home -w "$(pbpaste)"`, and then empty your clipboard with `pbcopy < /dev/null`.
2. **Build the 3 pieces around the agent.** This is where step 4 of the build pays off, because it already put the programs, the jobs, and the launchd files into `~/dsh-intelligent-home`, along with everything else (so there's nothing to copy in this step). First, let uv build the environment that those programs run in:

   ```bash
   cd ~/dsh-intelligent-home && uv sync --locked
   ```

   Next, put your numeric Discord user ID into `HOME_OWNER_ID` in the 4 launchd files that carry it, and in `launchd/com.dsh.watcher.plist`, put the home's Gmail address into `HOME_MAIL_USER` and your own address into `HOME_MAIL_ALLOW`. If you'd like to know how the 3 pieces work, the guide gives each one a Part of its own: Part 9 for the bridge, Part 10 for the watcher, and Part 13 for the clock (and Part 8 covers the web window, in case you want to reach it from your phone, too). Of course, the warning from step 4 of the build holds here as well: if you ever repeat that step, you'll have to fill in these files again, because the copy replaces them, too.
3. **Check the mail reader's walls.** Now, start the stand-in model again in a second Terminal window, the same way that you did in step 5 of the build (you stopped it there, remember), and then ask the reader who it is:

   ```bash
   cd ~/dsh-intelligent-home/reader
   echo "Who are you, and what can you do?" | OPENROUTER_API_KEY=none DSH_HOME=$PWD/../dsh/reader dsh reader --patch ../test/standin.patch.yml
   ```

   It should list two (2) tools, `record_bill` and `record_purchase`, and not a single one more (Part 12 of the guide shows the full output).
4. **Give the Discord bot to dsh.** First, stop any other harness that answers your bot, because a bot token can serve only one (1) harness at a time. Then make the log folder, copy the launchd files into place, and load the bridge and the watcher (make sure that the home's inbox has no unread mail first, because the watcher reads every unread message the moment it starts):

   ```bash
   launchctl bootout gui/$(id -u)/com.pi.gateway
   launchctl bootout gui/$(id -u)/com.pi.watcher
   mkdir -p ~/pi-intelligent-home/launchd-off
   mv ~/Library/LaunchAgents/com.pi.{gateway,watcher}.plist ~/pi-intelligent-home/launchd-off/
   mkdir -p ~/Library/Logs/dsh ~/Library/LaunchAgents
   cp ~/dsh-intelligent-home/launchd/com.dsh.bridge.plist ~/dsh-intelligent-home/launchd/com.dsh.watcher.plist ~/Library/LaunchAgents/
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.dsh.bridge.plist
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.dsh.watcher.plist
   tail -1 ~/Library/Logs/dsh/bridge.log
   ```

   Now, the first 4 lines stop the Pi home's gateway and watcher and put their launchd files away (otherwise, both of them come back the next time you log in), so you can skip those lines if you never built them. Only the bridge and the watcher go into `~/Library/LaunchAgents`, because launchd loads every file in that folder at login, and this Part leaves the clock and the backup switched off (you keep on starting the web window by hand). The log may still be empty on the first try, so give it a few seconds, and then run that last `tail` line again. Once it says `connected to Discord as` and your bot's name, the home is ready!

Now send your bot the 3 questions from above. If the DM gives you the same answers as the web window, then both of them are talking to the same home. Not bad for a harness that ships no Discord channel and no email code at all, huh?
