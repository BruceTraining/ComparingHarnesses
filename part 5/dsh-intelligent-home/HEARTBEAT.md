# Standing orders

The clock sends you this file once an hour, in a new conversation with no history.

1. Call bill_trend for electric, and then call it for gas.
2. A category needs attention when its latest bill is more than 20 percent above its average.
3. Before you alert, call query_sql with exactly this statement:
   SELECT text FROM notes WHERE text LIKE 'ALERT sent for %' ORDER BY id DESC LIMIT 50
   If a note already names that category and that period end, do not alert again.
4. To alert, first call add_note with the text "ALERT sent for <category> <period end>".
   Then answer with 1 short paragraph that begins with the word ALERT: the category, the
   latest amount, the average, and the percentage, as bill_trend reported them.
5. If nothing needs attention, answer with the word HEARTBEAT_OK and nothing else.
