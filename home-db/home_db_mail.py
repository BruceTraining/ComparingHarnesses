#!/usr/bin/env python3
"""home_db_mail: the mail reader's MCP server. It records bills and receipts, and it can't read anything back."""
from mcp.server.mcpserver import MCPServer

from home_db import add_source, connect, log, now

server = MCPServer("home_db_mail")


@server.tool()
def record_bill(vendor: str, category: str, amount: float, period_start: str = "", period_end: str = "",
                currency: str = "USD", usage_qty: float = 0.0, usage_unit: str = "", due_date: str = "",
                source_sender: str = "", source_subject: str = "", source_excerpt: str = "") -> str:
    """Record one bill. category is electric, gas, water, internet, or similar. Dates are YYYY-MM-DD."""
    with connect() as conn:
        sid = add_source(conn, source_sender, source_subject, source_excerpt)
        cur = conn.execute(
            "INSERT INTO bills (recorded_at, vendor, category, period_start, period_end, amount, currency, "
            "usage_qty, usage_unit, due_date, source_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now(), vendor, category.lower(), period_start, period_end, amount, currency,
             usage_qty, usage_unit, due_date, sid))
        log(conn, "mail_reader", "record_bill", f"{vendor} {category} {amount} {currency}")
        return f"Recorded bill {cur.lastrowid}: {vendor}, {category}, {amount} {currency}."


@server.tool()
def record_purchase(store: str, purchased_on: str, item_raw: str, item: str, line_total: float,
                    quantity: float = 1.0, unit: str = "each", unit_price: float = 0.0, category: str = "",
                    source_sender: str = "", source_subject: str = "") -> str:
    """Record one line item from a receipt. item is the normalized name, such as milk. Date is YYYY-MM-DD."""
    with connect() as conn:
        sid = add_source(conn, source_sender, source_subject, item_raw)
        cur = conn.execute(
            "INSERT INTO purchases (recorded_at, store, purchased_on, item_raw, item, quantity, unit, "
            "unit_price, line_total, category, source_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now(), store, purchased_on, item_raw, item.lower().strip(), quantity, unit, unit_price,
             line_total, category, sid))
        log(conn, "mail_reader", "record_purchase", f"{store} {item} {line_total}")
        return f"Recorded purchase {cur.lastrowid}: {item} at {store}, {line_total}."


if __name__ == "__main__":
    connect().close()   # creates home.db and its 5 tables, if they don't exist yet
    server.run()
