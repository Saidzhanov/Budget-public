"""Serve the Budget application and its SQLite ledger."""

import argparse
import base64
import ipaddress
import os
import ssl
import socket
import csv
import hashlib
import hmac
import io
import sqlite3
from tempfile import TemporaryDirectory
from threading import Lock
import json
import secrets
import re
from contextlib import closing
from dataclasses import asdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

from budget_archive import AUXILIARY_SCHEMA, TABLES, export_archive, restore_archive, restore_uploaded
from fx_replay import replay_fx
from ledger import Ledger, Operation, book_currency
from monthly_budget import BudgetChanged, BudgetDraft, BudgetLine, BudgetTarget, MonthlyBudget


from reporting import budget_overview, money_on, monthly_activity, period_activity, reconciliation_state, spending_history

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/budget/prepare": ("prepare.html", "text/html; charset=utf-8"),
    "/budget-overview.js": ("budget-overview.js", "text/javascript; charset=utf-8"),
    "/movement": ("movement.html", "text/html; charset=utf-8"),
    "/movement.js": ("movement.js", "text/javascript; charset=utf-8"),
    "/money": ("overview.html", "text/html; charset=utf-8"),
    "/reports": ("overview.html", "text/html; charset=utf-8"),
    "/overview.js": ("overview.js", "text/javascript; charset=utf-8"),
    "/settings": ("settings.html", "text/html; charset=utf-8"),
    "/templates": ("templates.html", "text/html; charset=utf-8"),
    "/templates.js": ("templates.js", "text/javascript; charset=utf-8"),
    "/settings.js": ("settings.js", "text/javascript; charset=utf-8"),
    "/expense": ("expense.html", "text/html; charset=utf-8"),
    "/expense.js": ("expense.js", "text/javascript; charset=utf-8"),
    "/journal": ("journal.html", "text/html; charset=utf-8"),
    "/journal.js": ("journal.js", "text/javascript; charset=utf-8"),
    "/shell.js": ("shell.js", "text/javascript; charset=utf-8"),
    "/format.js": ("format.js", "text/javascript; charset=utf-8"),
    "/budget.css": ("budget.css", "text/css; charset=utf-8"),
    "/budget.js": ("budget.js", "text/javascript; charset=utf-8"),
}
TARGETS = (
    BudgetTarget("groceries", 80_000),
    BudgetTarget("household", 30_000),
    BudgetTarget("travel", 30_000, "reserve"),
)


def seed_demo(ledger):
    today = date.today()
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
            if db.execute("SELECT 1 FROM entries WHERE id = 'demo-income'").fetchone():
                db.execute("INSERT OR IGNORE INTO accounts VALUES ('card', 'Credit card', 'payable')")
            return
        db.executemany("INSERT INTO accounts VALUES (?, ?, ?)", (
            ("cash", "Wallet", "wallet"), ("salary", "Salary", "income"),
            ("card", "Credit card", "payable"),
            ("gross", "Gross", "gross"), ("groceries", "Groceries", "budget"),
            ("household", "Household", "budget"), ("travel", "Travel", "budget"),
        ))
        for operation in (
            Operation("demo-income", today, "income", "salary", "cash", 140_000, "CAD", 140_000),
            Operation("demo-grossing", today, "grossing", "gross", "salary", 30_000),
            Operation("demo-allocation", today, "budget", "groceries", "gross", 10_000),
        ):
            ledger._insert_operation(db, operation)


ACCOUNT_TYPES = {
    "wallet": "wallet", "payable": "payable", "receivable": "receivable",
    "income": "income", "budget": "budget", "reserve": "budget",
}
def initialize_settings(ledger, *, demo=True):
    with closing(ledger._connect()) as db, db:
        db.executescript(AUXILIARY_SCHEMA)
        if demo:
            db.executemany("""
                INSERT OR IGNORE INTO budget_targets
                SELECT id, ?, ? FROM accounts WHERE id = ? AND kind = 'budget'
            """, ((target.kind, target.monthly_norm, target.account) for target in TARGETS))

def currency_digits(db):
    return dict(db.execute("SELECT code, digits FROM currencies ORDER BY code"))


def currencies_of(ledger):
    with closing(ledger._connect()) as db:
        return currency_digits(db)


def currency_input(data):
    code, digits = data["code"].strip().upper(), data["digits"]
    if not re.fullmatch(r"[A-Z]{3}", code) or type(digits) is not int or not 0 <= digits <= 6:
        raise ValueError("Expected a three-letter currency code and 0 to 6 decimal places")
    if code == "CAD" and digits != 2:
        raise ValueError("CAD uses two decimal places")
    return code, digits


def add_currency(ledger, data):
    code, digits = currency_input(data)
    with closing(ledger._connect()) as db, db:
        if not db.execute("INSERT OR IGNORE INTO currencies VALUES (?, ?)", (code, digits)).rowcount:
            raise ExpenseConflict("Currency already exists")
    return code


def unused_currencies(db):
    base, _ = book_currency(db)
    return sorted(set(currency_digits(db)) - {base} - {code for (code,) in db.execute("""
        SELECT currency FROM postings WHERE currency IS NOT NULL
        UNION SELECT currency FROM recurring_foreign
        UNION SELECT 'CAD' FROM recurring_expenses r
            WHERE r.active = 1 AND NOT EXISTS (SELECT 1 FROM recurring_foreign f WHERE f.template = r.id)
        UNION SELECT currency FROM reconciliations
        UNION SELECT json_extract(draft, '$.currency') FROM operation_templates
        UNION SELECT json_extract(draft, '$.received_currency') FROM operation_templates
    """)})


def delete_currency(ledger, code):
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if code not in currency_digits(db):
            return
        if code not in unused_currencies(db):
            raise ExpenseConflict("Currency is the book currency or in use")
        for account, raw in db.execute("SELECT account, currencies FROM account_preferences WHERE currencies IS NOT NULL"):
            currencies = json.loads(raw)
            if code in currencies:
                db.execute("UPDATE account_preferences SET currencies = ? WHERE account = ?",
                           (json.dumps([other for other in currencies if other != code]), account))
        db.execute("DELETE FROM currencies WHERE code = ?", (code,))


def change_book_currency(ledger, data):
    code, digits = currency_input(data)
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        old, old_digits = book_currency(db)
        if code == old:
            return
        if db.execute("SELECT 1 FROM entries LIMIT 1").fetchone():
            raise ExpenseConflict("The ledger already has transactions")
        currencies = currency_digits(db)
        digits = currencies.get(code, digits)
        db.execute("INSERT OR IGNORE INTO currencies VALUES (?, ?)", (code, digits))
        db.execute("UPDATE book_settings SET currency = ? WHERE id = 1", (code,))
        # Empty ledgers can already have plans. Preserve the entered nominal amounts
        # when changing decimal precision, and require a new quote for saved rates.
        def rescale(amount):
            value = int(Decimal(amount).scaleb(digits - old_digits).to_integral_value(rounding=ROUND_HALF_UP))
            if value > 999_999_999_999:
                raise ValueError("A saved amount is too large for the new currency precision")
            return value

        db.create_function("rescale_norm", 1, rescale)
        for table in ("budget_targets", "budget_norm_history"):
            try:
                db.execute(f"UPDATE {table} SET norm = rescale_norm(norm)")
            except sqlite3.OperationalError as error:
                raise ValueError("Cannot rescale existing norms") from error
        for key, raw in list(db.execute("SELECT id, draft FROM operation_templates")):
            draft = json.loads(raw)
            draft.pop("rate", None)
            if draft.get("currency") == code:
                draft["cad_minor"] = draft["amount_minor"]
            elif draft.get("received_currency") == code:
                draft["cad_minor"] = draft["received_minor"]
            elif "cad_minor" in draft:
                draft["cad_minor"] = rescale(draft["cad_minor"])
            for part in draft.get("splits", []):
                part["cad_minor"] = rescale(part["cad_minor"])
            db.execute("UPDATE operation_templates SET draft = ? WHERE id = ?", (json.dumps(draft), key))
        replace_only_currency = len(currencies) == 1 and old in unused_currencies(db)
        for account, kind, raw in list(db.execute("""
            SELECT a.id, a.kind, p.currencies FROM accounts a
            JOIN account_preferences p ON p.account = a.id WHERE p.currencies IS NOT NULL
        """)):
            codes = json.loads(raw)
            if kind == "payable" or (replace_only_currency and old in codes):
                db.execute("UPDATE account_preferences SET currencies = ? WHERE account = ?", (json.dumps([code]), account))
        if replace_only_currency:
            db.execute("DELETE FROM currencies WHERE code = ?", (old,))


