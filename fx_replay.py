"""Recompute automatically derived FX from the posted transaction sequence."""

import json
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from itertools import groupby
from ledger import book_currency


def replay_fx(db):
    base, _ = book_currency(db)
    # Imported FX is treated as an explicit posting. Automatic FX is identified
    # by its source ID and by the absence of historical provenance.
    entries = dict(db.execute("SELECT id, kind FROM entries"))
    requests = dict(db.execute("SELECT entry_id, request FROM movement_requests"))
    derived = {}
    for entry, kind in entries.items():
        if kind != "realized fx":
            continue
        prefix, _, source = entry.partition(":")
        if prefix in {"fx", "wallet-fx"} and (
            source in requests or (source.startswith(("expense:", "correction:")) and source in entries)
        ):
            derived[entry] = source
    for (entry,) in db.execute("SELECT DISTINCT entry_id FROM entry_sources"):
        derived.pop(entry, None)

    corrected = {entry.removeprefix("correction:") for entry in entries if entry.startswith("correction:")}
    canceled = corrected | {"correction:" + entry for entry in corrected}
    current = {entry for entry, source in derived.items() if source not in canceled}
    rows = list(db.execute("""
        SELECT e.id, e.booked_on, e.kind, p.line, a.id, a.kind, p.cad_minor, p.currency, p.currency_minor
        FROM entries e JOIN postings p ON p.entry_id = e.id JOIN accounts a ON a.id = p.account_id
        WHERE a.kind IN ('wallet', 'receivable')
        ORDER BY e.booked_on, e.rowid, p.line
    """))
    units = defaultdict(int)
    booked = defaultdict(int)
    receivable_book = defaultdict(int)
    receivable_open = defaultdict(set)
    basis = defaultdict(Decimal)
    wanted = {}
    for entry, postings in groupby(rows, key=lambda row: row[0]):
        if entry in canceled or entry in derived:
            continue
        lines = list(postings)
        _, day, kind, line, account, account_kind, recorded_cad, currency, change = lines[0]
        key = account, currency
        native = entry in requests or entry.startswith("expense:")
        carrying = None
        if kind == "transfer" and entry in requests and currency not in {None, base} and change and change < 0:
            if units[key] >= -change and basis[key] > 0:
                carrying = int((basis[key] * -change / units[key]).to_integral_value(rounding=ROUND_HALF_UP))
            fallback = json.loads(requests[entry]).get("cad_minor")
            carrying = carrying or (fallback if type(fallback) is int and fallback > 0 else abs(recorded_cad))
            db.execute("""
                UPDATE postings SET cad_minor = CASE line WHEN 1 THEN -? ELSE ? END
                WHERE entry_id = ? AND cad_minor <> CASE line WHEN 1 THEN -? ELSE ? END
            """, (carrying, carrying, entry, carrying, carrying))

        for _, _, _, position, target, target_kind, cad, code, delta in lines:
            if carrying is not None:
                cad = -carrying if position == 1 else carrying
            unit_key = target, code
            before = units[unit_key]
            units[unit_key] += delta or 0
            booked[unit_key] += cad
            if target_kind == "receivable":
                receivable_book[target] += cad
                if units[unit_key]:
                    receivable_open[target].add(code)
                else:
                    receivable_open[target].discard(code)
            if delta and delta > 0:
                basis[unit_key] += Decimal(cad) * max(0, before + delta) / delta if before < 0 else cad
            elif delta and before > 0:
                basis[unit_key] -= basis[unit_key] * min(-delta, before) / before
            if units[unit_key] <= 0:
                basis[unit_key] = Decimal(0)

        if (native and line == 1 and account_kind == "wallet" and currency not in {None, base}
                and change < 0 and not units[key] and booked[key]):
            adjustment = "wallet-fx:" + entry
            if adjustment not in entries or adjustment in derived:
                wanted[adjustment] = (day, account, currency, booked[key])
                booked[key] = 0
        if (native and kind == "collect debt" and line == 1 and account_kind == "receivable"
                and not receivable_open[account] and receivable_book[account]):
            adjustment = "fx:" + entry
            if adjustment not in entries or adjustment in derived:
                wanted[adjustment] = (day, account, None, receivable_book[account])
                receivable_book[account] = 0

    for entry in current - wanted.keys():
        db.execute("DELETE FROM postings WHERE entry_id = ?", (entry,))
        db.execute("DELETE FROM entries WHERE id = ?", (entry,))
    if wanted:
        db.execute("INSERT OR IGNORE INTO accounts VALUES ('system:realized-fx', 'Realized exchange differences', 'fx')")
    for entry, (day, account, currency, residual) in wanted.items():
        if entry in current:
            db.execute("UPDATE postings SET cad_minor = CASE line WHEN 1 THEN -? ELSE ? END WHERE entry_id = ?",
                       (residual, residual, entry))
        else:
            db.execute("INSERT INTO entries VALUES (?, ?, 'realized fx', '')", (entry, day))
            db.executemany("INSERT INTO postings VALUES (?, ?, ?, ?, ?, ?)", (
                (entry, 1, account, -residual, currency, 0 if currency else None),
                (entry, 2, "system:realized-fx", residual, None, None),
            ))
