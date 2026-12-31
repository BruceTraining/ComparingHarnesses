#!/usr/bin/env python3
"""home_db_chat: the family chat's MCP server. It answers questions, and its only writer is add_note."""
import csv
import io

from mcp.server.mcpserver import MCPServer

from home_db import TABLES, connect, log, now

server = MCPServer("home_db_chat")


@server.tool()
def spend_on(item: str, months: int = 12) -> str:
    """Spending on one normalized item over the last N months: total, monthly average, and count."""
    with connect(readonly=True) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(line_total), 0) AS total, MIN(purchased_on) AS first, "
            "MAX(purchased_on) AS last FROM purchases WHERE item = ? AND purchased_on >= date('now', ?)",
            (item.lower().strip(), f"-{int(months)} months")).fetchone()
        if row["n"] == 0:
            return f"No purchases of {item} in the last {months} months."
        return (f"{item}: {row['n']} purchases totaling {row['total']:.2f} over the last {months} months "
                f"({row['total'] / months:.2f} per month on average), first {row['first']}, last {row['last']}.")


@server.tool()
def bill_trend(category: str, months: int = 12) -> str:
    """Bills in one category over the last N months, newest first, with the average and the latest change."""
    with connect(readonly=True) as conn:
        rows = conn.execute(
            "SELECT vendor, period_end, amount, currency, usage_qty, usage_unit FROM bills "
            "WHERE category = ? AND recorded_at >= datetime('now', ?) ORDER BY period_end DESC",
            (category.lower(), f"-{int(months)} months")).fetchall()
        if not rows:
            return f"No {category} bills in the last {months} months."
        amounts = [r["amount"] for r in rows]
        avg = sum(amounts) / len(amounts)
        change = 100.0 * (amounts[0] - avg) / avg if avg else 0.0
        lines = [f"{r['period_end']}: {r['amount']:.2f} {r['currency']} ({r['usage_qty']} {r['usage_unit']})" for r in rows]
        return (f"{len(rows)} {category} bills, average {avg:.2f}, latest is {change:+.1f}% versus the average.\n"
                + "\n".join(lines))


@server.tool()
def query_sql(sql: str) -> str:
    """Run one read-only SELECT against the Home Database. Anything else is refused. Returns up to 200 rows."""
    if not sql.strip().lower().startswith("select"):
        return "Refused: only SELECT statements are allowed."
    with connect(readonly=True) as conn:
        rows = conn.execute(sql).fetchmany(200)
        if not rows:
            return "No rows."
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(rows[0].keys())
        writer.writerows([tuple(r) for r in rows])
        return out.getvalue()


@server.tool()
def export_csv(table: str) -> str:
    """Return one whole table (bills, purchases, notes, activity, or sources) as CSV text."""
    if table not in TABLES:
        return f"Refused: table must be one of {', '.join(TABLES)}."
    pages, offset = [], 0   # query_sql returns at most 200 rows, so read the table 200 rows at a time
    while (page := query_sql(f"SELECT * FROM {table} ORDER BY id LIMIT 200 OFFSET {offset}")) != "No rows.":
        pages.append(page if not pages else page.split("\r\n", 1)[1])   # the header row only once
        offset += 200
    return "".join(pages) or "No rows."


@server.tool()
def add_note(text: str, author: str = "family") -> str:
    """Save a free-text household fact, such as a change of electricity provider."""
    with connect() as conn:
        cur = conn.execute("INSERT INTO notes (written_at, author, text) VALUES (?, ?, ?)", (now(), author, text))
        log(conn, author, "add_note", text[:80])
        return f"Saved note {cur.lastrowid}."


if __name__ == "__main__":
    connect().close()   # creates home.db and its 5 tables, if they don't exist yet
    server.run()