def reset_budget(ledger, data, backup):
    code, digits = currency_input(data)
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        with TemporaryDirectory(prefix="budget-reset-", dir=backup.parent) as folder:
            snapshot = Path(folder) / "previous.sqlite3"
            with closing(ledger._connect()) as source, closing(sqlite3.connect(snapshot)) as destination:
                source.backup(destination)
            os.replace(snapshot, backup)
        for table in reversed(TABLES):
            db.execute(f"DELETE FROM {table}")
        db.execute("INSERT INTO currencies VALUES (?, ?)", (code, digits))
        db.execute("INSERT INTO book_settings VALUES (1, ?)", (code,))
        db.execute("INSERT INTO accounts VALUES ('gross', 'Gross', 'gross')")


def template_accounts(db):
    accounts = {key for (key,) in db.execute("""
        SELECT account FROM recurring_expenses WHERE active = 1
        UNION SELECT category FROM recurring_expenses WHERE active = 1
    """)}
    for (raw,) in db.execute("SELECT draft FROM operation_templates"):
        draft = json.loads(raw)
        accounts.update(draft[key] for key in ("account", "category", "sender", "recipient")
                        if isinstance(draft.get(key), str))
        splits = draft.get("splits")
        if isinstance(splits, list):
            accounts.update(part["category"] for part in splits
                            if isinstance(part, dict) and isinstance(part.get("category"), str))
    return accounts


def delete_account(ledger, key):
    if not isinstance(key, str) or not key:
        raise ValueError("Invalid account")
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        account = db.execute("SELECT kind FROM accounts WHERE id = ?", (key,)).fetchone()
        if account is None:
            return
        if account[0] not in ACCOUNT_TYPES.values() or db.execute(
            "SELECT 1 FROM postings WHERE account_id = ? LIMIT 1", (key,),
        ).fetchone():
            raise ExpenseConflict("System account or account with postings")
        if key in template_accounts(db) or db.execute(
            "SELECT 1 FROM reconciliations WHERE account = ? LIMIT 1", (key,),
        ).fetchone():
            raise ExpenseConflict("Account is used by a template or reconciliation")
        db.execute("""
            DELETE FROM recurring_foreign WHERE template IN (
                SELECT id FROM recurring_expenses WHERE active = 0 AND (account = ? OR category = ?)
            )
        """, (key, key))
        db.execute("DELETE FROM recurring_expenses WHERE active = 0 AND (account = ? OR category = ?)", (key, key))
        db.execute("DELETE FROM budget_norm_history WHERE account = ?", (key,))
        db.execute("DELETE FROM budget_targets WHERE account = ?", (key,))
        db.execute("DELETE FROM account_preferences WHERE account = ?", (key,))
        db.execute("DELETE FROM accounts WHERE id = ?", (key,))


def account_settings(ledger):
    with closing(ledger._connect()) as db:
        available = currency_digits(db)
        base, _ = book_currency(db)
        template_links = template_accounts(db)
        return [
            {"id": key, "name": name, "kind": kind, "norm": norm, "hidden": bool(hidden),
             "can_delete": kind in ACCOUNT_TYPES and not posted and not reconciled and key not in template_links,
             "currencies": (json.loads(codes) if codes is not None else default_currencies(kind, available, base)),
             "available_currencies": default_currencies(kind, available, base)}
            for key, name, kind, norm, hidden, codes, posted, reconciled in db.execute("""
                SELECT a.id, a.name, COALESCE(t.kind, a.kind), t.norm,
                       COALESCE(pref.hidden, 0), pref.currencies,
                       a.id IN (SELECT account_id FROM postings),
                       a.id IN (SELECT account FROM reconciliations)
                FROM accounts a LEFT JOIN budget_targets t ON t.account = a.id
                LEFT JOIN account_preferences pref ON pref.account = a.id
                ORDER BY a.name, a.id
            """)
        ]


def default_currencies(kind, available, base):
    if kind in {"wallet", "receivable"}:
        return sorted(available)
    return [base] if kind == "payable" else []


def update_account(ledger, data):
    key, name = data["id"], data["name"].strip()
    hidden, currencies = data["hidden"], data["currencies"]
    if not 1 <= len(name) <= 80 or type(hidden) is not bool or not isinstance(currencies, list):
        raise ValueError("Invalid account settings")
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        account = db.execute("SELECT kind FROM accounts WHERE id = ?", (key,)).fetchone()
        if not account or not set(currencies) <= set(default_currencies(account[0], currency_digits(db), book_currency(db)[0])):
            raise ValueError("Invalid account currencies")
        if account[0] in {"gross", "fx", "equity"}:
            raise ValueError("System accounts cannot be edited")
        if any(existing.casefold() == name.casefold() for (existing,) in db.execute(
            "SELECT name FROM accounts WHERE id <> ?", (key,),
        )):
            raise ExpenseConflict("Account name already used")
        db.execute("UPDATE accounts SET name = ? WHERE id = ?", (name, key))
        db.execute("""
            INSERT INTO account_preferences VALUES (?, ?, ?)
            ON CONFLICT(account) DO UPDATE SET hidden = excluded.hidden, currencies = excluded.currencies
        """, (key, hidden, json.dumps(sorted(set(currencies)))))
        if account[0] == "budget" and "norm" in data:
            write_norm(db, key, data["norm"])


def write_norm(db, key, norm):
    if type(norm) is not int or not 0 <= norm <= 999_999_999_999:
        raise ValueError("Invalid monthly target")
    old = db.execute("SELECT norm FROM budget_targets WHERE account = ?", (key,)).fetchone()
    if old is None:
        db.execute("INSERT INTO budget_targets VALUES (?, 'budget', 0)", (key,))
    previous = old[0] if old else 0
    if previous != norm:
        db.execute("INSERT OR IGNORE INTO budget_norm_history VALUES (?, '0001-01-01', ?)", (key, previous))
        db.execute("""
            INSERT INTO budget_norm_history VALUES (?, ?, ?)
            ON CONFLICT(account, effective_on) DO UPDATE SET norm = excluded.norm
        """, (key, date.today().isoformat(), norm))
        db.execute("UPDATE budget_targets SET norm = ? WHERE account = ?", (norm, key))


def save_norm(ledger, data):
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT kind FROM accounts WHERE id = ?", (data["id"],)).fetchone() != ("budget",):
            raise ValueError("Unknown budget account")
        write_norm(db, data["id"], data["norm"])


