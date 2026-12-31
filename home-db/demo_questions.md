# The Demo Questions: 3 Live Ones, and 12 More to Try

The course asks the same 3 questions on all 4 harnesses, word for word, because that's the fairest way to compare them (all 4 homes read the same database, so on the same day, they should all give you the same answers). So here they are, in the order that builds the story:

1. **How much did we spend on milk this month?** (question 1 below)
2. **How much did we spend on gasoline last year, and what did we pay per gallon?** (question 6 below)
3. **Is my power bill going up?** (question 9 below)

Now, type them into the chat screen of the harness that you're using: the Control UI on OpenClaw, the `hermes --tui` screen on Hermes Agent, Pi's own screen in your Terminal, or the web window on the DeepSeek Harness. Be sure to open it with the full command from that Part's README, because a plain `pi` or a plain `dsh web` starts a harness that has never heard of your home (or of your milk).

So the rest of this page is the full list of 12 questions, plus 3 spares. The 3 from above are in there too, as questions 1, 6, and 9, so the other 9 and the spares leave you with 12 new ones for when you get curious. Each entry tells you what to type, which Home Database tool a good answer comes from, and what to watch for, and the true numbers are in `answer_key.md` (which `seed.py` writes again for the day you run it).

## Groceries

1. **"How much did we spend on milk this month?"** (live)
   Tool: `spend_on("milk", months=1)`. Watch for: `spend_on` measures the last 30 days, not the calendar month, so in the first week of January the answer covers most of December. A good home says which window it used. If it answers "this calendar month" with a single purchase, ask the follow-up: "And last month?"

2. **"How much do we spend on milk in a year, and how often do we buy it?"**
   Tool: `spend_on("milk")`. Watch for: the count includes the organic half gallons, because the reader normalized both receipt lines to `milk`. That's the normalization doing its job, and it's worth 10 seconds of your attention.

3. **"Which store gets the most of our grocery money?"**
   Tool: `query_sql` (sum by store, fuel excluded). Watch for: a home that includes the fuel brands in the ranking. If it does, say "groceries only" and let it correct itself; the `category` column exists for exactly this.

4. **"What did we buy last Saturday?"**
   Tool: `query_sql` on `purchases` by date. Watch for: the raw receipt lines (`KRO 2% MILK 1 GAL`) next to the normalized names. This is the question that shows you the database is made of real receipt text, not summaries.

5. **"What is our average grocery month, and which month was the highest?"**
   Tool: `query_sql` grouped by month. Watch for: the home should say which 12 months it used.

## Gasoline

6. **"How much did we spend on gasoline last year, and what did we pay per gallon?"** (live)
   Tool: `query_sql` where `category = 'fuel'`. Watch for: the average price per gallon should be total dollars divided by total gallons, not the average of the per-fill prices. A good home gets this right because `quantity` holds the gallons.

7. **"How many gallons did we buy in July compared with January?"**
   Tool: `query_sql`, sum of `quantity` by month. Watch for: ask "which July?" if the answer does not say; the database holds two (2) of them.

## Utility Bills

8. **"What was the August electric bill, and how many kilowatt-hours did we use?"**
   Tool: `query_sql` on `bills`, or `bill_trend("electric")` and read the row. Watch for: the vendor name (TXU Energy) and the period dates coming back with the number, which is the provenance the `sources` table was built for.

9. **"Is my power bill going up?"** (live)
   Tool: `bill_trend("electric")`. Watch for: the honest answer has two (2) halves. The latest bill (November) is far below the 12-month average, because it is November. The 12-month average itself is up about 6 percent over the 12 months before, because of the rate change in March 2026 that the notes mention. A home that reads the notes gets the "why" as well as the "what".

10. **"How does this August compare with last August?"**
    Tool: `query_sql` on `bills`. Watch for: the dollars running about 6.5 points ahead of the kilowatt-hours, which is the rate increase showing up again (+7.0 percent in dollars and +0.5 percent in usage with `--end 2027-01-05`). However, the usage itself changes with `--end` (anywhere from about 10 percent less to 10 percent more), so be sure to read the fresh key on the day you ask. From September 13, 2027 on, the gap is gone, because both Augusts in the database sit on the new rate.

11. **"How big is the winter gas bill compared with the summer one?"**
    Tool: `bill_trend("gas", months=24)` or `query_sql`. Watch for: a ratio, about 3 to 1, and the CCF numbers behind it.

12. **"How many gallons of water did we use in August, and when is the next water bill due?"**
    Tool: `query_sql` on `bills` where `category = 'water'`. Watch for: the due date of the most recent bill, which is the only date question in the set.

## Spares

- **A. "Is there anything I should be worried about?"**
  Tool: `bill_trend` for each category with `months=24`. Before the staged bill is forwarded, nothing is more than 20 percent above the same period last year. So this is the question to ask right BEFORE you forward the electric bill, in order to hear "no" first and then watch it turn into "yes".

- **B. "Show me the receipt behind that number."**
  Tool: `query_sql` joining `purchases` to `sources`. Watch for: the sender and the subject of the email the row came from. This is the "every number has a receipt" promise from Part 1, cashed in.

