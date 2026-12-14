"""SQLite ledger. Positive book-currency amounts are debits, negative are credits."""

import csv
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date


ACCOUNTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('wallet', 'income', 'gross', 'budget', 'receivable', 'payable', 'fx', 'equity')),
    CHECK (length(trim(id)) > 0 AND length(trim(name)) > 0)
) STRICT;

"""

POSTINGS_SCHEMA = """
CREATE TABLE IF NOT EXISTS postings (
    entry_id TEXT NOT NULL REFERENCES entries(id),
    line INTEGER NOT NULL,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    cad_minor INTEGER NOT NULL,
    currency TEXT REFERENCES currencies(code),
    currency_minor INTEGER,
    CHECK ((currency IS NULL) = (currency_minor IS NULL)),
    PRIMARY KEY (entry_id, line)
) STRICT;
"""

SCHEMA = ACCOUNTS_SCHEMA + """
CREATE TABLE IF NOT EXISTS currencies (
    code TEXT PRIMARY KEY NOT NULL CHECK(length(code) = 3 AND code NOT GLOB '*[^A-Z]*'),
    digits INTEGER NOT NULL CHECK(digits BETWEEN 0 AND 6),
    CHECK(code <> 'CAD' OR digits = 2)
) STRICT;

CREATE TABLE IF NOT EXISTS book_settings (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    currency TEXT NOT NULL REFERENCES currencies(code)
) STRICT;