def norm_suggestions(ledger):
    history = spending_history(ledger, date.today(), 6)
    return {
        key: max(0, (2 * sum(month["spent"] for month in months) + len(months)) // (2 * len(months)))
        for key, months in history.items()
    }


def add_account(ledger, data):
    name = data["name"].strip()
    kind = data["kind"]
    norm = data.get("norm", 0)
    if not 1 <= len(name) <= 80 or kind not in ACCOUNT_TYPES:
        raise ValueError("Invalid account name or kind")
    if type(norm) is not int or not 0 <= norm <= 999_999_999_999:
        raise ValueError("Invalid monthly target")
    if kind not in {"budget", "reserve"} and norm:
        raise ValueError("Only budget accounts have monthly targets")
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if any(existing.casefold() == name.casefold() for (existing,) in db.execute("SELECT name FROM accounts")):
            raise ExpenseConflict("Account name already used")
        key = str(uuid4())
        db.execute("INSERT INTO accounts VALUES (?, ?, ?)", (key, name, ACCOUNT_TYPES[kind]))
        if kind in {"budget", "reserve"}:
            db.execute("INSERT INTO budget_targets VALUES (?, ?, ?)", (key, kind, norm))
        if "currencies" in data:
            codes = data["currencies"]
            if not isinstance(codes, list) or not set(codes) <= set(default_currencies(kind, currency_digits(db), book_currency(db)[0])):
                raise ValueError("Invalid account currencies")
            db.execute("INSERT INTO account_preferences VALUES (?, 0, ?)",
                       (key, json.dumps(sorted(set(codes)))))
    return key


def lookup_rate(currency, booked_on, base="CAD"):
    if not re.fullmatch(r"[A-Z]{3}", currency) or currency == base or booked_on > date.today():
        raise ValueError("Invalid rate request")
    query = urlencode({"base": currency, "quotes": base, "date": booked_on.isoformat()})
    with urlopen("https://api.frankfurter.dev/v2/rates?" + query, timeout=5) as response:
        data = json.loads(response.read(8192), parse_float=Decimal)
    for row in data:
        if row["base"] == currency and row["quote"] == base and date.fromisoformat(row["date"]) <= booked_on:
            rate = Decimal(row["rate"])
            if rate.is_finite() and rate > 0:
                return {"rate": str(rate), "observed_on": row["date"], "provider": "Frankfurter"}
    raise LookupError("No reference rate")

class ExpenseConflict(ValueError):
    """A request ID was already used for a different expense."""


def expense_options(ledger):
    accounts = [row for row in account_settings(ledger) if not row["hidden"]]
    with closing(ledger._connect()) as db:
        digits = currency_digits(db)
    return {
        "precision": digits,
        "accounts": [row for row in accounts if row["kind"] in {"wallet", "payable"} and row["currencies"]],
        "categories": [row for row in accounts if row["kind"] in {"budget", "reserve"}],
        "income_categories": [row for row in accounts if row["kind"] == "income"],
    }


TEMPLATE_KINDS = {"expense", "income", "transfer", "exchange", "give debt", "collect debt",
                  "take on debt", "return debt"}


def operation_templates(ledger):
    with closing(ledger._connect()) as db:
        templates = [{"id": key, "name": name, "draft": json.loads(draft)}
                     for key, name, draft in db.execute("SELECT id, name, draft FROM operation_templates")]
        # Old archives retain recurring expenses. Expose active rows as manual templates.
        for key, name, account, category, cad, currency, amount in db.execute("""
            SELECT r.id, r.name, r.account, r.category, r.cad_minor, COALESCE(f.currency, 'CAD'),
                   COALESCE(f.amount_minor, r.cad_minor)
            FROM recurring_expenses r LEFT JOIN recurring_foreign f ON f.template = r.id
            WHERE r.active = 1
        """):
            templates.append({"id": key, "name": name, "draft": {
                "kind": "expense", "account": account, "category": category, "cad_minor": cad,
                "currency": currency, "amount_minor": amount, "memo": name,
            }})
    return sorted(templates, key=lambda template: (template["name"].casefold(), template["id"]))


def save_operation_template(ledger, data, *, delete=False):
    key = data["id"]
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not isinstance(key, str) or not key:
            raise ValueError("Invalid template ID")
        if delete:
            db.execute("DELETE FROM operation_templates WHERE id = ?", (key,))
            db.execute("UPDATE recurring_expenses SET active = 0 WHERE id = ?", (key,))
            return key
        editing = data.get("editing", False)
        if type(editing) is not bool:
            raise ValueError("Invalid template edit")
        if editing:
            existing = db.execute("""
                SELECT 1 FROM operation_templates WHERE id = ?
                UNION ALL SELECT 1 FROM recurring_expenses WHERE id = ? AND active = 1
            """, (key, key)).fetchone()
            if not existing:
                raise ValueError("Template unavailable")
        else:
            key = str(UUID(key))
        name = data["name"].strip()
        draft = data["draft"]
        kind = draft["kind"]
        common = {"kind", "currency", "amount_minor", "cad_minor", "memo"}
        if kind in {"expense", "income"}:
            allowed = common | {"account", "category", "rate", "splits"}
            accounts = [draft["account"]]
            accounts += [part["category"] for part in draft["splits"]] if "splits" in draft else [draft["category"]]
        else:
            allowed = common | {"sender", "recipient", "received_minor", "received_currency"}
            accounts = [draft["sender"], draft["recipient"]]
        amounts = [draft["amount_minor"]]
        amounts += [draft["cad_minor"]] if "rate" not in draft else []
        if kind == "exchange":
            amounts.append(draft["received_minor"])
        if "splits" in draft:
            amounts.extend(part["cad_minor"] for part in draft["splits"])
        if (kind not in TEMPLATE_KINDS or not 1 <= len(name) <= 80 or set(draft) - allowed
                or not isinstance(draft["memo"], str) or len(draft["memo"]) > 500
                or any(not isinstance(account, str) or not db.execute(
                    "SELECT 1 FROM accounts WHERE id = ?", (account,)).fetchone() for account in accounts)
                or any(code not in currency_digits(db) for code in
                       ([draft["currency"], draft["received_currency"]] if kind == "exchange" else [draft["currency"]]))
                or any(type(amount) is not int or not 0 < amount <= 999_999_999_999 for amount in amounts)):
            raise ValueError("Invalid operation template")
        db.execute("""
            INSERT INTO operation_templates VALUES (?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET name = excluded.name, draft = excluded.draft
        """, (key, name, json.dumps(draft, allow_nan=False)))
        if editing:
            db.execute("UPDATE recurring_expenses SET active = 0 WHERE id = ?", (key,))
        return key


def save_expense(ledger, data):
    kind = data.get("kind", "expense")
    if kind not in {"income", "expense"}:
        raise ValueError("Invalid entry kind")
    booked_on = date.fromisoformat(data["booked_on"])
    request_id = str(UUID(data["request_id"]))
    entry_id = kind + ":" + request_id
    sender, category, currency = data["account"], data.get("category"), data["currency"]
    splits = tuple((row["category"], row["cad_minor"]) for row in data.get("splits", ()))
    if splits:
        if kind != "expense" or len(splits) > 20:
            raise ValueError("Invalid expense split")
        category = splits[0][0]
    amount = data["amount_minor"]
    with closing(ledger._connect()) as db:
        base, base_digits = book_currency(db)
        digits = currency_digits(db).get(currency)
    if digits is None:
        raise ValueError("Unknown currency")
    if type(amount) is not int or not 0 < amount <= 999_999_999_999:
        raise ValueError("Invalid expense amount")
    rate = None
    if "rate" in data:
        text = data["rate"]
        if currency == base or not isinstance(text, str) or len(text) > 24:
            raise ValueError("Invalid exchange rate")
        try:
            value = Decimal(text)
        except InvalidOperation as error:
            raise ValueError("Invalid exchange rate") from error
        if not value.is_finite() or not 0 < value <= 1_000_000 or value.as_tuple().exponent < -12:
            raise ValueError("Invalid exchange rate")
        rate = format(value.normalize(), "f")
        cad = int((Decimal(amount).scaleb(base_digits - digits) * value).to_integral_value(rounding=ROUND_HALF_UP))
    else:
        cad = data["cad_minor"]
    memo = data.get("memo", "").strip()
    if len(memo) > 500:
        raise ValueError("Invalid expense")
    if any(type(value) is not int or not 0 < value <= 999_999_999_999 for value in (amount, cad)):
        raise ValueError("Invalid expense amount")
    if currency == base and amount != cad:
        raise ValueError("Book-currency amount must equal its equivalent")
    original = data.get("corrects")
    if original is not None and (not isinstance(original, str) or not original):
        raise ValueError("Invalid original entry")
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        account = db.execute("SELECT kind FROM accounts WHERE id = ?", (sender,)).fetchone()
        if account is None or account[0] not in {"wallet", "payable"}:
            raise ValueError("Invalid payment account")
        if account[0] == "payable" and (kind == "income" or currency != base):
            raise ValueError("Credit card expenses use the book currency")
        tracked = account[0] == "wallet"
        existing = db.execute("SELECT booked_on, kind, memo FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if existing is not None:
            postings = list(db.execute("""
                SELECT account_id, cad_minor, currency, currency_minor
                FROM postings WHERE entry_id = ? ORDER BY line
            """, (entry_id,)))
            expected = [
                (sender, -cad, currency if tracked else None, -amount if tracked else None),
                (category, cad, None, None),
            ]
            if splits:
                expected[1:] = [(key, value, None, None) for key, value in splits]
            recorded_rate = db.execute("SELECT cad_per_unit FROM expense_fx WHERE entry_id = ?", (entry_id,)).fetchone()
            correction = db.execute("""
                SELECT substr(id, length('correction:') + 1) FROM entries
                WHERE id LIKE 'correction:%' AND memo = ?
            """, (entry_id,)).fetchone()
            if kind == "income":
                expected = [(key, -value, code, -units if units is not None else None)
                            for key, value, code, units in reversed(expected)]
            if (existing != (booked_on.isoformat(), kind, memo) or postings != expected
                    or (recorded_rate[0] if recorded_rate else None) != rate
                    or (correction[0] if correction else None) != original):
                raise ExpenseConflict("Request ID already used")
            return entry_id
        if original:
            if db.execute("SELECT 1 FROM entries WHERE id = ?", ("refund:" + original,)).fetchone():
                raise ExpenseConflict("Refunded entry cannot be corrected")
            reverse_entry(db, original, entry_id, kind)
        prefs = dict((account_id, (hidden, codes)) for account_id, hidden, codes in db.execute(
            "SELECT account, hidden, currencies FROM account_preferences WHERE account IN (?, ?)",
            (sender, category),
        ))
        hidden, codes = prefs.get(sender, (False, None))
        if hidden or prefs.get(category, (False, None))[0] or any(
            db.execute("SELECT hidden FROM account_preferences WHERE account = ?", (key,)).fetchone() == (1,)
            for key, _ in splits
        ):
            raise ValueError("A selected account is hidden")
        if codes is not None and currency not in json.loads(codes):
            raise ValueError("Currency is disabled for this account")
        source, destination = (category, sender) if kind == "income" else (sender, category)
        ledger._insert_operation(db, Operation(
            entry_id, booked_on, kind, source, destination, cad,
            currency if tracked else None, amount if tracked else None, memo,
        ), splits)
        if rate is not None:
            db.execute("INSERT INTO expense_fx VALUES (?, ?)", (entry_id, rate))
        if currency != base or original:
            replay_fx(db)
    return entry_id


def save_movement(ledger, data):
    kind = data["kind"]
    if kind not in {"transfer", "exchange", "give debt", "collect debt", "take on debt", "return debt"}:
        raise ValueError("Unknown movement")
    entry_id = "move:" + str(UUID(data["request_id"]))
    booked_on = date.fromisoformat(data["booked_on"])
    sender, recipient = data["sender"], data["recipient"]
    amount, cad, currency = data["amount_minor"], data["cad_minor"], data["currency"]
    received, received_currency = data.get("received_minor"), data.get("received_currency")
    memo = data.get("memo", "").strip()
    original = data.get("corrects")
    if original is not None and (not isinstance(original, str) or not original):
        raise ValueError("Invalid original entry")
    to_validate = (amount, cad, received) if kind == "exchange" else (amount, cad)
    if len(memo) > 500 or any(type(n) is not int or not 0 < n <= 999_999_999_999 for n in to_validate):
        raise ValueError("Invalid movement amount")
    operation = Operation(entry_id, booked_on, kind, sender, recipient, cad, currency, amount, memo,
                          received_currency=received_currency, received_minor=received)
    request = json.dumps({**asdict(operation), **({"corrects": original} if original else {})},
                         sort_keys=True, default=date.isoformat)
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        base, _ = book_currency(db)
        old = db.execute("SELECT request FROM movement_requests WHERE entry_id = ?", (entry_id,)).fetchone()
        if old:
            if old[0] != request:
                raise ExpenseConflict("Request ID already used")
            return entry_id
        for key, code in ((sender, currency), (recipient, received_currency or currency)):
            row = db.execute("""
                SELECT a.kind, COALESCE(pref.hidden, 0), pref.currencies
                FROM accounts a LEFT JOIN account_preferences pref ON pref.account = a.id WHERE a.id = ?
            """, (key,)).fetchone()
            if not row or row[1]:
                raise ValueError("Invalid movement account")
            if row[2] is not None and code not in json.loads(row[2]):
                raise ValueError("Currency is disabled for this account")
            if row[0] == "payable" and code != base:
                raise ValueError("Payable movements use the book currency")
        if original:
            reverse_entry(db, original, entry_id, kind)
        ledger._insert_operation(db, operation)
        db.execute("INSERT INTO movement_requests VALUES (?, ?)", (entry_id, request))
        if currency != base or received_currency not in {None, base} or original or kind == "collect debt":
            replay_fx(db)
    return entry_id


def reverse_entry(db, original, replacement, kind):
    reverse = "correction:" + original
    old = db.execute("""
        SELECT e.booked_on, e.kind, p.cad_minor FROM entries e
        JOIN postings p ON p.entry_id = e.id AND p.line = 1 WHERE e.id = ?
    """, (original,)).fetchone()
    if not old or old[1] != kind or (replacement and old[2] >= 0) or db.execute(
        "SELECT 1 FROM entries WHERE id = ?", (reverse,),
    ).fetchone():
        raise ExpenseConflict("Original entry cannot be corrected")
    db.execute("INSERT INTO entries VALUES (?, ?, ?, ?)", (reverse, old[0], kind, replacement))
    db.execute("""
        INSERT INTO postings SELECT ?, line, account_id, -cad_minor, currency, -currency_minor
        FROM postings WHERE entry_id = ?
    """, (reverse, original))
    for prefix in ("fx:", "wallet-fx:"):
        db.execute("INSERT INTO entries SELECT ?, booked_on, kind, '' FROM entries WHERE id = ?",
                   (prefix + reverse, prefix + original))
        db.execute("""
            INSERT INTO postings SELECT ?, line, account_id, -cad_minor, currency, -currency_minor
            FROM postings WHERE entry_id = ?
        """, (prefix + reverse, prefix + original))


DELETABLE_KINDS = {
    "income", "expense", "refund", "transfer", "exchange", "give debt", "collect debt",
    "take on debt", "return debt", "convert to cad", "return to gross", "reconcile",
    "grossing", "budget", "reserve",
}


def delete_operation(ledger, data):
    entry, batch = data.get("entry"), data.get("batch")
    if bool(entry) == bool(batch):
        raise ValueError("Select an operation or a batch")
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if batch:
            targets = list(db.execute("SELECT entry_id FROM budget_batch_entries WHERE batch_id = ? ORDER BY position", (batch,)))
        else:
            if db.execute("SELECT 1 FROM budget_batch_entries WHERE entry_id = ?", (entry,)).fetchone():
                raise ExpenseConflict("Delete the whole budget batch")
            targets = [(entry,)]
        if not targets:
            raise ValueError("Operation unavailable")
        changed = False
        for (original,) in targets:
            row = db.execute("SELECT kind FROM entries WHERE id = ?", (original,)).fetchone()
            if not row or row[0] not in DELETABLE_KINDS or original.startswith("correction:"):
                raise ValueError("Operation cannot be deleted")
            reversal = db.execute("SELECT memo FROM entries WHERE id = ?", ("correction:" + original,)).fetchone()
            if reversal == ("",):
                continue
            if reversal:
                raise ExpenseConflict("Operation has already been corrected")
            if row[0] == "expense":
                refund = "refund:" + original
                if (db.execute("SELECT 1 FROM entries WHERE id = ?", (refund,)).fetchone()
                        and not db.execute("SELECT 1 FROM entries WHERE id = ?", ("correction:" + refund,)).fetchone()):
                    reverse_entry(db, refund, "", "refund")
            reverse_entry(db, original, "", row[0])
            changed = True
        if changed:
            replay_fx(db)


def purge_plan(db, data):
    """Expand a selection to complete chains of refunds, corrections and batch members."""
    entries = {key: (day, kind, memo) for key, day, kind, memo in db.execute(
        "SELECT id, booked_on, kind, memo FROM entries"
    )}
    batches = {}
    entry_batches = {}
    for batch, key in db.execute("SELECT batch_id, entry_id FROM budget_batch_entries"):
        batches.setdefault(batch, []).append(key)
        entry_batches[key] = batch

    targets = data["targets"]
    if not isinstance(targets, list) or not targets:
        raise ValueError("Select operations to delete")
    selected = set()
    for target in targets:
        if not isinstance(target, dict) or len(target) != 1:
            raise ValueError("Invalid deletion target")
        field, key = next(iter(target.items()))
        if not isinstance(key, str) or not key:
            raise ValueError("Invalid deletion target")
        if field == "batch" and key in batches:
            selected.update(batches[key])
        elif field == "entry" and key in entries and entries[key][1] in DELETABLE_KINDS:
            selected.add(key)
        else:
            raise ValueError("Operation cannot be permanently deleted")

    links = {}
    required = {}

    def connect(left, right):
        if right in entries:
            links.setdefault(left, []).append(right)
            links.setdefault(right, []).append(left)

    # The preview can traverse correction chains in both directions. The required
    # links only protect entries that would be left pointing at a deleted row.
    for key, (_, kind, memo) in entries.items():
        prefix, _, original = key.partition(":")
        if prefix == "correction":
            connect(key, original)
            connect(key, memo)
            for endpoint in (original, memo):
                if endpoint in entries:
                    required.setdefault(endpoint, set()).add(key)
        elif original in entries and (
            (kind == "refund" and prefix == "refund") or (kind == "realized fx" and prefix in {"fx", "wallet-fx"})
        ):
            links.setdefault(original, []).append(key)
            required.setdefault(original, set()).add(key)
            if kind == "realized fx":
                required.setdefault(key, set()).add(original)

    removed = set(selected)
    pending = list(selected)
    removed_batches = set()
    while pending:
        key = pending.pop()
        neighbors = links.get(key, [])
        batch = entry_batches.get(key)
        if batch and batch not in removed_batches:
            removed_batches.add(batch)
            neighbors = [*neighbors, *batches[batch]]
        for other in neighbors:
            if other not in removed:
                removed.add(other)
                pending.append(other)

    rows = [{"id": key, "booked_on": entries[key][0], "kind": entries[key][1],
             "memo": "" if key.startswith("correction:") else entries[key][2], "linked": key not in selected,
             "batch": entry_batches.get(key),
             "requires": sorted(required.get(key, set()) | (set(batches.get(entry_batches.get(key), ())) - {key})),
             "cad_minor": db.execute("""
                 SELECT COALESCE(SUM(cad_minor), 0) FROM postings WHERE entry_id = ? AND cad_minor > 0
             """, (key,)).fetchone()[0]}
            for key in sorted(removed, key=lambda key: (key not in selected, entries[key][0], key))]
    return {"entries": rows}


def purge_operation(ledger, data, backup, sign):
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        plan = purge_plan(db, data)
        if not hmac.compare_digest(sign(plan), data.get("token", "")):
            raise ExpenseConflict("The deletion plan has changed")
        selection = data.get("entries")
        if not isinstance(selection, list) or not selection or not all(isinstance(key, str) for key in selection):
            raise ValueError("Select entries to delete")
        chosen = set(selection)
        eligible = {row["id"]: row for row in plan["entries"]}
        if not chosen <= eligible.keys():
            raise ValueError("Invalid entry selection")
        if any(not chosen.issuperset(eligible[key]["requires"]) for key in chosen):
            raise ValueError("Selection would leave linked entries")
        # Use a separate read connection to snapshot the committed state while the
        # write transaction prevents another writer from changing the ledger.
        with TemporaryDirectory(prefix="budget-purge-", dir=backup.parent) as folder:
            snapshot = Path(folder) / "previous.sqlite3"
            with closing(ledger._connect()) as source, closing(sqlite3.connect(snapshot)) as destination:
                source.backup(destination)
            os.replace(snapshot, backup)
        batch_keys = [(batch,) for batch in {eligible[key]["batch"] for key in chosen} if batch is not None]
        db.executemany("DELETE FROM budget_batch_entries WHERE batch_id = ?", batch_keys)
        db.executemany("DELETE FROM budget_batches WHERE id = ?", batch_keys)
        keys = [(key,) for key in chosen]
        for table in ("entry_sources", "expense_fx", "movement_requests", "reconciliations", "postings"):
            db.executemany(f"DELETE FROM {table} WHERE entry_id = ?", keys)
        db.executemany("DELETE FROM entries WHERE id = ?", keys)
        replay_fx(db)
        return len(keys)


def refund_expense(ledger, original, booked_on):
    refund = "refund:" + original
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        base, _ = book_currency(db)
        entry = db.execute("SELECT kind, booked_on FROM entries WHERE id = ?", (original,)).fetchone()
        if (not entry or entry[0] != "expense" or booked_on.isoformat() < entry[1] or original.startswith("correction:")
                or db.execute("SELECT 1 FROM entries WHERE id = ?", ("correction:" + original,)).fetchone()):
            raise ValueError("Expense or refund date is invalid")
        prior = db.execute("SELECT booked_on FROM entries WHERE id = ?", (refund,)).fetchone()
        if prior:
            if db.execute("SELECT 1 FROM entries WHERE id = ?", ("correction:" + refund,)).fetchone():
                raise ExpenseConflict("The refund was deleted")
            if prior[0] != booked_on.isoformat():
                raise ExpenseConflict("This expense already has a refund")
            return refund
        db.execute("INSERT INTO entries VALUES (?, ?, 'refund', '')", (refund, booked_on.isoformat()))
        db.execute("""
            INSERT INTO postings
            SELECT ?, line, account_id, -cad_minor, currency, -currency_minor
            FROM postings WHERE entry_id = ?
        """, (refund, original))
        if db.execute("SELECT 1 FROM postings WHERE entry_id = ? AND currency <> ?", (refund, base)).fetchone():
            replay_fx(db)
    return refund


def return_to_gross(ledger, data):
    entry_id = "return-gross:" + str(UUID(data["request_id"]))
    booked_on = date.fromisoformat(data["booked_on"])
    account, amount = data["account"], data["cad_minor"]
    if type(amount) is not int or not 0 < amount <= 999_999_999_999 or booked_on > date.today():
        raise ValueError("Invalid return amount or date")
    day = booked_on.isoformat()
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("""
            SELECT e.booked_on, p.account_id, p.cad_minor FROM entries e
            JOIN postings p ON p.entry_id = e.id AND p.line = 2 WHERE e.id = ?
        """, (entry_id,)).fetchone()
        if prior:
            if prior != (day, account, amount):
                raise ExpenseConflict("Request ID already used")
            return entry_id
        available = db.execute("""
            SELECT -COALESCE(SUM(p.cad_minor), 0) FROM postings p JOIN entries e ON e.id = p.entry_id
            WHERE p.account_id = ? AND e.booked_on <= ?
        """, (account, day)).fetchone()[0]
        if amount > available:
            raise ExpenseConflict("Available category balance changed")
        ledger._insert_operation(db, Operation(entry_id, booked_on, "return to gross", "gross", account, amount))
    return entry_id


def record_reconciliation(ledger, data):
    key = str(UUID(data["request_id"]))
    account, currency = data["account"], data["currency"]
    booked_on = date.fromisoformat(data["booked_on"])
    actual, cad_delta = data["actual_minor"], data.get("cad_delta")
    if (currency not in currencies_of(ledger) or booked_on > date.today()
            or type(actual) is not int or abs(actual) > 999_999_999_999
            or (cad_delta is not None and (type(cad_delta) is not int or abs(cad_delta) > 999_999_999_999))):
        raise ValueError("Invalid reconciliation")
    day = booked_on.isoformat()
    with closing(ledger._connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        base, _ = book_currency(db)
        old = db.execute("""
            SELECT account, booked_on, currency, actual_minor, cad_delta, entry_id FROM reconciliations WHERE id = ?
        """, (key,)).fetchone()
        if old:
            if old[:4] != (account, day, currency, actual) or (cad_delta is not None and old[4] != cad_delta):
                raise ExpenseConflict("Request ID already used")
            return old[5]
        row = db.execute("SELECT kind FROM accounts WHERE id = ?", (account,)).fetchone()
        if not row or row[0] not in {"wallet", "receivable", "payable"} or (row[0] == "payable" and currency != base):
            raise ValueError("Invalid reconciliation account")
        kind = row[0]
        expected, fingerprint = reconciliation_state(db, account, kind, currency, day)
        if fingerprint != data["fingerprint"]:
            raise ExpenseConflict("Balance changed")
        delta = actual - expected
        if currency == base:
            cad_delta = delta
        elif delta and (cad_delta is None or (cad_delta > 0) != (delta > 0) or cad_delta == 0):
            raise ValueError("Foreign adjustment requires a book-currency value with the same sign")
        elif not delta:
            cad_delta = 0
        entry = None
        if delta:
            clearing = "system:balance-adjustments"
            entry = "reconcile:" + key
            db.execute("INSERT OR IGNORE INTO accounts VALUES (?, 'Balance adjustments', 'equity')", (clearing,))
            db.execute("INSERT INTO entries VALUES (?, ?, 'reconcile', '')", (entry, day))
            debit = -cad_delta if kind == "payable" else cad_delta
            db.executemany("INSERT INTO postings VALUES (?, ?, ?, ?, ?, ?)", (
                (entry, 1, account, debit, currency if kind != "payable" else None,
                 delta if kind != "payable" else None),
                (entry, 2, clearing, -debit, None, None),
            ))
            if currency != base:
                replay_fx(db)
            _, fingerprint = reconciliation_state(db, account, kind, currency, day)
        db.execute("INSERT INTO reconciliations VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (key, account, day, currency, actual, cad_delta, fingerprint, entry))
    return entry


JOURNAL_PAGE_SIZE = 25


def read_journal(ledger, focus_batch="", focus_entry="", query="", month="", page=1, account="", kind="", start="", end=""):
    with closing(ledger._connect()) as db:
        db.create_function("fold", 1, str.casefold)
        rows = db.execute("""
            WITH matches AS (
                SELECT e.id, e.booked_on, e.rowid AS seq, b.batch_id,
                       (e.id = ? OR COALESCE(b.batch_id = ?, 0)) AS focused
                FROM entries e LEFT JOIN budget_batch_entries b ON b.entry_id = e.id
                WHERE e.id = ? OR b.batch_id = ? OR (
                    (? = '' OR substr(e.booked_on, 1, 7) = ?) AND
                    (? = '' OR e.booked_on >= ?) AND (? = '' OR e.booked_on <= ?) AND
                    (? = '' OR e.kind = ?) AND
                    (? = '' OR EXISTS (SELECT 1 FROM postings ap WHERE ap.entry_id = e.id AND ap.account_id = ?)) AND
                    (? = '' OR instr(fold(e.kind || ' ' || e.memo || ' ' || e.id), ?) > 0 OR EXISTS (
                        SELECT 1 FROM postings p JOIN accounts a ON a.id = p.account_id
                        WHERE p.entry_id = e.id AND instr(fold(a.name), ?) > 0
                    ))
                )
            ), candidates AS (
                SELECT id AS entry_id, NULL AS batch_id, booked_on AS day, seq, focused
                FROM matches WHERE batch_id IS NULL
                UNION ALL
                SELECT NULL, m.batch_id, MAX(m.booked_on), (
                    SELECT MAX(e.rowid) FROM budget_batch_entries b JOIN entries e ON e.id = b.entry_id
                    WHERE b.batch_id = m.batch_id
                ), MAX(m.focused)
                FROM matches m WHERE m.batch_id IS NOT NULL GROUP BY m.batch_id
            ), recent AS (
                SELECT * FROM candidates ORDER BY focused DESC, day DESC, seq DESC LIMIT ? OFFSET ?
            ), members AS (
                SELECT entry_id, batch_id, focused, day, seq, 0 AS position FROM recent WHERE entry_id IS NOT NULL
                UNION ALL
                SELECT b.entry_id, r.batch_id, r.focused, r.day, r.seq, b.position
                FROM recent r JOIN budget_batch_entries b ON b.batch_id = r.batch_id
            )
            SELECT COALESCE('batch:' || m.batch_id, 'entry:' || e.id), e.id, e.booked_on, e.kind, e.memo, m.batch_id,
                   a.id, a.name, p.cad_minor, p.currency, p.currency_minor,
                   EXISTS(SELECT 1 FROM entries r WHERE r.id = 'refund:' || e.id),
                   (SELECT c.memo FROM entries c WHERE c.id = 'correction:' || e.id)
            FROM members m JOIN entries e ON e.id = m.entry_id
            JOIN postings p ON p.entry_id = e.id JOIN accounts a ON a.id = p.account_id
            ORDER BY m.focused DESC, m.day DESC, m.seq DESC, m.position, p.line
        """, (focus_entry, focus_batch, focus_entry, focus_batch, month, month, start, start, end, end,
              kind, kind, account, account, query.casefold(), query.casefold(), query.casefold(),
              JOURNAL_PAGE_SIZE + 1, (page - 1) * JOURNAL_PAGE_SIZE))
        groups = {}
        operations = {}
        for key, entry_id, day, kind, memo, batch_id, account, name, cad, currency, units, refunded, correction in rows:
            group = groups.setdefault(key, {"booked_on": day, "batch_id": batch_id, "operations": []})
            if entry_id not in operations:
                reversal = entry_id.startswith("correction:")
                operation = {"id": entry_id, "kind": kind, "memo": "" if reversal else memo, "reversal": reversal,
                             "replacement": memo if reversal else None, "corrected": bool(correction), "deleted": correction == "",
                             "deletable": kind in DELETABLE_KINDS and not reversal and correction is None,
                             "purgeable": kind in DELETABLE_KINDS,
                             "refunded": bool(refunded), "postings": []}
                operations[entry_id] = operation
                group["operations"].append(operation)
            operations[entry_id]["postings"].append({
                "account": account, "name": name, "cad_minor": cad,
                "currency": currency, "currency_minor": units,
            })
        return list(groups.values())


def budget_targets_on(db, day):
    return tuple(
        BudgetTarget(key, norm, kind) for key, norm, kind in db.execute("""
            SELECT a.id, COALESCE((SELECT h.norm FROM budget_norm_history h WHERE h.account = a.id
                       AND h.effective_on <= ? ORDER BY h.effective_on DESC LIMIT 1), t.norm, 0),
                   COALESCE(t.kind, 'budget')
            FROM accounts a LEFT JOIN budget_targets t ON t.account = a.id
            LEFT JOIN account_preferences pref ON pref.account = a.id
            WHERE a.kind = 'budget' AND COALESCE(pref.hidden, 0) = 0
            ORDER BY a.name, a.id
        """, (day.isoformat(),))
    )


def check_budget_targets(db, draft):
    current = set(budget_targets_on(db, draft.booked_on))
    expected = {line.target for line in draft.lines}
    if current != expected:
        raise BudgetChanged("Budget categories or targets have changed")


def spreadsheet_csv(ledger):
    raw = io.StringIO(newline="")
    ledger.export_csv(raw)
    raw.seek(0)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    for row in csv.reader(raw):
        for field in (0, 3, 5):  # Entry ID, memo and account ID are text.
            if row[field].lstrip().startswith(("=", "+", "-", "@")) or row[field].startswith(("\t", "\r", "\n")):
                row[field] = "'" + row[field]
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def handler_for(budget, demo=True, *, lan_address=None, password=None):
    initialize_settings(budget.ledger, demo=demo)
    secret = secrets.token_bytes(32)
    writes = Lock()
    previous_backup = Path(budget.ledger.path).resolve().with_suffix(".pre-restore.sqlite3")
    purge_backup = previous_backup.with_name(Path(budget.ledger.path).stem + ".pre-delete.sqlite3")
    reset_backup = previous_backup.with_name(Path(budget.ledger.path).stem + ".pre-reset.sqlite3")

    def restore(payload):
        nonlocal secret
        result = restore_uploaded(budget.ledger, payload, previous_backup)
        secret = secrets.token_bytes(32)
        return result

    def sign(payload):
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        return hmac.new(secret, raw, hashlib.sha256).hexdigest()

    class Handler(BaseHTTPRequestHandler):
        def authorize(self):
            port = self.server.server_port
            hosts = {f"{lan_address}:{port}"} if lan_address else {f"127.0.0.1:{port}", f"localhost:{port}"}
            if self.headers.get("Host") not in hosts:
                self.json(HTTPStatus.FORBIDDEN, {"error": "local_only"})
                return False
            if lan_address:
                expected = b"Basic " + base64.b64encode(("budget:" + password).encode())
                actual = self.headers.get("Authorization", "").encode("latin-1")
                if not hmac.compare_digest(actual, expected):
                    self.send_response(HTTPStatus.UNAUTHORIZED)
                    self.send_header("WWW-Authenticate", 'Basic realm="Budget LAN"')
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return False
            return True

        def respond(self, status, content, content_type, *, embeddable=False):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            ancestors = "'self'" if embeddable else "'none'"
            self.send_header("Content-Security-Policy", f"default-src 'self'; frame-ancestors {ancestors}")
            self.end_headers()
            self.wfile.write(content)

        def download(self, filename, content, content_type):
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def json(self, status, payload):
            self.respond(status, json.dumps(payload).encode(), "application/json")

        def do_GET(self):
            if not self.authorize():
                return
            url = urlsplit(self.path)
            if url.path in ASSETS:
                name, content_type = ASSETS[url.path]
                content = (WEB / name).read_bytes()
                embedded = url.path in {"/expense", "/movement", "/templates"} and parse_qs(url.query).get("panel") == ["1"]
                if name.endswith(".html"):
                    content = content.replace(b"<!-- APP_NAV -->", (WEB / "navigation.html").read_bytes())
                    with closing(budget.ledger._connect()) as db:
                        base, digits = book_currency(db)
                    body_class = ' class="operation-embedded"' if embedded else ""
                    body = f'<body{body_class} data-book-currency="{base}" data-book-digits="{digits}">'
                    content = content.replace(b"<body>", body.encode("ascii"), 1)
                self.respond(HTTPStatus.OK, content, content_type, embeddable=embedded)
            elif url.path == "/api/journal":
                params = parse_qs(url.query)
                batch = params.get("batch", [""])[0]
                entry = params.get("entry", [""])[0]
                query = params.get("q", [""])[0].strip()[:100]
                month = params.get("month", [""])[0]
                try:
                    page = int(params.get("page", ["1"])[0])
                    if not 1 <= page <= 100_000 or (month and date.fromisoformat(month + "-01").isoformat()[:7] != month):
                        raise ValueError("Invalid journal filters")
                    account = params.get("account", [""])[0][:200]
                    kind = params.get("kind", [""])[0][:40]
                    start, end = (params.get(key, [""])[0] for key in ("from", "to"))
                    if start:
                        start = date.fromisoformat(start).isoformat()
                    if end:
                        end = date.fromisoformat(end).isoformat()
                    if start and end and start > end:
                        raise ValueError("Invalid journal period")
                    groups = read_journal(budget.ledger, batch, entry, query, month, page, account, kind, start, end)
                except ValueError:
                    self.json(HTTPStatus.BAD_REQUEST, {"error": "invalid_filters"})
                else:
                    self.json(HTTPStatus.OK, {"groups": groups[:JOURNAL_PAGE_SIZE], "more": len(groups) > JOURNAL_PAGE_SIZE,
                                              "precision": currencies_of(budget.ledger),
                                              "pre_delete_backup": purge_backup.is_file()})
            elif url.path == "/api/expense/options":
                self.json(HTTPStatus.OK, expense_options(budget.ledger))
            elif url.path in {"/api/money", "/api/reports"}:
                params = parse_qs(url.query, keep_blank_values=True)
                try:
                    if url.path == "/api/money":
                        day = date.fromisoformat(params.get("date", [date.today().isoformat()])[0])
                        result = {"accounts": money_on(budget.ledger, day), "as_of": day.isoformat(),
                                  "precision": currencies_of(budget.ledger)}
                    else:
                        if "from" in params or "to" in params:
                            start = date.fromisoformat(params.get("from", [""])[0])
                            end = date.fromisoformat(params.get("to", [""])[0])
                            result = period_activity(budget.ledger, start, end)
                        else:
                            month = params.get("month", [date.today().isoformat()[:7]])[0]
                            result = monthly_activity(budget.ledger, month)
                except ValueError:
                    self.json(HTTPStatus.BAD_REQUEST, {"error": "invalid_date"})
                else:
                    self.json(HTTPStatus.OK, result)
            elif url.path == "/download/journal.csv":
                self.download("budget-journal.csv", spreadsheet_csv(budget.ledger), "text/csv; charset=utf-8")
            elif url.path == "/download/archive":
                self.download("budget-export.budget.json", export_archive(budget.ledger), "application/json; charset=utf-8")
            elif url.path in {"/download/pre-restore", "/download/pre-delete", "/download/pre-reset"}:
                label = url.path.rsplit("/", 1)[1]
                path = {"pre-restore": previous_backup, "pre-delete": purge_backup, "pre-reset": reset_backup}[label]
                try:
                    content = path.read_bytes()
                except FileNotFoundError:
                    self.json(HTTPStatus.NOT_FOUND, {"error": "backup_not_found"})
                else:
                    self.download(f"budget-{label}.sqlite3", content, "application/octet-stream")
            elif url.path == "/download/backup":
                with TemporaryDirectory() as folder:
                    path = Path(folder) / "backup.sqlite3"
                    with closing(budget.ledger._connect()) as source, closing(sqlite3.connect(path)) as target:
                        source.backup(target)
                    self.download("budget-backup.sqlite3", path.read_bytes(), "application/octet-stream")
            elif url.path == "/api/accounts":
                with closing(budget.ledger._connect()) as db:
                    digits = currency_digits(db)
                    unused = unused_currencies(db)
                    base, _ = book_currency(db)
                    book_currency_editable = not db.execute("SELECT 1 FROM entries LIMIT 1").fetchone()
                self.json(HTTPStatus.OK, {"accounts": account_settings(budget.ledger),
                                          "precision": digits, "unused_currencies": unused,
                                          "book_currency": base, "book_currency_editable": book_currency_editable,
                                          "pre_restore_backup": previous_backup.is_file(),
                                          "pre_reset_backup": reset_backup.is_file(),
                                          "currencies": {kind: default_currencies(kind, digits, base) for kind in ACCOUNT_TYPES}})
            elif url.path == "/api/templates":
                self.json(HTTPStatus.OK, {"templates": operation_templates(budget.ledger)})
            elif url.path == "/api/norms":
                suggestions = norm_suggestions(budget.ledger)
                self.json(HTTPStatus.OK, {"suggestions": suggestions})
            elif url.path == "/api/rate":
                params = parse_qs(url.query)
                try:
                    booked_on = date.fromisoformat(params.get("date", [""])[0])
                    with closing(budget.ledger._connect()) as db:
                        base, _ = book_currency(db)
                    quote = lookup_rate(params.get("currency", [""])[0], booked_on, base)
                except (ValueError, LookupError, URLError, TimeoutError, InvalidOperation):
                    self.json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "rate_unavailable"})
                else:
                    self.json(HTTPStatus.OK, quote)
            elif url.path == "/api/budget/overview":
                params = parse_qs(url.query, keep_blank_values=True)
                try:
                    selected = date.fromisoformat(params["date"][0]) if "date" in params else None
                    month = selected.isoformat()[:7] if selected else params.get("month", [date.today().isoformat()[:7]])[0]
                    overview = budget_overview(budget.ledger, month, selected=selected)
                except ValueError:
                    self.json(HTTPStatus.BAD_REQUEST, {"error": "invalid_month"})
                else:
                    self.json(HTTPStatus.OK, overview)
            elif url.path == "/api/budget/draft":
                try:
                    booked_on = date.fromisoformat(parse_qs(url.query).get("date", [date.today().isoformat()])[0])
                    accounts = account_settings(budget.ledger)
                    with closing(budget.ledger._connect()) as db:
                        targets = budget_targets_on(db, booked_on)
                    names = {row["id"]: row["name"] for row in accounts}
                    draft = budget.preview(booked_on, "gross", targets)
                    history = spending_history(budget.ledger, booked_on)
                except ValueError:
                    self.json(HTTPStatus.BAD_REQUEST, {"error": "invalid_date"})
                    return
                payload = {
                    "booked_on": draft.booked_on.isoformat(),
                    "gross": draft.gross,
                    "carried_gross": draft.carried_gross,
                    "income": draft.income,
                    "available": draft.available,
                    "lines": [
                        {**asdict(line), "suggested": line.suggested, "deficit": line.deficit, "name": names[line.target.account], "history": history.get(line.target.account, [])}
                        for line in draft.lines
                    ],
                }
                self.json(HTTPStatus.OK, {"draft": payload, "token": sign(payload)})
            else:
                self.json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def do_POST(self):
            if not self.authorize():
                return
            origin = self.headers.get("Origin")
            expected_origin = f"https://{lan_address}:{self.server.server_port}"
            if self.headers.get("Sec-Fetch-Site") == "cross-site" or (lan_address and origin and origin != expected_origin):
                self.json(HTTPStatus.FORBIDDEN, {"error": "local_only"})
                return
            if self.path == "/api/restore":
                self.restore_backup()
                return
            if self.path not in {"/api/budget/confirm", "/api/budget/return", "/api/reconcile",
                                 "/api/currencies", "/api/currencies/delete", "/api/journal/delete", "/api/journal/purge", "/api/journal/purge/preview",
                                 "/api/expense", "/api/accounts", "/api/accounts/update", "/api/refund", "/api/movement",
                                 "/api/templates", "/api/templates/delete", "/api/norms", "/api/accounts/delete",
                                 "/api/book-currency", "/api/data/reset"}:
                self.json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                return
            with writes:
                client_base = self.headers.get("X-Budget-Book-Currency")
                with closing(budget.ledger._connect()) as db:
                    base, _ = book_currency(db)
                if client_base not in {None, base}:
                    self.json(HTTPStatus.CONFLICT, {"error": "book_currency_changed"})
                    return
                self.post_json()

        def restore_backup(self):
            expected = ("https://" if lan_address else "http://") + self.headers["Host"]
            if self.headers.get("X-Budget-Restore") != "confirm" or self.headers.get("Origin") not in {None, expected}:
                self.json(HTTPStatus.FORBIDDEN, {"error": "confirmation_required"})
                return
            if self.headers.get_content_type() != "application/octet-stream":
                self.json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "invalid_request"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 64 * 1024 * 1024:
                    raise ValueError("Unsupported backup size")
                payload = self.rfile.read(size)
                if len(payload) != size:
                    raise ValueError("Incomplete backup")
                with writes:
                    counts = restore(payload)
            except (ValueError, TypeError, UnicodeError, sqlite3.DatabaseError, RecursionError):
                self.json(HTTPStatus.BAD_REQUEST, {"error": "invalid_backup"})
            except OSError:
                self.json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "restore_failed"})
            else:
                self.json(HTTPStatus.OK, {"entries": counts["entries"], "accounts": counts["accounts"]})

        def post_json(self):
            nonlocal secret
            if self.headers.get_content_type() != "application/json":
                self.json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "invalid_request"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                limit = 4 * 1024 * 1024 if self.path == "/api/journal/purge" else 16_384
                if not 0 < size <= limit:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(size))
                if self.path == "/api/book-currency":
                    change_book_currency(budget.ledger, data)
                    secret = secrets.token_bytes(32)
                    self.json(HTTPStatus.OK, {"saved": True})
                    return
                if self.path == "/api/data/reset":
                    expected = ("https://" if lan_address else "http://") + self.headers["Host"]
                    if self.headers.get("X-Budget-Reset") != "confirm" or self.headers.get("Origin") not in {None, expected}:
                        self.json(HTTPStatus.FORBIDDEN, {"error": "confirmation_required"})
                        return
                    try:
                        reset_budget(budget.ledger, data, reset_backup)
                    except (OSError, sqlite3.Error):
                        self.json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "reset_failed"})
                    else:
                        secret = secrets.token_bytes(32)
                        self.json(HTTPStatus.OK, {"reset": True})
                    return
                if self.path == "/api/currencies/delete":
                    delete_currency(budget.ledger, data["code"])
                    self.json(HTTPStatus.OK, {"deleted": True})
                    return
                if self.path == "/api/journal/delete":
                    delete_operation(budget.ledger, data)
                    self.json(HTTPStatus.OK, {"deleted": True})
                    return
                if self.path == "/api/journal/purge/preview":
                    with closing(budget.ledger._connect()) as db, db:
                        db.execute("BEGIN")
                        plan = purge_plan(db, data)
                    self.json(HTTPStatus.OK, {**plan, "token": sign(plan)})
                    return
                if self.path == "/api/journal/purge":
                    expected = ("https://" if lan_address else "http://") + self.headers["Host"]
                    if self.headers.get("X-Budget-Purge") != "confirm" or self.headers.get("Origin") not in {None, expected}:
                        self.json(HTTPStatus.FORBIDDEN, {"error": "confirmation_required"})
                        return
                    try:
                        count = purge_operation(budget.ledger, data, purge_backup, sign)
                    except (OSError, sqlite3.Error):
                        self.json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "purge_failed"})
                    else:
                        self.json(HTTPStatus.OK, {"deleted": count})
                    return
                if self.path == "/api/currencies":
                    self.json(HTTPStatus.CREATED, {"code": add_currency(budget.ledger, data)})
                    return
                if self.path in {"/api/templates", "/api/templates/delete"}:
                    key = save_operation_template(budget.ledger, data, delete=self.path.endswith("/delete"))
                    self.json(HTTPStatus.OK, {"id": key})
                    return
                if self.path == "/api/norms":
                    save_norm(budget.ledger, data)
                    self.json(HTTPStatus.OK, {"id": data["id"]})
                    return
                if self.path == "/api/reconcile":
                    self.json(HTTPStatus.OK, {"entry": record_reconciliation(budget.ledger, data)})
                    return
                if self.path == "/api/budget/return":
                    self.json(HTTPStatus.OK, {"entry": return_to_gross(budget.ledger, data)})
                    return
                if self.path == "/api/accounts/update":
                    update_account(budget.ledger, data)
                    self.json(HTTPStatus.OK, {"id": data["id"]})
                    return
                if self.path == "/api/accounts/delete":
                    delete_account(budget.ledger, data["id"])
                    self.json(HTTPStatus.OK, {"deleted": True})
                    return
                if self.path == "/api/accounts":
                    key = add_account(budget.ledger, data)
                    self.json(HTTPStatus.CREATED, {"id": key})
                    return
                if self.path == "/api/movement":
                    entry = save_movement(budget.ledger, data)
                    self.json(HTTPStatus.OK, {"entry": entry})
                    return
                if self.path == "/api/refund":
                    entry = refund_expense(budget.ledger, data["entry"], date.fromisoformat(data["booked_on"]))
                    self.json(HTTPStatus.OK, {"entry": entry})
                    return
                if self.path == "/api/expense":
                    entry = save_expense(budget.ledger, data)
                    self.json(HTTPStatus.OK, {"entry": entry})
                    return
                payload = data["draft"]
                if not hmac.compare_digest(sign(payload), data["token"]):
                    self.json(HTTPStatus.CONFLICT, {"error": "refresh_draft"})
                    return
                draft = BudgetDraft(
                    date.fromisoformat(payload["booked_on"]), payload["gross"], payload["carried_gross"],
                    tuple(tuple(item) for item in payload["income"]),
                    tuple(BudgetLine(BudgetTarget(**line["target"]), line["carried"]) for line in payload["lines"]),
                )
                ids = budget.confirm(str(UUID(data["batch_id"])), draft, data["allocations"],
                                     check_targets=check_budget_targets)
            except ExpenseConflict:
                self.json(HTTPStatus.CONFLICT, {"error": "expense_conflict"})
            except BudgetChanged:
                self.json(HTTPStatus.CONFLICT, {"error": "refresh_draft"})
            except (KeyError, ValueError, TypeError, AttributeError):
                self.json(HTTPStatus.BAD_REQUEST, {"error": "invalid_request"})
            else:
                self.json(HTTPStatus.OK, {"entries": ids, "batch_id": str(UUID(data["batch_id"]))})

    return Handler