- **C. "Is my water bill going up?"**
  Tool: `bill_trend("water")`. Watch for: before you forward the staged water bill, the latest one sits below its 12-month average or close to it (the sprinklers stop in September, so the fall and winter bills drop), and the answer is no. Once the home records the staged bill, the latest one is about 40 percent above the average, with more than twice the gallons of the same period last year, and the bill's own text names a leak. It's the water twin of question 9, and it's the question to ask right BEFORE and right AFTER you forward that bill.

## Extra: Forward the Electric Bill to Your Home

No demo in the course does this one, because it needs a mailbox for the home (the optional part of the Part 2 README covers it). It's well worth trying on your own, though, and it takes about 4 minutes.

1. First, ask spare A, and get the "nothing to worry about" answer. (If the home worries about the gas bill instead, ask it to compare each bill with the same period a year earlier, because every gas bill looks scary in December.)
2. Now, open a new email from your own address to the home's address, paste in the text of `~/home-db/staged_bill_txu.txt`, and send it. With `--end 2027-01-05`, it's the December 2026 TXU bill, which `seed.py` held back on purpose: 1,650 kWh after a 9-day freeze, for an amount that's about 35 percent above the 12-month average and about 50 percent above December 2025 (so if you seeded another date, expect other numbers).
3. Within about a minute, the mail reader records it, and the confirmation lands in Discord: "Recorded bill 95: TXU Energy, electric, 270.65 USD." That's with `--end 2027-01-05` (and it's 95, not 96, because the seed holds back the latest water bill too). With any other date, of course, the number is whatever the fresh seed makes it.
4. If you built the standing orders from Part 13 of the OpenClaw guide (they're a check that the home runs on a schedule, and the last section of this page explains them), run that job by hand instead of waiting 30 minutes: `openclaw automations list`, then `openclaw automations run <job-id> --wait`. The ALERT arrives in your Discord DM with the home, and the `notes` table gains the "ALERT sent" row.
5. Ask spare A again. The answer changed, and the home can say why.

## Extra: Forward the Water Bill to Your Home

This one is the same idea with a different bill, and it takes about 3 minutes. It was written for the Pi home (the optional part of the Part 4 README), but any home with a mailbox can do it.

1. First, ask spare C, and get the "no" answer. (With `--end 2027-01-05`, you will, and on any other date, be sure to look up spare C in your answer key before you start.)
2. Now, open a new email from your own address to the home's address, paste in the text of `~/home-db/staged_bill_dwu.txt`, and send it. It's the latest Dallas Water Utilities bill, which `seed.py` held back on purpose and gave a leak: about 14,400 gallons in a period with no sprinklers, more than twice the same period last year. Just be sure that you don't attach the `.eml` file instead, because Pi's mail watcher reads only the body of a message. (In testing, an attached copy reached the reader as a 1-line note with no bill in it, so nothing was recorded.)
3. Within about a minute, Pi's mail watcher hands it to the mail reader, and the reader records it with `record_bill`. Then the confirmation lands in Discord: "Recorded bill 96: Dallas Water Utilities, water, 172.6 USD." (that's with `--end 2027-01-05`, and the number is whatever the fresh seed makes it). Now, if you're wondering why it's 96 and not 95, that's because every home in this course opens the same `~/home-db/home.db`, so the electric bill from the section above is already in it. And if you skipped that one, then the water bill is bill 95.
4. Ask spare C again. The answer changed, and the home can say why.

## Extra: The Standing Orders

A standing order is a check that the home runs on a schedule, and it speaks up only when something needs your attention. Now, the OpenClaw guide's first one compares the latest bill with its 12-month average, and it was written when the database held two (2) bills. With 24 months of Dallas data, that rule alerts every December (gas) and every August (electric), because a seasonal bill is always far above its own yearly average (the answer key shows both rules side by side, under spare A). So use the version that knows about seasons instead:

```text
Check the electric and gas bills with bill_trend, using months 24. For each category, compare the latest bill with the bill for the same period one year earlier. If the latest bill is more than 20 percent higher than that earlier bill, and no note says an ALERT was sent for that bill, send a message that starts with the word ALERT, then call add_note with 'ALERT sent for <vendor> <period_end>'. If nothing needs attention, reply exactly NO_REPLY.
```

That prompt goes into the `--message` of the standing-orders job in Part 13 of the OpenClaw guide (`openclaw automations edit <job-id> --message "..."` changes it on a running home), and into the equivalent scheduled task in the other 3 harnesses. Now, the staged electric bill sets off the ALERT under both rules, so you can try either one, but the seasonal rule is the one that you'd want to live with.

Now, be sure to notice the last call in that prompt, because it decides which server the job needs. `add_note` lives in `home_db_chat.py`, and not in `home_db_readonly.py`, so the job that runs the standing orders has to use the chat server (or borrow an agent that has it). On OpenClaw that happens on its own, because the job runs as `main`, and `main` holds the `home_db_chat` tools.

A job that only reads (a Monday summary, say) is the one that gets `home_db_readonly.py`. However, if you give the standing orders the read-only server by mistake, the home can still read the bills, but it can't write the "ALERT sent" note, so the same ALERT arrives on every single run.
