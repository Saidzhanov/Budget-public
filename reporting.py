"""Read models for balances and monthly activity."""

from calendar import monthrange
from contextlib import closing
from datetime import date
from hashlib import sha256
import json
from ledger import book_currency


def reconciliation_state(db, account, kind, currency, day):
    rows = list(db.execute("""
        SELECT e.id, e.booked_on, p.line, p.cad_minor, p.currency_minor
        FROM postings p JOIN entries e ON e.id = p.entry_id
        WHERE p.account_id = ? AND e.booked_on <= ? AND (? = 'payable' OR p.currency = ?)
        ORDER BY e.booked_on, e.id, p.line
    """, (account, day, kind, currency)))
    amount = sum(-row[3] if kind == "payable" else row[4] for row in rows)
    return amount, sha256(json.dumps(rows).encode()).hexdigest()


def money_on(ledger, day: date):
    with closing(ledger._connect()) as db:
        db.execute("BEGIN")
        base, _ = book_currency(db)
        rows = db.execute("""
            SELECT a.id, a.name, a.kind, COALESCE(pref.hidden, 0), p.currency,
                   COALESCE(SUM(CASE WHEN e.booked_on <= ? THEN p.cad_minor END), 0),
                   COALESCE(SUM(CASE WHEN e.booked_on <= ? THEN p.currency_minor END), 0)
            FROM accounts a LEFT JOIN postings p ON p.account_id = a.id
            LEFT JOIN entries e ON e.id = p.entry_id
            LEFT JOIN account_preferences pref ON pref.account = a.id
            WHERE a.kind IN ('wallet', 'receivable', 'payable')
            GROUP BY a.id, p.currency ORDER BY a.name, a.id, p.currency
        """, (day.isoformat(), day.isoformat()))
        accounts = {}
        for key, name, kind, hidden, currency, cad, units in rows:
            account = accounts.setdefault(key, {"id": key, "name": name, "kind": kind, "hidden": bool(hidden), "booked_cad": 0, "units": {}})
            account["booked_cad"] += -cad if kind == "payable" else cad
            if currency and units:
                account["units"][currency] = units
        prefs = dict(db.execute("SELECT account, currencies FROM account_preferences WHERE currencies IS NOT NULL"))
        for account in accounts.values():
            account["reconciliation"] = {}
            key, kind = account["id"], account["kind"]
            codes = {base} if kind == "payable" else {base, *account["units"], *json.loads(prefs.get(key, "[]"))}
            saved = {}
            for currency, fingerprint, actual, entry_id in db.execute("""
                SELECT currency, fingerprint, actual_minor, entry_id FROM reconciliations
                WHERE account = ? AND booked_on = ? ORDER BY rowid
            """, (key, day.isoformat())):
                saved[currency] = (fingerprint, actual, entry_id)
            for currency in codes | saved.keys():
                amount, fingerprint = reconciliation_state(db, key, kind, currency, day.isoformat())
                prior = saved.get(currency)
                account["reconciliation"][currency] = {
                    "amount": amount, "fingerprint": fingerprint,
                    "status": ("matched" if prior[0] == fingerprint else "outdated") if prior else None,
                    "actual": prior[1] if prior else None, "entry": prior[2] if prior else None,
                }
    return list(accounts.values())


def month_number(day: date):
    return (day.year - 1) * 12 + day.month - 1


def month_start(number: int):
    year, month = divmod(number, 12)
    return date(year + 1, month + 1, 1)


def chart_timeline(db, first: date, last: date):
    """Calendar-month buckets clipped to the selected dates, with carried balances."""
    months = [month_start(index) for index in range(month_number(first), month_number(last) + 1)]
    start, end = first.isoformat(), last.isoformat()
    by_month = {
        month: (income, expenses, allocated, money, net_assets, fx)
        for month, income, expenses, allocated, money, net_assets, fx in db.execute("""
            SELECT CASE WHEN e.booked_on < ? THEN '' ELSE substr(e.booked_on, 1, 7) END,
                SUM(CASE WHEN e.kind = 'income' AND a.kind = 'income' THEN -p.cad_minor ELSE 0 END),
                SUM(CASE WHEN e.kind IN ('expense', 'refund') AND a.kind = 'budget' THEN p.cad_minor ELSE 0 END),
                SUM(CASE WHEN e.kind IN ('budget', 'reserve', 'return to gross') AND a.kind = 'budget' THEN -p.cad_minor ELSE 0 END),
                SUM(CASE WHEN a.kind = 'wallet' THEN p.cad_minor ELSE 0 END),
                SUM(CASE WHEN a.kind IN ('wallet', 'receivable', 'payable') THEN p.cad_minor ELSE 0 END),
                SUM(CASE WHEN e.kind = 'realized fx' AND a.kind = 'fx' THEN -p.cad_minor ELSE 0 END)
            FROM entries e JOIN postings p ON p.entry_id = e.id
            JOIN accounts a ON a.id = p.account_id
            WHERE e.booked_on <= ?
            GROUP BY 1
        """, (start, end))
    }
    _, _, _, money, net_assets, _ = by_month.get("", (0,) * 6)
    timeline = []
    for first_of_month in months:
        month = first_of_month.isoformat()[:7]
        last_of_month = first_of_month.replace(day=monthrange(first_of_month.year, first_of_month.month)[1])
        income, expenses, allocated, money_change, net_change, fx = by_month.get(month, (0,) * 6)
        money += money_change
        net_assets += net_change
        timeline.append({"month": month, "income": income, "expenses": expenses, "allocated": allocated,
                         "money": money, "net_assets": net_assets, "fx": fx,
                         "from": max(first, first_of_month).isoformat(), "to": min(last, last_of_month).isoformat()})
    return timeline