class LanHTTPServer(ThreadingHTTPServer):
    def __init__(self, address, handler, context):
        self.context = context
        super().__init__(address, handler)

    def process_request_thread(self, request, client_address):
        request.settimeout(10)
        try:
            if request.recv(1, socket.MSG_PEEK) in {b"G", b"H"}:
                headers = b""
                while b"\r\n\r\n" not in headers and len(headers) < 8192:
                    chunk = request.recv(1024)
                    if not chunk:
                        break
                    headers += chunk
                if b"\r\n\r\n" in headers and headers.startswith((b"GET ", b"HEAD ")):
                    host, port = self.server_address
                    request.sendall(f"HTTP/1.1 307 Temporary Redirect\r\nLocation: https://{host}:{port}/\r\n"
                                    "Content-Length: 0\r\nConnection: close\r\n\r\n".encode("ascii"))
                request.close()
                return
            secured = self.context.wrap_socket(request, server_side=True)
        except OSError as error:
            print(f"Budget TLS {client_address[0]}: {error}", flush=True)
            request.close()
            return
        super().process_request_thread(secured, client_address)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--demo-db", type=Path, default=Path("budget-demo.sqlite3"))
    files.add_argument("--db", type=Path, help="Use a clean or existing ledger without demo entries")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--restore", type=Path, help="Restore a Budget JSON archive to a new --db file")
    parser.add_argument("--lan-address", type=ipaddress.IPv4Address, help="Bind to this private IPv4 address using HTTPS")
    parser.add_argument("--tls-cert", type=Path)
    parser.add_argument("--tls-key", type=Path)
    args = parser.parse_args()
    password = os.environ.get("BUDGET_LAN_PASSWORD")
    context = None
    if args.lan_address:
        if not any(args.lan_address in ipaddress.IPv4Network(network)
                   for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            parser.error("--lan-address requires a private IPv4 address")
        if not args.tls_cert or not args.tls_key or not password:
            parser.error("LAN access requires --tls-cert, --tls-key and BUDGET_LAN_PASSWORD")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.tls_cert, args.tls_key)
    elif args.tls_cert or args.tls_key:
        parser.error("TLS options require --lan-address")
    if args.restore is not None:
        if args.db is None:
            parser.error("--restore requires a new destination specified with --db")
        try:
            restore_archive(args.restore, args.db)
        except (ValueError, OSError, sqlite3.Error) as error:
            parser.exit(2, f"Restore failed: {error}\n")
    database = args.db or args.demo_db
    new_database = not database.exists()
    ledger = Ledger(database)
    if args.db is None:
        seed_demo(ledger)
    elif new_database:
        with closing(ledger._connect()) as db, db:
            db.execute("INSERT INTO accounts VALUES ('gross', 'Gross', 'gross')")
            db.execute("DELETE FROM currencies WHERE code <> 'CAD'")
    address = str(args.lan_address or "127.0.0.1")
    handler = handler_for(MonthlyBudget(ledger), demo=args.db is None,
                          lan_address=str(args.lan_address) if args.lan_address else None, password=password)
    listener = LanHTTPServer((address, args.port), handler, context) if context else ThreadingHTTPServer((address, args.port), handler)
    with listener as server:
        print(f"Budget: {'https' if context else 'http'}://{address}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
