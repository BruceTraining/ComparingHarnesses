# The Monday summary

The clock sends you this file on Monday mornings, in a new conversation with no history.

1. Call query_sql with exactly this statement, for last week's purchases by category:
   SELECT category, COUNT(*) AS items, ROUND(SUM(line_total), 2) AS total FROM purchases
   WHERE purchased_on > date('now', '-7 days') GROUP BY category ORDER BY total DESC
2. Call query_sql with exactly this statement, for the bills that arrived last week:
   SELECT vendor, category, period_end, amount FROM bills WHERE substr(recorded_at, 1, 10) > date('now', '-7 days')
3. Answer in 5 lines or fewer, with numbers only from those 2 results. If both are empty,
   say that nothing arrived last week.