def monthly_activity(ledger, month: str):
    # Parse and round-trip so that malformed prefixes cannot match valid dates.
    first = date.fromisoformat(month + "-01")
    if first.isoformat()[:7] != month:
        raise ValueError("Invalid month")
    last = first.replace(day=monthrange(first.year, first.month)[1])
    return period_activity(ledger, first, last, legacy_month=True)


def period_activity(ledger, first: date, last: date, *, legacy_month=False):
    if first > last:
        raise ValueError("Start date is after end date")
    start, end = first.isoformat(), last.isoformat()
    chart_start = month_start(max(0, month_number(first) - 5)) if legacy_month else first
    with closing(ledger._connect()) as db:
        db.execute("BEGIN")
        rows = db.execute("""
            SELECT e.kind, a.name, SUM(p.cad_minor)
            FROM entries e JOIN postings p ON p.entry_id = e.id
            JOIN accounts a ON a.id = p.account_id
            WHERE e.booked_on BETWEEN ? AND ? AND (
                (e.kind = 'income' AND a.kind = 'income') OR
                (e.kind IN ('expense', 'refund') AND a.kind = 'budget')
            )
            GROUP BY e.kind, a.id ORDER BY a.name, a.id
        """, (start, end))
        income, expenses = {}, {}
        for kind, name, amount in rows:
            if kind == "income":
                income[name] = income.get(name, 0) - amount
            else:
                expenses[name] = expenses.get(name, 0) + amount
        months = [
            {"month": period, "income": total_income, "expenses": total_expenses}
            for period, total_income, total_expenses in db.execute("""
                SELECT substr(e.booked_on, 1, 7) AS month,
                    SUM(CASE WHEN e.kind = 'income' AND a.kind = 'income' THEN -p.cad_minor ELSE 0 END),
                    SUM(CASE WHEN e.kind IN ('expense', 'refund') AND a.kind = 'budget' THEN p.cad_minor ELSE 0 END)
                FROM entries e JOIN postings p ON p.entry_id = e.id JOIN accounts a ON a.id = p.account_id
                WHERE e.kind IN ('income', 'expense', 'refund') AND e.booked_on BETWEEN ? AND ?
                GROUP BY month ORDER BY month DESC LIMIT 12
            """, ("0001-01-01", "9999-12-31") if legacy_month else (start, end))
        ]
        plan = [
            {"name": name, "allocated": allocated, "spent": spent}
            for name, allocated, spent in db.execute("""
                SELECT a.name,
                       COALESCE(SUM(CASE WHEN e.kind IN ('budget', 'reserve', 'return to gross') THEN -p.cad_minor END), 0),
                       COALESCE(SUM(CASE WHEN e.kind IN ('expense', 'refund') THEN p.cad_minor END), 0)
                FROM accounts a
                LEFT JOIN postings p ON p.account_id = a.id
                LEFT JOIN entries e ON e.id = p.entry_id AND e.booked_on BETWEEN ? AND ?
                WHERE a.kind = 'budget'
                GROUP BY a.id ORDER BY a.name, a.id
            """, (start, end))
        ]
        realized_fx = db.execute("""
            SELECT COALESCE(-SUM(p.cad_minor), 0)
            FROM entries e JOIN postings p ON p.entry_id = e.id
            JOIN accounts a ON a.id = p.account_id
            WHERE e.kind = 'realized fx' AND a.kind = 'fx' AND e.booked_on BETWEEN ? AND ?
        """, (start, end)).fetchone()[0]
        timeline = chart_timeline(db, chart_start, last)
    return {"income": income, "expenses": expenses, "months": months, "plan": plan,
            "realized_fx": realized_fx, "timeline": timeline, "from": start, "to": end}