CREATE TABLE IF NOT EXISTS entries (
    id TEXT PRIMARY KEY NOT NULL,
    booked_on TEXT NOT NULL,
    kind TEXT NOT NULL,
    memo TEXT NOT NULL
) STRICT;
""" + POSTINGS_SCHEMA

ACCOUNT_KINDS_BY_GROUP = {
    "Accounts with money": "wallet",
    "Accounts receivable": "receivable",
    "Accounts payable": "payable",
    "Income Items": "income",
    "Gross": "gross",
    "Expense items": "budget",
    "Reserve": "budget",
}

CURRENCIES = {"CAD", "USD", "EUR", "GEL", "RUB"}
CURRENCY_ACCOUNT_KINDS = {"wallet", "receivable"}


def book_currency(db):
    return db.execute("""
        SELECT s.currency, c.digits FROM book_settings s JOIN currencies c ON s.currency = c.code WHERE s.id = 1
    """).fetchone()

ROUTES = {
    "income": ("income", "wallet"),
    "grossing": ("gross", "income"),
    "budget": ("budget", "gross"),
    "expense": ("wallet", "budget"),
    "reserve": ("budget", "gross"),
    "return to gross": ("gross", "budget"),
    "give debt": ("wallet", "receivable"),
    "collect debt": ("receivable", "wallet"),
    "take on debt": ("payable", "budget"),
    "return debt": ("wallet", "payable"),
    "convert to cad": ("wallet", "wallet"),
    "transfer": ("wallet", "wallet"),
    "exchange": ("wallet", "wallet"),
}


@dataclass(frozen=True)
class Operation:
    id: str
    booked_on: date
    kind: str
    sender: str
    recipient: str
    cad_minor: int
    currency: str | None = None
    currency_minor: int | None = None
    memo: str = ""
    reversal: bool = False
    received_currency: str | None = None
    received_minor: int | None = None


class Ledger:
    def __init__(self, path):
        self.path = path
        with closing(self._connect()) as db:
            db.executescript(SCHEMA)
            with db:
                if book_currency(db) is None:
                    db.executemany("INSERT OR IGNORE INTO currencies VALUES (?, 2)", ((code,) for code in sorted(CURRENCIES)))
                    db.execute("INSERT INTO book_settings VALUES (1, 'CAD')")
            self._upgrade_schema(db)

    @staticmethod
    def _upgrade_schema(db):
        # SQLite requires rebuilding the table to change its CHECK constraint.
        db.execute("PRAGMA foreign_keys = OFF")
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                schemas = dict(db.execute("SELECT name, sql FROM sqlite_schema WHERE name IN ('accounts', 'postings')"))
                for name, marker, schema in (("accounts", "'equity'", ACCOUNTS_SCHEMA),
                                              ("postings", "REFERENCES currencies", POSTINGS_SCHEMA)):
                    if marker in schemas[name]:
                        continue
                    db.execute(schema.replace(name + " (", name + "_new (", 1))
                    db.execute(f"INSERT INTO {name}_new SELECT * FROM {name}")
                    db.execute(f"DROP TABLE {name}")
                    db.execute(f"ALTER TABLE {name}_new RENAME TO {name}")
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise sqlite3.IntegrityError("Account schema upgrade broke a foreign key")
        finally:
            db.execute("PRAGMA foreign_keys = ON")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def add_account(self, account_id, name, kind):
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO accounts VALUES (?, ?, ?)", (account_id, name, kind))

    def post(self, operation: Operation):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._insert_operation(db, operation)

    @staticmethod
    def _insert_operation(db, operation: Operation, splits=()):
        base, _ = book_currency(db)
        route = ROUTES.get(operation.kind)
        if route is None:
            raise ValueError("Unsupported operation type")
        if type(operation.booked_on) is not date or not operation.id.strip():
            raise ValueError("A calendar date and operation ID are required")
        if type(operation.cad_minor) is not int or operation.cad_minor <= 0:
            raise ValueError("Book amount must be a positive integer in minor units")

        if operation.kind == "expense" and operation.currency is None:
            route = ("payable", "budget")
        if operation.kind == "take on debt" and operation.currency is not None:
            route = ("payable", "wallet")
        if operation.kind == "transfer" and operation.sender == operation.recipient:
            raise ValueError("Transfer requires different accounts")
        exchange = operation.kind == "exchange"
        if exchange:
            if not db.execute("SELECT 1 FROM currencies WHERE code = ?", (operation.received_currency,)).fetchone() or operation.received_currency == operation.currency:
                raise ValueError("Exchange requires different currencies")
            if type(operation.received_minor) is not int or operation.received_minor <= 0:
                raise ValueError("Exchange requires a positive received amount")
            if operation.received_currency == base and operation.received_minor != operation.cad_minor:
                raise ValueError("Received base currency must equal the book value")
        elif operation.received_currency is not None or operation.received_minor is not None:
            raise ValueError("Received amount is only used for exchanges")
        to_cad = operation.kind == "convert to cad"
        if to_cad and operation.currency == base:
            raise ValueError("Conversion to the base currency requires foreign currency")
        if CURRENCY_ACCOUNT_KINDS.intersection(route):
            if not db.execute("SELECT 1 FROM currencies WHERE code = ?", (operation.currency,)).fetchone():
                raise ValueError("A supported wallet currency is required")
            if type(operation.currency_minor) is not int or operation.currency_minor <= 0:
                raise ValueError("Wallet amount must be a positive integer in minor units")
            if operation.currency == base and operation.currency_minor != operation.cad_minor:
                raise ValueError("Base currency wallet amount must equal the book value")
        elif operation.currency is not None or operation.currency_minor is not None:
            raise ValueError("This operation cannot change wallet currency balances")

        direction = -1 if operation.reversal else 1
        cad_minor = direction * operation.cad_minor
        currency_minor = direction * operation.currency_minor if operation.currency_minor is not None else None
        sender_currency = operation.currency if route[0] in CURRENCY_ACCOUNT_KINDS else None
        recipient_currency = base if to_cad else operation.currency if route[1] in CURRENCY_ACCOUNT_KINDS else None
        recipient_units = cad_minor if to_cad else currency_minor if recipient_currency else None
        if exchange and operation.received_minor is not None:
            recipient_currency = operation.received_currency
            recipient_units = direction * operation.received_minor
        lines = [
            (operation.id, 1, operation.sender, -cad_minor,
             sender_currency, -currency_minor if sender_currency and currency_minor is not None else None),
            (operation.id, 2, operation.recipient, cad_minor,
             recipient_currency, recipient_units),
        ]

        accounts = dict(db.execute(
            "SELECT id, kind FROM accounts WHERE id IN (?, ?)",
            (operation.sender, operation.recipient),
        ))
        if (accounts.get(operation.sender), accounts.get(operation.recipient)) != route:
            raise ValueError("Sender and recipient do not match the operation type")
        if splits:
            if operation.kind != "expense" or any(type(value) is not int or value <= 0 for _, value in splits):
                raise ValueError("Expense splits must be positive integers in book minor units")
            if len({account for account, _ in splits}) != len(splits) or sum(value for _, value in splits) != operation.cad_minor:
                raise ValueError("Expense splits must have distinct categories and add up to the total")
            if any(db.execute("SELECT kind FROM accounts WHERE id = ?", (account,)).fetchone() != ("budget",)
                   for account, _ in splits):
                raise ValueError("Invalid split expense category")
            lines[1:] = [(operation.id, line, account, direction * value, None, None)
                         for line, (account, value) in enumerate(splits, 2)]
        db.execute("INSERT INTO entries VALUES (?, ?, ?, ?)", (
            operation.id, operation.booked_on.isoformat(), operation.kind, operation.memo,
        ))
        db.executemany("INSERT INTO postings VALUES (?, ?, ?, ?, ?, ?)", lines)

    @staticmethod
    def close_receivable_fx(db, account: str, collection_id: str, booked_on: date):
        """Clear a closed receivable's book value without changing currency units."""
        if db.execute("SELECT kind FROM accounts WHERE id = ?", (account,)).fetchone() != ("receivable",):
            raise ValueError("Expected a receivable account")
        if not db.execute("""
            SELECT 1 FROM entries e JOIN postings p ON p.entry_id = e.id
            WHERE e.id = ? AND e.kind = 'collect debt' AND p.account_id = ?
              AND e.booked_on = ? AND p.currency_minor < 0
        """, (collection_id, account, booked_on.isoformat())).fetchone():
            raise ValueError("Expected a collection reducing the receivable")
        # A later posting can reopen the account. Leave historical corrections for reconciliation.
        if db.execute("""
            SELECT 1 FROM entries e JOIN postings p ON p.entry_id = e.id
            WHERE p.account_id = ? AND (e.booked_on, e.rowid) > (
                SELECT booked_on, rowid FROM entries WHERE id = ?
            )
        """, (account, collection_id)).fetchone():
            return None
        totals = list(db.execute("""
            SELECT currency, SUM(cad_minor), SUM(currency_minor)
            FROM postings WHERE account_id = ? GROUP BY currency
        """, (account,)))
        if any(units for _, _, units in totals):
            return None
        residual = sum(cad for _, cad, _ in totals)
        if not residual:
            return None
        fx_account = "system:realized-fx"
        db.execute("INSERT OR IGNORE INTO accounts VALUES (?, ?, 'fx')", (fx_account, "Realized exchange differences"))
        entry_id = "fx:" + collection_id
        db.execute("INSERT INTO entries VALUES (?, ?, 'realized fx', '')", (entry_id, booked_on.isoformat()))
        db.executemany("INSERT INTO postings VALUES (?, ?, ?, ?, NULL, NULL)", (
            (entry_id, 1, account, -residual), (entry_id, 2, fx_account, residual),
        ))
        return entry_id

    def post_opening(
        self, entry_id: str, booked_on: date, cad: dict[str, int],
        units: dict[tuple[str, str], int],
    ):
        """Initialize an empty ledger with balanced book and independent currency amounts."""
        if not entry_id.strip() or type(booked_on) is not date:
            raise ValueError("An opening entry ID and calendar date are required")
        if any(type(value) is not int for value in (*cad.values(), *units.values())):
            raise ValueError("Opening balances must be integers in minor units")
        if sum(cad.values()) != 0:
            raise ValueError("Opening book balances must sum to zero")

        amounts: list[tuple[str, int, str | None, int | None]] = [(account, value, None, None) for account, value in cad.items() if value]
        amounts.extend(
            (account, 0, currency, value)
            for (account, currency), value in units.items() if value
        )
        if not amounts:
            raise ValueError("Opening balances are empty")

        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            codes = {code for (code,) in db.execute("SELECT code FROM currencies")}
            if any(currency not in codes for _, currency in units):
                raise ValueError("Unsupported opening currency")
            if db.execute("SELECT 1 FROM entries LIMIT 1").fetchone():
                raise ValueError("Opening balances require an empty ledger")
            db.execute("INSERT INTO entries VALUES (?, ?, ?, ?)", (
                entry_id, booked_on.isoformat(), "opening", "Opening balances",
            ))
            db.executemany("INSERT INTO postings VALUES (?, ?, ?, ?, ?, ?)", (
                (entry_id, line, *amount) for line, amount in enumerate(amounts, 1)
            ))

    def balances(self):
        with closing(self._connect()) as db:
            return dict(db.execute("""
                SELECT a.id, COALESCE(SUM(p.cad_minor), 0)
                FROM accounts a LEFT JOIN postings p ON a.id = p.account_id
                GROUP BY a.id ORDER BY a.id
            """))

    def wallet_balances(self):
        with closing(self._connect()) as db:
            return {(account, currency): amount for account, currency, amount in db.execute("""
                SELECT account_id, currency, SUM(currency_minor)
                FROM postings WHERE currency IS NOT NULL
                GROUP BY account_id, currency ORDER BY account_id, currency
            """)}

    def export_csv(self, stream):
        writer = csv.writer(stream)
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            base, _ = book_currency(db)
            writer.writerow([
                "entry_id", "booked_on", "kind", "memo", "line", "account_id",
                base.lower() + "_minor", "currency", "currency_minor",
            ])
            writer.writerows(db.execute("""
                SELECT e.id, e.booked_on, e.kind, e.memo, p.line, p.account_id,
                       p.cad_minor, p.currency, p.currency_minor
                FROM entries e JOIN postings p ON e.id = p.entry_id
                ORDER BY e.booked_on, e.id, p.line
            """))
