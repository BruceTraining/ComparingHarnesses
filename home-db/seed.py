#!/usr/bin/env python3
"""Seed the Home Database with 24 months of Dallas household data.

Everything is written THROUGH the servers' own tool functions (record_bill and record_purchase from
home_db_mail.py, add_note from home_db_chat.py), so every bill and every line item gets its sources row and its activity row, exactly as the mail reader
would have produced them. Afterward the recorded_at, received_at, and activity timestamps are
backdated to the day each bill or receipt would really have arrived, so the 12-month windows in
bill_trend and spend_on behave the way they do in a home that has been running for two years.

Usage (from the folder that holds seed.py, home_db.py, the 3 server files, and pyproject.toml):

    HOME_DB_PATH=./home.db uv run seed.py --end 2027-01-05 --seed 42

Outputs, next to the database:
    home.sql                the text dump for the restore drill (Part 14 of the guides)
    answer_key.md           the 12 demo questions plus 3 spares, with the true numbers as of --end
    staged_bill_txu.txt     the "just received" electric bill for the live ingestion demo (DEMO 2)
    staged_bill_txu.eml     the same bill as an email you can forward to the home
    staged_bill_dwu.txt     the "just received" water bill with a leak in it, for DEMO 6 (Part 4, on Pi)
    staged_bill_dwu.eml     the same bill as an email you can forward to the home

The generator is deterministic for a given --seed and --end, so the answer key always matches
the database it was written with. Re-run both on the morning of the course with --end set to
that day, so that "this month" and "last Saturday" land where the audience expects.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import os
import random
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DB_PATH = os.environ.get("HOME_DB_PATH", os.path.join(HERE, "home.db"))
os.environ["HOME_DB_PATH"] = DB_PATH

import home_db  # noqa: E402  (the schema and the connection)
from home_db_chat import add_note  # noqa: E402  (seed.py calls the tool functions directly, without a server)
from home_db_mail import record_bill, record_purchase  # noqa: E402

# ----------------------------------------------------------------------------------------------
# The household
# ----------------------------------------------------------------------------------------------

FAMILY_EMAIL = "you@example.com"          # the address that forwards everything to the home

# Grocery stores, with the share of receipts each one gets. The national brands carry the majority.
STORES = [
    ("Walmart", 0.30),
    ("Kroger", 0.30),
    ("Costco", 0.15),
    ("Target", 0.10),
    ("H-E-B", 0.10),
    ("Tom Thumb", 0.05),
]
STORE_BRAND = {          # store-brand prefix that appears on the raw receipt line
    "Walmart": "GV", "Kroger": "KRO", "Costco": "KS", "Target": "GG", "H-E-B": "HEB", "Tom Thumb": "SIG SEL",
}
STORE_SENDER = {
    "Walmart": "receipts@walmart.com", "Kroger": "receipts@kroger.com", "Costco": "receipts@costco.com",
    "Target": "orders@target.com", "H-E-B": "receipts@heb.com", "Tom Thumb": "receipts@tomthumb.com",
}
STORE_MULT = {           # price and pack-size multipliers (Costco sells bulk)
    "Walmart": (0.95, 1.0), "Kroger": (1.00, 1.0), "Costco": (2.10, 2.5), "Target": (1.05, 1.0),
    "H-E-B": (0.97, 1.0), "Tom Thumb": (1.12, 1.0),
}

# Item catalog: normalized name, category, base price (2025 dollars), unit, raw receipt text,
# probability that a given trip includes it, and whether a store brand prefix is used.
ITEMS = [
    ("milk", "dairy", 3.68, "gal", "2% MILK 1 GAL", 0.80, True),
    ("milk", "dairy", 4.49, "gal", "ORGANIC WHOLE MILK HALF GAL", 0.08, False),
    ("eggs", "dairy", 3.29, "dozen", "LARGE EGGS 12 CT", 0.65, True),
    ("bread", "bakery", 2.98, "loaf", "WHITE BREAD 20 OZ", 0.60, True),
    ("bananas", "produce", 1.42, "lb", "BANANAS", 0.70, False),
    ("apples", "produce", 4.20, "bag", "GALA APPLES 3 LB", 0.40, False),
    ("strawberries", "produce", 3.98, "each", "STRAWBERRIES 1 LB", 0.30, False),
    ("avocados", "produce", 1.18, "each", "HASS AVOCADO", 0.35, False),
    ("tomatoes", "produce", 2.49, "lb", "ROMA TOMATOES", 0.35, False),
    ("onions", "produce", 1.98, "bag", "YELLOW ONIONS 3 LB", 0.30, False),
    ("lettuce", "produce", 2.78, "each", "ROMAINE HEARTS 3 CT", 0.35, False),
    ("potatoes", "produce", 4.47, "bag", "RUSSET POTATOES 5 LB", 0.25, False),
    ("chicken breast", "meat", 9.86, "pack", "BNLS SKNLS CHKN BREAST", 0.50, False),
    ("ground beef", "meat", 7.48, "pack", "GROUND BEEF 80/20 1 LB", 0.45, False),
    ("bacon", "meat", 6.48, "pack", "HICKORY BACON 16 OZ", 0.25, True),
    ("salmon", "meat", 11.98, "pack", "ATLANTIC SALMON FILLET", 0.15, False),
    ("tortillas", "bakery", 3.12, "pack", "FLOUR TORTILLAS 20 CT", 0.40, True),
    ("cheese", "dairy", 4.28, "pack", "SHREDDED CHEDDAR 8 OZ", 0.45, True),
    ("yogurt", "dairy", 4.98, "pack", "GREEK YOGURT 4 PK", 0.40, True),
    ("butter", "dairy", 4.78, "pack", "SALTED BUTTER 1 LB", 0.25, True),
    ("orange juice", "beverages", 4.68, "each", "ORANGE JUICE 52 OZ", 0.35, True),
    ("coffee", "beverages", 9.98, "bag", "MEDIUM ROAST COFFEE 12 OZ", 0.25, True),
    ("sparkling water", "beverages", 5.48, "case", "SPARKLING WATER 12 PK", 0.30, True),
    ("cereal", "pantry", 4.12, "box", "HONEY OAT CEREAL 18 OZ", 0.40, True),
    ("rice", "pantry", 3.56, "bag", "LONG GRAIN RICE 5 LB", 0.15, True),
    ("pasta", "pantry", 1.48, "box", "SPAGHETTI 16 OZ", 0.30, True),
    ("pasta sauce", "pantry", 2.68, "jar", "MARINARA SAUCE 24 OZ", 0.25, True),
    ("peanut butter", "pantry", 3.84, "jar", "CREAMY PEANUT BUTTER 16 OZ", 0.20, True),
    ("olive oil", "pantry", 8.97, "bottle", "EXTRA VIRGIN OLIVE OIL 25 OZ", 0.10, True),
    ("black beans", "pantry", 1.18, "can", "BLACK BEANS 15 OZ", 0.25, True),
    ("chips", "snacks", 4.29, "bag", "TORTILLA CHIPS 13 OZ", 0.35, False),
    ("granola bars", "snacks", 5.98, "box", "GRANOLA BARS 12 CT", 0.30, True),
    ("ice cream", "frozen", 4.98, "each", "VANILLA ICE CREAM 48 OZ", 0.25, True),
    ("frozen pizza", "frozen", 6.47, "each", "PEPPERONI PIZZA 28 OZ", 0.25, False),
    ("paper towels", "household", 12.98, "pack", "PAPER TOWELS 6 ROLLS", 0.15, True),
    ("toilet paper", "household", 13.48, "pack", "BATH TISSUE 12 ROLLS", 0.15, True),
    ("dish soap", "household", 3.47, "bottle", "DISH SOAP 24 OZ", 0.12, False),
    ("laundry detergent", "household", 12.97, "bottle", "LAUNDRY DETERGENT 92 OZ", 0.10, False),
    ("trash bags", "household", 9.98, "box", "TALL KITCHEN BAGS 80 CT", 0.08, True),
    ("dog food", "pets", 24.98, "bag", "ADULT DOG FOOD 24 LB", 0.07, False),
    ("shampoo", "personal care", 6.48, "bottle", "SHAMPOO 20 OZ", 0.08, False),
    ("toothpaste", "personal care", 3.98, "each", "TOOTHPASTE 5.4 OZ", 0.08, False),
]

# Fuel. National brands, weekly fill-ups, Dallas prices.
FUEL_BRANDS = [("Shell", 0.26), ("Exxon", 0.20), ("Chevron", 0.16), ("Valero", 0.14), ("Mobil", 0.10),
               ("Texaco", 0.06), ("Costco Gasoline", 0.08)]
FUEL_OFFSET = {"Shell": 0.04, "Exxon": 0.02, "Chevron": 0.09, "Valero": -0.06, "Mobil": 0.00,
               "Texaco": 0.01, "Costco Gasoline": -0.22}
# Dallas regular unleaded, dollars per gallon, by (year, month). Rough, and plenty for a demo.
FUEL_PRICE = {
    (2025, 1): 2.74, (2025, 2): 2.79, (2025, 3): 2.88, (2025, 4): 3.04, (2025, 5): 2.99, (2025, 6): 2.96,
    (2025, 7): 3.02, (2025, 8): 2.97, (2025, 9): 2.86, (2025, 10): 2.80, (2025, 11): 2.73, (2025, 12): 2.69,
    (2026, 1): 2.72, (2026, 2): 2.81, (2026, 3): 2.96, (2026, 4): 3.11, (2026, 5): 3.14, (2026, 6): 3.16,
    (2026, 7): 3.18, (2026, 8): 3.12, (2026, 9): 2.97, (2026, 10): 2.88, (2026, 11): 2.78, (2026, 12): 2.71,
    (2027, 1): 2.74, (2027, 2): 2.80, (2027, 3): 2.92,
}

# Utilities. Monthly usage by calendar month for a 2,400 square foot house in Dallas with gas heat.
ELECTRIC_KWH = {1: 1150, 2: 1000, 3: 850, 4: 800, 5: 1050, 6: 1500, 7: 1900, 8: 2050, 9: 1600, 10: 950, 11: 800, 12: 1050}
GAS_CCF = {1: 75, 2: 62, 3: 40, 4: 22, 5: 14, 6: 10, 7: 8, 8: 8, 9: 9, 10: 16, 11: 38, 12: 65}
WATER_GAL = {1: 4800, 2: 4500, 3: 5200, 4: 6500, 5: 8500, 6: 11000, 7: 14500, 8: 15500, 9: 11000, 10: 7500, 11: 5500, 12: 4900}

NOTES = [
    ("2025-03-02", "We switched our electricity plan to TXU Energy in March 2025 (the Oncor delivery charge is on the same bill)."),
    ("2025-06-14", "Costco membership renewed in June. The Costco receipts are bulk runs, about once every 2 weeks."),
    ("2026-03-15", "TXU plan renewed in March 2026 at a higher rate per kWh. Expect the electric bills to run a little higher this year."),
    ("2026-06-20", "The sprinkler system runs 3 mornings a week from June through September. That is where the summer water goes."),
]


# ----------------------------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------------------------

def inflate(base: float, day: dt.date, start: dt.date, rate: float = 0.03) -> float:
    years = (day - start).days / 365.25
    return base * (1.0 + rate * years)


def weighted(rng: random.Random, pairs):
    names = [p[0] for p in pairs]
    weights = [p[1] for p in pairs]
    return rng.choices(names, weights=weights, k=1)[0]


def last_day(y: int, m: int) -> int:
    return calendar.monthrange(y, m)[1]


class Backdater:
    """Backdates the timestamps of the rows that the tool functions just wrote."""

    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)

    def _max(self, table: str) -> int:
        row = self.conn.execute(f"SELECT COALESCE(MAX(id), 0) FROM {table}").fetchone()
        return int(row[0])

    def snapshot(self):
        return (self._max("bills"), self._max("purchases"), self._max("sources"), self._max("activity"), self._max("notes"))

    def apply(self, snap, when: dt.datetime):
        ts = when.replace(microsecond=0).isoformat() + "+00:00"
        b, p, s, a, n = snap
        self.conn.execute("UPDATE bills SET recorded_at=? WHERE id>?", (ts, b))
        self.conn.execute("UPDATE purchases SET recorded_at=? WHERE id>?", (ts, p))
        self.conn.execute("UPDATE sources SET received_at=? WHERE id>?", (ts, s))
        self.conn.execute("UPDATE activity SET at=? WHERE id>?", (ts, a))
        self.conn.execute("UPDATE notes SET written_at=? WHERE id>?", (ts, n))
        self.conn.commit()


# ----------------------------------------------------------------------------------------------
# Generators
# ----------------------------------------------------------------------------------------------

def gen_bills(rng: random.Random, start: dt.date, end: dt.date, bd: Backdater, hold_latest_electric: bool,
              hold_latest_water: bool = True):
    """Monthly bills for 24 months. Returns the held-back electric bill and the held-back water bill (dicts or None)."""
    held = None
    held_water = None
    first_y, first_m = start.year, start.month
    months = []
    y, m = first_y, first_m
    while (y, m) <= (end.year, end.month):
        months.append((y, m))
        m += 1
        if m == 13:
            m, y = 1, y + 1
    electric_bills = []
    # The latest water bill that the data reaches, which becomes the staged water bill when it is held back.
    # The loop below skips a whole month until its electric period ends on the 13th, so the water bill of
    # that month is written only from the 13th on, and the held-back bill has to follow the same rule.
    last_water = max(((yy, mm) for (yy, mm) in months if dt.date(yy, mm, 13) <= end), default=None)
    for (y, m) in months:
        # --- electric: TXU Energy, period 14th to 13th, bill arrives 2 days after period end
        period_end = dt.date(y, m, 13)
        if period_end > end:
            continue
        prev_y, prev_m = (y, m - 1) if m > 1 else (y - 1, 12)
        period_start = dt.date(prev_y, prev_m, 14)
        kwh = round(ELECTRIC_KWH[m] * rng.uniform(0.92, 1.08))
        rate = 0.148 if period_end < dt.date(2026, 3, 14) else 0.158
        amount = round(9.95 + kwh * rate, 2)
        electric_bills.append(dict(vendor="TXU Energy", category="electric", amount=amount,
                                   period_start=period_start.isoformat(), period_end=period_end.isoformat(),
                                   usage_qty=float(kwh), usage_unit="kWh",
                                   due_date=(period_end + dt.timedelta(days=21)).isoformat(),
                                   arrives=period_end + dt.timedelta(days=2)))
        # --- gas: Atmos Energy, period 21st to 20th
        period_end = dt.date(y, m, 20)
        if period_end <= end:
            period_start = dt.date(prev_y, prev_m, 21)
            ccf = round(GAS_CCF[m] * rng.uniform(0.85, 1.15))
            per_ccf = 1.35 if period_end < dt.date(2026, 1, 1) else 1.42
            amount = round((22.50 + ccf * per_ccf) * 1.08, 2)
            write_bill(bd, dict(vendor="Atmos Energy", category="gas", amount=amount,
                                period_start=period_start.isoformat(), period_end=period_end.isoformat(),
                                usage_qty=float(ccf), usage_unit="CCF",
                                due_date=(period_end + dt.timedelta(days=20)).isoformat(),
                                arrives=period_end + dt.timedelta(days=3)),
                       sender="customerservice@atmosenergy.com",
                       subject=f"Your Atmos Energy statement for {calendar.month_name[m]} {y}",
                       excerpt=f"Total amount due ${amount:.2f}. Usage {ccf} CCF for the billing period "
                               f"{period_start.isoformat()} to {period_end.isoformat()}. Payment due "
                               f"{(period_end + dt.timedelta(days=20)).isoformat()}.")
        # --- water: Dallas Water Utilities, period 9th to 8th, gallons
        period_end = dt.date(y, m, 8)
        if period_end <= end:
            period_start = dt.date(prev_y, prev_m, 9)
            gal = round(WATER_GAL[m] * rng.uniform(0.88, 1.12), -2)
            thousands = gal / 1000.0
            water = 2.44 * min(thousands, 4) + 5.92 * max(0.0, min(thousands, 10) - 4) + 8.12 * max(0.0, thousands - 10)
            sewer = 5.35 * min(thousands, 9)
            amount = round(water + sewer + 35.26 + 8.18, 2)   # sanitation and stormwater are flat
            if hold_latest_water and (y, m) == last_water:
                held_water = dict(vendor="Dallas Water Utilities", category="water", period_start=period_start.isoformat(),
                                  period_end=period_end.isoformat(), usage_unit="gal",
                                  due_date=(period_end + dt.timedelta(days=22)).isoformat(), normal_gal=gal, normal_amount=amount)
            else:
                write_bill(bd, dict(vendor="Dallas Water Utilities", category="water", amount=amount,
                                    period_start=period_start.isoformat(), period_end=period_end.isoformat(),
                                    usage_qty=float(gal), usage_unit="gal",
                                    due_date=(period_end + dt.timedelta(days=22)).isoformat(),
                                    arrives=period_end + dt.timedelta(days=3)),
                           sender="dwu.billing@dallas.gov",
                           subject=f"City of Dallas water bill, service through {period_end.isoformat()}",
                           excerpt=f"Current charges ${amount:.2f}. Water consumption {int(gal):,} gallons. "
                                   f"Includes sewer, sanitation, and stormwater. Due {(period_end + dt.timedelta(days=22)).isoformat()}.")
        # --- internet: AT&T Fiber, flat, period 1st to end of month
        period_end = dt.date(y, m, last_day(y, m))
        if period_end <= end:
            amount = 80.00 if period_end < dt.date(2026, 7, 1) else 85.00
            write_bill(bd, dict(vendor="AT&T Fiber", category="internet", amount=amount,
                                period_start=dt.date(y, m, 1).isoformat(), period_end=period_end.isoformat(),
                                usage_qty=0.0, usage_unit="",
                                due_date=(period_end + dt.timedelta(days=18)).isoformat(),
                                arrives=period_end + dt.timedelta(days=1)),
                       sender="att-bill@att.com",
                       subject=f"Your AT&T bill for {calendar.month_name[m]} {y}",
                       excerpt=f"Amount due ${amount:.2f}. AT&T Fiber 1000. AutoPay scheduled for "
                               f"{(period_end + dt.timedelta(days=18)).isoformat()}.")
    # Electric bills: write all but (optionally) the latest, which becomes the staged bill.
    if hold_latest_electric and electric_bills:
        held = electric_bills.pop()
    for b in electric_bills:
        write_bill(bd, b, sender="no-reply@txu.com",
                   subject=f"Your TXU Energy bill for {calendar.month_name[dt.date.fromisoformat(b['period_end']).month]} "
                           f"{dt.date.fromisoformat(b['period_end']).year} is ready",
                   excerpt=f"Amount due ${b['amount']:.2f}. Usage {int(b['usage_qty'])} kWh. Service period "
                           f"{b['period_start']} to {b['period_end']}. Oncor delivery charges included. "
                           f"Due {b['due_date']}.")
    return held, held_water


def write_bill(bd: Backdater, b: dict, sender: str, subject: str, excerpt: str):
    snap = bd.snapshot()
    record_bill(b["vendor"], b["category"], b["amount"], b["period_start"], b["period_end"], "USD",
                       b["usage_qty"], b["usage_unit"], b["due_date"], sender, subject, excerpt)
    bd.apply(snap, dt.datetime.combine(b["arrives"], dt.time(8, 30)))


def gen_groceries(rng: random.Random, start: dt.date, end: dt.date, bd: Backdater):
    """About 2 grocery trips a week, split across the 6 stores by receipt share."""
    day = start
    receipts = 0
    while day <= end:
        # Trips land mostly on Saturdays and one weekday.
        trips_this_week = []
        sat = day + dt.timedelta(days=(5 - day.weekday()) % 7)
        if sat <= end:
            trips_this_week.append(sat)
        if rng.random() < 0.92:
            wd = day + dt.timedelta(days=rng.choice([1, 2, 3]))
            if wd <= end and wd != sat:
                trips_this_week.append(wd)
        if rng.random() < 0.25:
            wd2 = day + dt.timedelta(days=4)
            if wd2 <= end and wd2 not in trips_this_week:
                trips_this_week.append(wd2)
        for trip_day in sorted(trips_this_week):
            store = weighted(rng, STORES)
            write_receipt(rng, store, trip_day, start, bd)
            receipts += 1
        day += dt.timedelta(days=7)
    return receipts


def write_receipt(rng: random.Random, store: str, day: dt.date, start: dt.date, bd: Backdater):
    price_mult, _size_mult = STORE_MULT[store]
    brand = STORE_BRAND[store]
    n_target = rng.randint(14, 22) if store == "Costco" else rng.randint(14, 26)
    lines = []
    for (item, cat, base, unit, raw, prob, branded) in ITEMS:
        if rng.random() < min(0.95, prob * 1.5) and len(lines) < n_target:
            qty = 1.0
            if item in ("eggs", "bananas", "avocados", "tomatoes", "chicken breast", "ground beef", "yogurt") and rng.random() < 0.45:
                qty = 2.0
            if store == "Costco" and item in ("chicken breast", "ground beef", "paper towels", "toilet paper"):
                qty = 1.0
            if item in ("bananas", "tomatoes"):
                qty = round(rng.uniform(1.6, 3.4), 2)
            unit_price = round(inflate(base, day, start) * price_mult * rng.uniform(0.96, 1.04), 2)
            if store == "Costco":
                qty = round(qty * (1.0 if unit in ("lb",) else 1.0), 2)
            raw_text = f"{brand} {raw}" if branded else raw
            if store == "Costco" and branded:
                raw_text = f"KS {raw}"
            if store == "Costco":
                raw_text = raw_text.replace("1 GAL", "2/64OZ").replace("12 CT", "24 CT").replace("1 LB", "3 LB")
            line_total = round(unit_price * qty, 2)
            lines.append((raw_text, item, line_total, qty, unit, unit_price, cat))
    if not lines:
        return
    subject = f"Your {store} receipt from {day.isoformat()}"
    snap = bd.snapshot()
    for (raw_text, item, line_total, qty, unit, unit_price, cat) in lines:
        record_purchase(store, day.isoformat(), raw_text, item, line_total, qty, unit, unit_price, cat,
                               STORE_SENDER[store], subject)
    bd.apply(snap, dt.datetime.combine(day, dt.time(rng.randint(9, 19), rng.randint(0, 59))))


def gen_fuel(rng: random.Random, start: dt.date, end: dt.date, bd: Backdater):
    """One fill-up a week for the main car, and one every other week for the second car."""
    day = start + dt.timedelta(days=3)
    fills = 0
    week = 0
    while day <= end:
        n = 1 if week % 2 else 2
        for i in range(n):
            fill_day = day + dt.timedelta(days=i * 3)
            if fill_day > end:
                continue
            brand = weighted(rng, FUEL_BRANDS)
            base = FUEL_PRICE.get((fill_day.year, fill_day.month), 2.90)
            ppg = round(base + FUEL_OFFSET[brand] + rng.uniform(-0.06, 0.06), 3)
            summer = fill_day.month in (6, 7, 8)
            gallons = round(rng.uniform(10.5 if summer else 9.0, 14.8 if summer else 13.2), 2)
            total = round(gallons * ppg, 2)
            raw = f"REGULAR UNLEADED {gallons:.2f} GAL @ {ppg:.3f}"
            snap = bd.snapshot()
            record_purchase(brand, fill_day.isoformat(), raw, "gasoline", total, gallons, "gal", ppg, "fuel",
                                   FAMILY_EMAIL, f"Fuel receipt {brand} {fill_day.isoformat()}")
            bd.apply(snap, dt.datetime.combine(fill_day, dt.time(rng.randint(7, 20), rng.randint(0, 59))))
            fills += 1
        day += dt.timedelta(days=7)
        week += 1
    return fills


def gen_notes(bd: Backdater, end: dt.date):
    for (when, text) in NOTES:
        d = dt.date.fromisoformat(when)
        if d <= end:
            snap = bd.snapshot()
            add_note(text, "family")
            bd.apply(snap, dt.datetime.combine(d, dt.time(20, 0)))


# ----------------------------------------------------------------------------------------------
# The staged bill (for the live ingestion demo)
# ----------------------------------------------------------------------------------------------

def write_staged_bill(held: dict, conn: sqlite3.Connection, out_dir: str, end: dt.date):
    """Turn the held-back electric bill into a spike that clears the 20 percent alert line."""
    row = conn.execute("SELECT AVG(amount) FROM bills WHERE category='electric'").fetchone()
    avg = float(row[0] or 0.0)
    # A 9-day freeze with the heat pump's auxiliary strips running: 1,650 kWh instead of about 1,050.
    kwh = 1650
    rate = 0.158
    amount = round(9.95 + kwh * rate, 2)
    if avg and amount < avg * 1.30:          # make sure the demo trips the alarm with room to spare
        amount = round(avg * 1.35, 2)
    pe = dt.date.fromisoformat(held["period_end"])
    ly = pe.replace(year=pe.year - 1)
    prev = conn.execute("SELECT usage_qty FROM bills WHERE category='electric' AND period_end BETWEEN ? AND ? ORDER BY period_end DESC LIMIT 1",
                        ((ly - dt.timedelta(days=15)).isoformat(), (ly + dt.timedelta(days=15)).isoformat())).fetchone()
    last_year_kwh = int(prev[0]) if prev else int(ELECTRIC_KWH[pe.month])
    body = (
        f"TXU Energy\n"
        f"Your bill for {calendar.month_name[pe.month]} {pe.year} is ready\n\n"
        f"Account: 9000-1234-5678\n"
        f"Service address: 1234 Example Lane, Dallas, TX 75214\n"
        f"Service period: {held['period_start']} to {held['period_end']}\n"
        f"Electricity used: {kwh:,} kWh\n"
        f"Energy charges: ${amount - 9.95:.2f}\n"
        f"Base charge: $9.95\n"
        f"Oncor delivery charges are included in the energy charges above.\n"
        f"Total amount due: ${amount:.2f}\n"
        f"Payment due date: {held['due_date']}\n\n"
        f"Why is this bill higher? Your home used {kwh:,} kWh this period, compared with "
        f"{last_year_kwh:,} kWh in the same period last year. Nine days of freezing weather in "
        f"this period are the most likely cause.\n"
    )
    with open(os.path.join(out_dir, "staged_bill_txu.txt"), "w") as f:
        f.write(body)
    eml = (
        f"From: TXU Energy <no-reply@txu.com>\n"
        f"To: {FAMILY_EMAIL}\n"
        f"Subject: Your TXU Energy bill for {calendar.month_name[pe.month]} {pe.year} is ready\n"
        f"Date: {(pe + dt.timedelta(days=2)).strftime('%a, %d %b %Y')} 08:30:00 -0600\n"
        f"Content-Type: text/plain; charset=utf-8\n\n" + body
    )
    with open(os.path.join(out_dir, "staged_bill_txu.eml"), "w") as f:
        f.write(eml)
    return dict(amount=amount, kwh=kwh, average=avg, period_end=held["period_end"], due=held["due_date"],
                pct=(100.0 * (amount - avg) / avg) if avg else 0.0)


def water_amount(gal: float) -> float:
    """The same tiers as gen_bills: water, sewer (capped at 9,000 gallons), and the flat sanitation and stormwater fees."""
    t = gal / 1000.0
    water = 2.44 * min(t, 4) + 5.92 * max(0.0, min(t, 10) - 4) + 8.12 * max(0.0, t - 10)
    return round(water + 5.35 * min(t, 9) + 35.26 + 8.18, 2)


def write_staged_water_bill(held: dict, conn: sqlite3.Connection, out_dir: str, end: dt.date):
    """Turn the held-back water bill into a leak: a cracked irrigation line that runs for weeks, in a month with no sprinklers."""
    rows = conn.execute("SELECT amount, usage_qty FROM bills WHERE category='water' AND recorded_at>=datetime(?, '-12 months')",
                        (end.isoformat() + "T23:59:59",)).fetchall()   # the same 12-month window that bill_trend uses
    avg = sum(r[0] for r in rows) / len(rows) if rows else 0.0
    pe = dt.date.fromisoformat(held["period_end"]); ly = pe.replace(year=pe.year - 1)
    prev = conn.execute("SELECT amount, usage_qty FROM bills WHERE category='water' AND period_end BETWEEN ? AND ? ORDER BY period_end DESC LIMIT 1",
                        ((ly - dt.timedelta(days=15)).isoformat(), (ly + dt.timedelta(days=15)).isoformat())).fetchone()
    last_year_gal = int(prev[1]) if prev else int(WATER_GAL[pe.month])
    # The month's normal use plus a leak of about 9,000 gallons, and never less than 2.5 times the same period last year.
    gal = int(max(round(held["normal_gal"] + 9000, -2), round(2.5 * last_year_gal, -2)))
    amount = water_amount(gal)
    while avg and amount < avg * 1.35:        # make sure the bill clears the average with room to spare, whatever the season
        gal += 500
        amount = water_amount(gal)
    t = gal / 1000.0
    water = round(2.44 * min(t, 4) + 5.92 * max(0.0, min(t, 10) - 4) + 8.12 * max(0.0, t - 10), 2)
    sewer = round(amount - water - 43.44, 2)
    body = (
        f"City of Dallas, Dallas Water Utilities\n"
        f"Your water bill, service through {held['period_end']}\n\n"
        f"Account: 000-1234-5678\n"
        f"Service address: 1234 Example Lane, Dallas, TX 75214\n"
        f"Service period: {held['period_start']} to {held['period_end']}\n"
        f"Water consumption: {gal:,} gallons\n"
        f"Water charges: ${water:.2f}\n"
        f"Sewer charges: ${sewer:.2f}\n"
        f"Sanitation and stormwater: $43.44\n"
        f"Total amount due: ${amount:.2f}\n"
        f"Payment due date: {held['due_date']}\n\n"
        f"High usage notice: your home used {gal:,} gallons this period, compared with "
        f"{last_year_gal:,} gallons in the same period last year. A leak is the most likely cause, "
        f"so please check your toilets, your faucets, and your irrigation system.\n"
    )
    with open(os.path.join(out_dir, "staged_bill_dwu.txt"), "w") as f:
        f.write(body)
    eml = (
        f"From: Dallas Water Utilities <dwu.billing@dallas.gov>\n"
        f"To: {FAMILY_EMAIL}\n"
        f"Subject: City of Dallas water bill, service through {held['period_end']}\n"
        f"Date: {(pe + dt.timedelta(days=3)).strftime('%a, %d %b %Y')} 08:30:00 -0600\n"
        f"Content-Type: text/plain; charset=utf-8\n\n" + body
    )
    with open(os.path.join(out_dir, "staged_bill_dwu.eml"), "w") as f:
        f.write(eml)
    return dict(amount=amount, gal=gal, average=avg, last_year_gal=last_year_gal, last_year_amount=(prev[0] if prev else None),
                period_end=held["period_end"], due=held["due_date"], pct=(100.0 * (amount - avg) / avg) if avg else 0.0)


# ----------------------------------------------------------------------------------------------
# The answer key
# ----------------------------------------------------------------------------------------------

def q(conn, sql, *args):
    return conn.execute(sql, args).fetchall()


def money(x) -> str:
    return f"${x:,.2f}"


def write_answer_key(conn: sqlite3.Connection, out_dir: str, end: dt.date, staged: dict | None, seed: int,
                     staged_water: dict | None = None):
    asof = end.isoformat()
    month_start = end.replace(day=1).isoformat()
    year_start = end.replace(month=1, day=1).isoformat()
    twelve = (end - dt.timedelta(days=365)).isoformat()
    last_sat = end - dt.timedelta(days=(end.weekday() - 5) % 7 or 7)
    L = []
    L.append(f"# Answer Key for the Intelligent Home Demo\n")
    L.append(f"Generated by `seed.py` with `--end {asof}` and `--seed {seed}`. Every number below was computed "
             f"from the database as it stands on {asof}; if you re-run the seed with a different end date, "
             f"re-generate this file too.\n")
    L.append("The tool column says which Home Database tool a good answer comes from. `spend_on` and `bill_trend` "
             "measure their windows from the day of the question, so a question asked a week later moves a little.\n")

    # 1. milk this month
    r = q(conn, "SELECT COUNT(*), COALESCE(SUM(line_total),0) FROM purchases WHERE item='milk' AND purchased_on>=? AND purchased_on<=?", month_start, asof)
    lm_end = end.replace(day=1) - dt.timedelta(days=1)
    lm_start = lm_end.replace(day=1)
    r2 = q(conn, "SELECT COUNT(*), COALESCE(SUM(line_total),0) FROM purchases WHERE item='milk' AND purchased_on>=? AND purchased_on<=?", lm_start.isoformat(), lm_end.isoformat())
    r3 = q(conn, "SELECT COUNT(*), COALESCE(SUM(line_total),0) FROM purchases WHERE item='milk' AND purchased_on>=date(?, '-1 month') AND purchased_on<=?", asof, asof)
    L.append(f"## 1. How much did we spend on milk this month?\n\nTool: `spend_on(\"milk\", months=1)`, which measures the last 30 days, not the calendar month.\n\n"
             f"Answer: `spend_on` says {r3[0][0]} purchases and {money(r3[0][1])} in the last month (the 30 days ending {asof}). "
             f"The calendar month so far (from {month_start}) holds {r[0][0]} purchases for {money(r[0][1])}, and last month ({lm_start.isoformat()} to {lm_end.isoformat()}) "
             f"held {r2[0][0]} purchases for {money(r2[0][1])}. Early in a month, ask about last month, or let the home explain the window it used.\n")
    # 2. milk 12 months
    r = q(conn, "SELECT COUNT(*), COALESCE(SUM(line_total),0), MIN(purchased_on), MAX(purchased_on) FROM purchases WHERE item='milk' AND purchased_on>=?", twelve)
    L.append(f"## 2. How much do we spend on milk in a year, and how often do we buy it?\n\nTool: `spend_on(\"milk\")`.\n\n"
             f"Answer: {r[0][0]} purchases totaling {money(r[0][1])} in the last 12 months, about {money(r[0][1]/12)} a month, "
             f"roughly {r[0][0]/52:.1f} purchases a week. First {r[0][2]}, last {r[0][3]}.\n")
    # 3. store share
    r = q(conn, "SELECT store, ROUND(SUM(line_total),2) AS total, COUNT(DISTINCT purchased_on) AS trips FROM purchases "
                "WHERE category<>'fuel' AND purchased_on>=? GROUP BY store ORDER BY total DESC", twelve)
    L.append("## 3. Which store gets the most of our grocery money?\n\nTool: `query_sql` (sum of `line_total` by store over 12 months, fuel excluded).\n\n"
             "| Store | 12-month total | Per month | Trips |\n|---|---|---|---|")
    for s, t, n in r:
        L.append(f"| {s} | {money(t)} | {money(t/12)} | {n} |")
    L.append("")
    # 4. last Saturday
    r = q(conn, "SELECT store, item_raw, line_total FROM purchases WHERE purchased_on=? AND category<>'fuel' ORDER BY store, id", last_sat.isoformat())
    stores = sorted(set(x[0] for x in r))
    L.append(f"## 4. What did we buy last Saturday?\n\nTool: `query_sql` on `purchases` for `purchased_on = '{last_sat.isoformat()}'`.\n")
    if r:
        L.append(f"Answer: {len(r)} line items at {', '.join(stores)} for {money(sum(x[2] for x in r))} in total.\n\n| Store | Receipt line | Total |\n|---|---|---|")
        for s, raw, t in r:
            L.append(f"| {s} | {raw} | {money(t)} |")
        L.append("")
    else:
        L.append("Answer: no grocery receipt that day. Ask about the Saturday before, or re-run the seed.\n")
    # 5. grocery months
    r = q(conn, "SELECT substr(purchased_on,1,7) AS ym, ROUND(SUM(line_total),2) FROM purchases WHERE category<>'fuel' AND purchased_on>=? AND purchased_on<? GROUP BY ym ORDER BY ym", twelve, month_start)
    if r:
        avg = sum(x[1] for x in r) / len(r)
        hi = max(r, key=lambda x: x[1]); lo = min(r, key=lambda x: x[1])
        L.append(f"## 5. What is our average grocery month, and which month was the highest?\n\nTool: `query_sql` grouped by month (the last 12 full months, fuel excluded).\n\n"
                 f"Answer: average {money(avg)} a month; highest {hi[0]} at {money(hi[1])}; lowest {lo[0]} at {money(lo[1])}.\n")
    # 6. gasoline year to date
    r = q(conn, "SELECT COUNT(*), COALESCE(SUM(line_total),0), COALESCE(SUM(quantity),0) FROM purchases WHERE category='fuel' AND purchased_on>=? AND purchased_on<=?", year_start, asof)
    n, tot, gal = r[0]
    prev = q(conn, "SELECT COUNT(*), COALESCE(SUM(line_total),0), COALESCE(SUM(quantity),0) FROM purchases WHERE category='fuel' AND purchased_on>=? AND purchased_on<?",
             (end.replace(month=1, day=1) - dt.timedelta(days=365)).isoformat(), year_start)
    pn, ptot, pgal = prev[0]
    L.append(f"## 6. How much did we spend on gasoline last year, and what did we pay per gallon?\n\nTool: `query_sql` on `purchases` where `category = 'fuel'`, grouped by year.\n\n"
             f"Answer, last calendar year: {pn} fill-ups, {money(ptot)}, {pgal:,.1f} gallons, average {money(ptot/pgal) if pgal else '$0.00'} per gallon.\n\n"
             f"This calendar year so far ({year_start} to {asof}): {n} fill-ups, {money(tot)}, {gal:,.1f} gallons, average {money(tot/gal) if gal else '$0.00'} per gallon.\n")
    # 7. gallons July vs January (most recent of each)
    def gallons_in(ym):
        rr = q(conn, "SELECT COALESCE(SUM(quantity),0), COUNT(*) FROM purchases WHERE category='fuel' AND substr(purchased_on,1,7)=?", ym)
        return rr[0]
    months_present = [x[0] for x in q(conn, "SELECT DISTINCT substr(purchased_on,1,7) FROM purchases WHERE category='fuel' ORDER BY 1")]
    jul = [m for m in months_present if m.endswith("-07")]
    jan = [m for m in months_present if m.endswith("-01")]
    L.append("## 7. How many gallons did we buy in July versus January?\n\nTool: `query_sql`, sum of `quantity` by month for fuel.\n")
    for m in jul[-1:] + jan[-2:]:
        g, c = gallons_in(m)
        L.append(f"- {m}: {g:,.1f} gallons in {c} fill-ups")
    L.append("")
    # 8. August electric bill (most recent August)
    r = q(conn, "SELECT period_end, amount, usage_qty, due_date FROM bills WHERE category='electric' AND substr(period_end,6,2)='08' ORDER BY period_end DESC LIMIT 2")
    L.append("## 8. What was the August electric bill, and how many kilowatt-hours?\n\nTool: `query_sql` on `bills` (or `bill_trend(\"electric\")` and read the row).\n")
    for pe, amt, kwh, due in r:
        L.append(f"- Period ending {pe}: {money(amt)}, {int(kwh):,} kWh, due {due}")
    L.append("")
    # 9. is my power bill going up (bill_trend semantics: last 12 months by recorded_at)
    r = q(conn, "SELECT period_end, amount, usage_qty FROM bills WHERE category='electric' AND recorded_at>=datetime(?, '-12 months') ORDER BY period_end DESC", asof + "T23:59:59")
    if r:
        amounts = [x[1] for x in r]; avg = sum(amounts) / len(amounts); change = 100.0 * (amounts[0] - avg) / avg
        older = q(conn, "SELECT AVG(amount) FROM bills WHERE category='electric' AND period_end<?", twelve)[0][0] or 0
        L.append(f"## 9. Is my power bill going up?\n\nTool: `bill_trend(\"electric\")`.\n\n"
                 f"Answer: {len(r)} electric bills in the last 12 months, average {money(avg)}; the latest (period ending {r[0][0]}) is {money(amounts[0])}, "
                 f"{change:+.1f} percent versus that average. The 12 months before that averaged {money(older)}, so the yearly average is up about "
                 f"{100.0*(avg-older)/older if older else 0:.1f} percent, which matches the March 2026 rate increase in the notes.\n")
    # 10. this August vs last August
    if len(r) and len(q(conn, "SELECT 1 FROM bills WHERE category='electric' AND substr(period_end,6,2)='08'")) >= 2:
        rr = q(conn, "SELECT period_end, amount, usage_qty FROM bills WHERE category='electric' AND substr(period_end,6,2)='08' ORDER BY period_end DESC LIMIT 2")
        (pe1, a1, k1), (pe0, a0, k0) = rr[0], rr[1]
        L.append(f"## 10. How does this August compare with last August?\n\nTool: `query_sql` on `bills`.\n\n"
                 f"Answer: {pe1[:4]}: {money(a1)} for {int(k1):,} kWh; {pe0[:4]}: {money(a0)} for {int(k0):,} kWh. "
                 f"That is {100.0*(a1-a0)/a0:+.1f} percent in dollars and {100.0*(k1-k0)/k0:+.1f} percent in usage.\n")
    # 11. winter vs summer gas
    rr = q(conn, "SELECT period_end, amount, usage_qty FROM bills WHERE category='gas' ORDER BY amount DESC LIMIT 1")
    r2 = q(conn, "SELECT period_end, amount, usage_qty FROM bills WHERE category='gas' ORDER BY amount ASC LIMIT 1")
    w = q(conn, "SELECT AVG(amount) FROM bills WHERE category='gas' AND substr(period_end,6,2) IN ('12','01','02')")[0][0]
    s = q(conn, "SELECT AVG(amount) FROM bills WHERE category='gas' AND substr(period_end,6,2) IN ('06','07','08')")[0][0]
    L.append(f"## 11. How big is the winter gas bill compared with the summer one?\n\nTool: `bill_trend(\"gas\", months=24)` or `query_sql`.\n\n"
             f"Answer: winter months (Dec to Feb) average {money(w)}, summer months (Jun to Aug) average {money(s)}, about {w/s:.1f} times. "
             f"The highest bill was {money(rr[0][1])} ({int(rr[0][2])} CCF, period ending {rr[0][0]}); the lowest was {money(r2[0][1])} ({int(r2[0][2])} CCF, period ending {r2[0][0]}).\n")
    # 12. August water
    rr = q(conn, "SELECT period_end, amount, usage_qty, due_date FROM bills WHERE category='water' AND substr(period_end,6,2)='08' ORDER BY period_end DESC LIMIT 1")
    nxt = q(conn, "SELECT period_end, amount, due_date FROM bills WHERE category='water' ORDER BY period_end DESC LIMIT 1")
    L.append(f"## 12. How many gallons of water did we use in August, and when is the next water bill due?\n\nTool: `query_sql` on `bills` where `category = 'water'`.\n\n"
             f"Answer: the August bill (period ending {rr[0][0]}) was {money(rr[0][1])} for {int(rr[0][2]):,} gallons. "
             f"The most recent water bill (period ending {nxt[0][0]}) is {money(nxt[0][1])}, due {nxt[0][2]}."
             + (f" (The seed holds back the bill for the period ending {staged_water['period_end']} as the staged water bill for DEMO 6, "
                f"so after DEMO 6 the most recent one is that bill, due {staged_water['due']}.)" if staged_water else "") + "\n")
    # Spare 13
    L.append("## Spare A. Is there anything I should be worried about?\n\nTool: `bill_trend` for each category, with `months=24` so the same period last year is in the list.\n")
    L.append("Two (2) rules are shown, because a 12-month average is a blunt tool for a Texas utility bill: every December gas bill and every August electric bill sits far above its own yearly average. "
             "The guide's first standing order uses the 12-month average (it was written with 2 bills in the database). The course's standing order compares with the same period one (1) year earlier.\n")
    L.append("| Category | Latest bill | 12-month average | Versus average | Same period last year | Versus last year |\n|---|---|---|---|---|---|")
    for cat in ("electric", "gas", "water", "internet"):
        rr = q(conn, "SELECT period_end, amount FROM bills WHERE category=? AND recorded_at>=datetime(?, '-12 months') ORDER BY period_end DESC", cat, asof + "T23:59:59")
        if rr:
            amts = [x[1] for x in rr]; avg = sum(amts) / len(amts); ch = 100.0 * (amts[0] - avg) / avg
            pe = dt.date.fromisoformat(rr[0][0]); ly = pe.replace(year=pe.year - 1)
            prev = q(conn, "SELECT amount FROM bills WHERE category=? AND period_end BETWEEN ? AND ? ORDER BY period_end DESC LIMIT 1", cat,
                     (ly - dt.timedelta(days=15)).isoformat(), (ly + dt.timedelta(days=15)).isoformat())
            if prev:
                yoy = 100.0 * (amts[0] - prev[0][0]) / prev[0][0]
                prev_s, yoy_s = money(prev[0][0]), f"{yoy:+.1f} percent" + (" (ALERT)" if yoy > 20 else "")
            else:
                prev_s, yoy_s = "none", "n/a"
            L.append(f"| {cat} | {money(amts[0])} ({rr[0][0]}) | {money(avg)} | {ch:+.1f} percent{' (ALERT)' if ch > 20 else ''} | {prev_s} | {yoy_s} |")
    L.append("\nUnder the year-over-year rule nothing is over the line before the staged bills land, and the electric bill is over it after DEMO 2 (the water bill joins it after DEMO 6). "
             "Under the 12-month-average rule the December gas bill already reads as an alert, which is the lesson: the rule has to know about seasons.\n")
    # Spare 14
    rr = q(conn, "SELECT p.item_raw, p.store, p.purchased_on, s.sender, s.subject FROM purchases p JOIN sources s ON s.id=p.source_id WHERE p.item='milk' ORDER BY p.purchased_on DESC LIMIT 1")
    if rr:
        L.append(f"## Spare B. Show me the receipt behind that number.\n\nTool: `query_sql` joining `purchases` to `sources`.\n\n"
                 f"Answer, for the most recent milk purchase: `{rr[0][0]}` at {rr[0][1]} on {rr[0][2]}, from the email \"{rr[0][4]}\" sent by {rr[0][3]}.\n")
    # Staged bill
    if staged:
        L.append("## The Staged Bill (the Live Ingestion Demo)\n")
        pe = dt.date.fromisoformat(staged['period_end']); ly = pe.replace(year=pe.year - 1)
        prev = q(conn, "SELECT amount, usage_qty FROM bills WHERE category='electric' AND period_end BETWEEN ? AND ? ORDER BY period_end DESC LIMIT 1",
                 (ly - dt.timedelta(days=15)).isoformat(), (ly + dt.timedelta(days=15)).isoformat())
        yoy = f"{money(prev[0][0])} for {int(prev[0][1]):,} kWh, so the staged bill is {100.0*(staged['amount']-prev[0][0])/prev[0][0]:+.1f} percent above it" if prev else "not in the database"
        L.append(f"`staged_bill_txu.txt` and `.eml` hold the electric bill for the period ending {staged['period_end']}, which the seed held back on purpose: "
                 f"{money(staged['amount'])} for {staged['kwh']:,} kWh, due {staged['due']}. The 12-month electric average before it lands is {money(staged['average'])}, "
                 f"so the bill is {staged['pct']:+.1f} percent above that average. The same period last year was {yoy}. "
                 f"Either rule fires the ALERT on the first standing-orders run after the reader records it.\n")
    # Spare C and the staged water bill (DEMO 6, Part 4 on Pi)
    rr = q(conn, "SELECT period_end, amount, usage_qty FROM bills WHERE category='water' AND recorded_at>=datetime(?, '-12 months') ORDER BY period_end DESC", asof + "T23:59:59")
    if rr:
        amts = [x[1] for x in rr]; avg = sum(amts) / len(amts); ch = 100.0 * (amts[0] - avg) / avg
        L.append(f"## Spare C. Is my water bill going up?\n\nTool: `bill_trend(\"water\")`. Ask it right before DEMO 6 and again right after.\n\n"
                 f"Answer before the staged water bill: {len(rr)} water bills in the last 12 months, average {money(avg)}; the latest (period ending {rr[0][0]}) "
                 f"is {money(amts[0])} for {int(rr[0][2]):,} gallons, {ch:+.1f} percent versus that average, so the answer is "
                 + ("no (the sprinklers stop in September, and the fall and winter bills drop)." if ch < 0 else
                    "no, because the latest bill sits close to its own average." if ch <= 20 else
                    "already yes, so pick another --end for the course, because DEMO 6 needs a no before the leak."))
        if staged_water:
            amts2 = [staged_water['amount']] + amts; avg2 = sum(amts2) / len(amts2); ch2 = 100.0 * (staged_water['amount'] - avg2) / avg2
            L.append(f" Answer after DEMO 6 records it: the latest (period ending {staged_water['period_end']}) is {money(staged_water['amount'])} for "
                     f"{staged_water['gal']:,} gallons, {ch2:+.1f} percent versus the new 12-month average of {money(avg2)}, so the answer is yes, and the bill "
                     f"names a leak as the most likely cause.\n")
        else:
            L.append("\n")
    if staged_water:
        ly = (f"{money(staged_water['last_year_amount'])} for {staged_water['last_year_gal']:,} gallons, so the staged bill is "
              f"{100.0*(staged_water['amount']-staged_water['last_year_amount'])/staged_water['last_year_amount']:+.1f} percent above it"
              if staged_water['last_year_amount'] else "not in the database")
        L.append("## The Staged Water Bill (DEMO 6, Part 4 on Pi)\n")
        L.append(f"`staged_bill_dwu.txt` and `.eml` hold the water bill for the period ending {staged_water['period_end']}, which the seed held back on purpose: "
                 f"{money(staged_water['amount'])} for {staged_water['gal']:,} gallons, due {staged_water['due']}. The 12-month water average before it lands is "
                 f"{money(staged_water['average'])}, so the bill is {staged_water['pct']:+.1f} percent above that average. The same period last year was {ly}. "
                 f"Forward it (or paste the text into a new email) from your allowlisted address, and the mail reader records it with `record_bill`.\n")
    # Totals
    t = {tbl: q(conn, f"SELECT COUNT(*) FROM {tbl}")[0][0] for tbl in ("bills", "purchases", "notes", "activity", "sources")}
    L.append("## What Is in the Database\n")
    L.append("| Table | Rows |\n|---|---|")
    for k, v in t.items():
        L.append(f"| {k} | {v:,} |")
    rr = q(conn, "SELECT store, COUNT(DISTINCT purchased_on) FROM purchases WHERE category<>'fuel' GROUP BY store ORDER BY 2 DESC")
    L.append("\nReceipts by store over the whole 24 months: " + ", ".join(f"{s} {n}" for s, n in rr) + ".\n")
    with open(os.path.join(out_dir, "answer_key.md"), "w") as f:
        f.write("\n".join(L))


# ----------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--end", default=dt.date.today().isoformat(), help="last day of data, YYYY-MM-DD (default: today)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--months", type=int, default=24)
    ap.add_argument("--keep-latest-electric", action="store_true",
                    help="write the latest electric bill into the database instead of holding it back as the staged bill")
    ap.add_argument("--keep-latest-water", action="store_true",
                    help="write the latest water bill into the database instead of holding it back as the staged water bill")
    args = ap.parse_args()

    end = dt.date.fromisoformat(args.end)
    start = end.replace(day=1)
    for _ in range(args.months):
        start = (start - dt.timedelta(days=1)).replace(day=1)
    rng = random.Random(args.seed)
    out_dir = os.path.dirname(os.path.abspath(DB_PATH))
    os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    for suffix in ("-wal", "-shm", "-journal"):
        if os.path.exists(DB_PATH + suffix):
            os.remove(DB_PATH + suffix)

    with home_db.connect():
        pass
    bd = Backdater(DB_PATH)

    print(f"Seeding {DB_PATH} from {start} to {end} (seed {args.seed})")
    gen_notes(bd, end)
    held, held_water = gen_bills(rng, start, end, bd, hold_latest_electric=not args.keep_latest_electric,
                                 hold_latest_water=not args.keep_latest_water)
    receipts = gen_groceries(rng, start, end, bd)
    fills = gen_fuel(rng, start, end, bd)
    bd.conn.close()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    staged = write_staged_bill(held, conn, out_dir, end) if held else None
    staged_water = write_staged_water_bill(held_water, conn, out_dir, end) if held_water else None
    write_answer_key(conn, out_dir, end, staged, args.seed, staged_water)
    counts = {tbl: conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] for tbl in home_db.TABLES}
    with open(os.path.join(out_dir, "home.sql"), "w") as f:
        for line in conn.iterdump():
            f.write(line + "\n")
    conn.close()

    print(f"  receipts: {receipts}, fill-ups: {fills}")
    print("  rows:", ", ".join(f"{k} {v:,}" for k, v in counts.items()))
    if staged:
        print(f"  staged bill: {staged['amount']:.2f} for {staged['kwh']} kWh, {staged['pct']:+.1f}% above the 12-month average")
    if staged_water:
        print(f"  staged water bill: {staged_water['amount']:.2f} for {staged_water['gal']:,} gallons, {staged_water['pct']:+.1f}% above the 12-month average")
    print(f"  wrote home.sql, answer_key.md, staged_bill_txu.txt/.eml" + (", staged_bill_dwu.txt/.eml" if staged_water else "") + f" in {out_dir}")


if __name__ == "__main__":
    main()