def spending_history(ledger, day: date, count=3):
    """Return net expenses by category for previous completed calendar months."""
    ordinal = (day.year - 1) * 12 + day.month - 1
    months = []
    for index in range(max(0, ordinal - count), ordinal):
        year, month = divmod(index, 12)
        months.append(f"{year + 1:04}-{month + 1:02}")
    if not months:
        return {}
    with closing(ledger._connect()) as db:
        rows = db.execute("""
            SELECT p.account_id, substr(e.booked_on, 1, 7), SUM(p.cad_minor)
            FROM postings p JOIN entries e ON e.id = p.entry_id
            JOIN accounts a ON a.id = p.account_id
            WHERE e.booked_on >= ? AND e.booked_on < ?
              AND a.kind = 'budget' AND e.kind IN ('expense', 'refund')
            GROUP BY p.account_id, substr(e.booked_on, 1, 7)
        """, (months[0] + "-01", day.replace(day=1).isoformat()))
        totals = {(account, month): amount for account, month, amount in rows}
        accounts = [key for (key,) in db.execute("SELECT id FROM accounts WHERE kind = 'budget'")]
    return {account: [{"month": month, "spent": totals.get((account, month), 0)} for month in months]
            for account in accounts}

def budget_overview(ledger, month: str, today: date | None = None, selected: date | None = None):
    first = date.fromisoformat(month + "-01")
    if first.isoformat()[:7] != month:
        raise ValueError("Invalid month")
    today = today or date.today()
    last = first.replace(day=monthrange(first.year, first.month)[1])
    cutoff = selected or (today if today.isoformat()[:7] == month else last)
    if cutoff.isoformat()[:7] != month:
        raise ValueError("Selected date must match the month")
    with closing(ledger._connect()) as db:
        db.execute("BEGIN")
        categories, income = budget_snapshot(db, cutoff)
        if cutoff == today:
            current, current_income = categories, income
        else:
            current, current_income = budget_snapshot(db, today)
    return {"month": month, "as_of": cutoff.isoformat(), "today": today.isoformat(),
            "categories": categories, "current": current, "income": income, "current_income": current_income}


def budget_snapshot(db, cutoff):
    first = cutoff.replace(day=1)
    rows = db.execute("""
        SELECT a.id, a.name, COALESCE(t.kind, 'budget'),
               COALESCE((SELECT h.norm FROM budget_norm_history h WHERE h.account = a.id
                  AND h.effective_on <= ? ORDER BY h.effective_on DESC LIMIT 1), t.norm, 0),
               COALESCE(pref.hidden, 0),
               COALESCE(SUM(CASE WHEN e.booked_on < ? THEN -p.cad_minor END), 0),
               COALESCE(SUM(CASE WHEN e.booked_on >= ? AND e.kind IN ('budget', 'reserve', 'return to gross')
                                 THEN -p.cad_minor END), 0),
               COALESCE(SUM(CASE WHEN e.booked_on >= ? AND e.kind IN ('expense', 'refund')
                                 THEN p.cad_minor END), 0),
               COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN -p.cad_minor END), 0)
        FROM accounts a LEFT JOIN budget_targets t ON t.account = a.id
        LEFT JOIN account_preferences pref ON pref.account = a.id
        LEFT JOIN postings p ON p.account_id = a.id
        LEFT JOIN entries e ON e.id = p.entry_id AND e.booked_on <= ?
        WHERE a.kind = 'budget'
        GROUP BY a.id ORDER BY a.name, a.id
    """, (cutoff.isoformat(), first.isoformat(), first.isoformat(), first.isoformat(), cutoff.isoformat()))
    categories = [
        {"id": key, "name": name, "kind": kind, "norm": norm, "hidden": bool(hidden),
         "carried": carried, "allocated": allocated, "spent": spent, "available": available}
        for key, name, kind, norm, hidden, carried, allocated, spent, available in rows
    ]
    income = [
        {"id": key, "name": name, "received": received}
        for key, name, received in db.execute("""
            SELECT a.id, a.name, COALESCE(SUM(CASE WHEN e.id IS NOT NULL THEN -p.cad_minor END), 0)
            FROM accounts a LEFT JOIN postings p ON p.account_id = a.id
            LEFT JOIN entries e ON e.id = p.entry_id AND e.kind = 'income' AND e.booked_on BETWEEN ? AND ?
            WHERE a.kind = 'income'
            GROUP BY a.id ORDER BY a.name, a.id
        """, (first.isoformat(), cutoff.isoformat()))
    ]
    return categories, income
