"""Versioned, portable Budget archives. A restore always creates a new database."""

import argparse
import json
import os
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

from ledger import CURRENCIES, Ledger, book_currency
from monthly_budget import SCHEMA as BATCH_SCHEMA


FORMAT = "budget.archive"
VERSION = 5
AUXILIARY_SCHEMA = """
CREATE TABLE IF NOT EXISTS movement_requests (
    entry_id TEXT PRIMARY KEY NOT NULL REFERENCES entries(id),
    request TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS account_preferences (
    account TEXT PRIMARY KEY NOT NULL REFERENCES accounts(id),
    hidden INTEGER NOT NULL CHECK (hidden IN (0, 1)),
    currencies TEXT
) STRICT;
CREATE TABLE IF NOT EXISTS budget_targets (
    account TEXT PRIMARY KEY NOT NULL REFERENCES accounts(id),
    kind TEXT NOT NULL CHECK (kind IN ('budget', 'reserve')),
    norm INTEGER NOT NULL CHECK (norm >= 0)
) STRICT;
CREATE TABLE IF NOT EXISTS expense_fx (
    entry_id TEXT PRIMARY KEY NOT NULL REFERENCES entries(id),
    cad_per_unit TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS entry_sources (
    entry_id TEXT NOT NULL REFERENCES entries(id),
    source TEXT NOT NULL CHECK (length(trim(source)) > 0),
    row INTEGER NOT NULL CHECK (row >= 1),
    source_id TEXT,
    PRIMARY KEY (entry_id, source, row)
) STRICT;
CREATE TABLE IF NOT EXISTS reconciliations (
    id TEXT PRIMARY KEY NOT NULL,
    account TEXT NOT NULL REFERENCES accounts(id),
    booked_on TEXT NOT NULL,
    currency TEXT NOT NULL,
    actual_minor INTEGER NOT NULL,
    cad_delta INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    entry_id TEXT REFERENCES entries(id)
) STRICT;
CREATE TABLE IF NOT EXISTS recurring_expenses (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    account TEXT NOT NULL REFERENCES accounts(id),
    category TEXT NOT NULL REFERENCES accounts(id),
    cad_minor INTEGER NOT NULL CHECK(cad_minor > 0),
    day INTEGER NOT NULL CHECK(day BETWEEN 1 AND 31),
    active INTEGER NOT NULL CHECK(active IN (0, 1))
) STRICT;
CREATE TABLE IF NOT EXISTS recurring_foreign (
    template TEXT PRIMARY KEY NOT NULL REFERENCES recurring_expenses(id),
    currency TEXT NOT NULL REFERENCES currencies(code) CHECK(currency <> 'CAD'),
    amount_minor INTEGER NOT NULL CHECK(amount_minor > 0)
) STRICT;
CREATE TABLE IF NOT EXISTS budget_norm_history (
    account TEXT NOT NULL REFERENCES accounts(id),
    effective_on TEXT NOT NULL,
    norm INTEGER NOT NULL CHECK(norm >= 0),
    PRIMARY KEY(account, effective_on)
) STRICT;
CREATE TABLE IF NOT EXISTS operation_templates (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
    draft TEXT NOT NULL
) STRICT;
"""

# Columns in dependency order. Internal JSON strings are objects/arrays in the archive.
TABLES = {
    "currencies": {"code": str, "digits": int},
    "book_settings": {"id": int, "currency": str},
    "accounts": {"id": str, "name": str, "kind": str},
    "entries": {"id": str, "booked_on": str, "kind": str, "memo": str},
    "postings": {"entry_id": str, "line": int, "account_id": str, "cad_minor": int,
                 "currency": (str, type(None)), "currency_minor": (int, type(None))},
    "account_preferences": {"account": str, "hidden": bool, "currencies": (list, type(None))},
    "budget_targets": {"account": str, "kind": str, "norm": int},
    "budget_batches": {"id": str, "request": dict},
    "budget_batch_entries": {"batch_id": str, "position": int, "entry_id": str},
    "expense_fx": {"entry_id": str, "cad_per_unit": str},
    "movement_requests": {"entry_id": str, "request": dict},
    "entry_sources": {"entry_id": str, "source": str, "row": int, "source_id": (str, type(None))},
    "reconciliations": {"id": str, "account": str, "booked_on": str, "currency": str,
                        "actual_minor": int, "cad_delta": int, "fingerprint": str, "entry_id": (str, type(None))},
    "recurring_expenses": {"id": str, "name": str, "account": str, "category": str,
                           "cad_minor": int, "day": int, "active": bool},
    "recurring_foreign": {"template": str, "currency": str, "amount_minor": int},
    "budget_norm_history": {"account": str, "effective_on": str, "norm": int},
    "operation_templates": {"id": str, "name": str, "draft": dict},
}
JSON_FIELDS = {
    ("account_preferences", "currencies"), ("budget_batches", "request"),
    ("movement_requests", "request"), ("operation_templates", "draft"),
}
ORDER = {
    "entries": "rowid",
    "postings": "entry_id, line", "budget_batch_entries": "batch_id, position",
    "budget_norm_history": "account, effective_on",
    "entry_sources": "entry_id, source, row",
}


def export_archive(ledger: Ledger) -> bytes:
    with closing(ledger._connect()) as db:
        db.execute("BEGIN")
        tables = read_tables(db)
    return (json.dumps({"format": FORMAT, "version": VERSION, "data": tables},
                       ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def read_tables(db, *, allow_old_backup=False):
    tables = {}
    actual = {name for (name,) in db.execute("""
        SELECT name FROM sqlite_schema WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
    """)}
    missing = TABLES.keys() - actual
    if actual - TABLES.keys() or (missing and (not allow_old_backup or missing - {"book_settings", "operation_templates"})):
        raise ValueError("Database schema does not match the archive version")
    for table, columns in TABLES.items():
        if table not in actual:
            tables[table] = [{"id": 1, "currency": "CAD"}] if table == "book_settings" else []
            continue
        order = ORDER.get(table, next(iter(columns)))
        rows = db.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY {order}")
        tables[table] = [
            {
                col: json.loads(value) if (table, col) in JSON_FIELDS and value is not None
                else bool(value) if columns[col] is bool else value
                for col, value in zip(columns, row)
            }
            for row in rows
        ]
    return tables


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def invalid_number(_):
    raise ValueError("Non-finite JSON number")


def load_archive(path: Path):
    with path.open(encoding="utf-8-sig") as stream:
        archive = json.load(stream, object_pairs_hook=unique_object, parse_constant=invalid_number)
    if not isinstance(archive, dict) or archive.keys() != {"format", "version", "data"}:
        raise ValueError("Expected a Budget archive")
    if archive["format"] != FORMAT or type(archive["version"]) is not int or not 1 <= archive["version"] <= VERSION:
        raise ValueError("Unsupported Budget archive format or version")
    data = archive["data"]
    if archive["version"] < 5 and isinstance(data, dict):
        data.setdefault("book_settings", [{"id": 1, "currency": "CAD"}])
    if archive["version"] < 4 and isinstance(data, dict):
        data.setdefault("operation_templates", [])
    if archive["version"] in {1, 2} and isinstance(data, dict) and "recurring_foreign" not in data:
        data["recurring_foreign"] = []
    added = {"reconciliations", "recurring_expenses", "budget_norm_history", "currencies"}
    if archive["version"] == 1 and isinstance(data, dict) and data.keys() == TABLES.keys() - added:
        data.update({table: [] for table in added})
        data["currencies"] = [{"code": code, "digits": 2} for code in sorted(CURRENCIES)]
    if not isinstance(data, dict) or data.keys() != TABLES.keys():
        raise ValueError("Archive has missing or unknown collections")
    return data


def validate_row(table, row):
    columns = TABLES[table]
    if not isinstance(row, dict) or row.keys() != columns.keys():
        raise ValueError("Missing or unknown fields")
    for key, expected in columns.items():
        types = expected if isinstance(expected, tuple) else (expected,)
        value = row[key]
        if type(value) not in types:
            raise ValueError(f"Invalid type for {key}")
        if type(value) is int and not -(2**63) <= value < 2**63:
            raise ValueError(f"Integer outside the supported range: {key}")
    if table == "entries":
        if not row["id"].strip() or not row["kind"].strip():
            raise ValueError("Entry ID and operation kind are required")
        if date.fromisoformat(row["booked_on"]).isoformat() != row["booked_on"]:
            raise ValueError("Expected date in YYYY-MM-DD format")
    elif table == "postings" and row["line"] < 1:
        raise ValueError("Posting line must be positive")
    elif table == "budget_batch_entries" and row["position"] < 1:
        raise ValueError("Batch position must be positive")
    elif table == "account_preferences" and row["currencies"] is not None:
        codes = row["currencies"]
        if any(type(code) is not str for code in codes) or len(set(codes)) != len(codes):
            raise ValueError("Currencies must be unique supported codes")
    elif table == "expense_fx":
        try:
            rate = Decimal(row["cad_per_unit"])
            if not rate.is_finite() or rate <= 0:
                raise ValueError("Exchange rate must be positive")
        except InvalidOperation as error:
            raise ValueError("Invalid exchange rate") from error
    elif table == "reconciliations":
        if date.fromisoformat(row["booked_on"]).isoformat() != row["booked_on"]:
            raise ValueError("Invalid reconciliation date or currency")
    elif table == "budget_norm_history":
        if date.fromisoformat(row["effective_on"]).isoformat() != row["effective_on"]:
            raise ValueError("Invalid effective date for monthly target")
    return tuple(json.dumps(row[key], sort_keys=True, allow_nan=False)
                 if (table, key) in JSON_FIELDS and row[key] is not None else row[key] for key in columns)


def populate(ledger: Ledger, data):
    with closing(ledger._connect()) as db, db:
        db.executescript(BATCH_SCHEMA + AUXILIARY_SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM book_settings")
        db.execute("DELETE FROM currencies")
        for table, columns in TABLES.items():
            rows = data[table]
            if not isinstance(rows, list):
                raise ValueError(f"{table} must be an array")
            sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})"
            for index, row in enumerate(rows, 1):
                try:
                    db.execute(sql, validate_row(table, row))
                except (ValueError, sqlite3.IntegrityError) as error:
                    raise ValueError(f"{table} item {index}: {error}") from error
        codes = {code for (code,) in db.execute("SELECT code FROM currencies")}
        if book_currency(db) is None:
            raise ValueError("Missing book currency")
        if any(set(json.loads(value)) - codes for (value,) in db.execute(
            "SELECT currencies FROM account_preferences WHERE currencies IS NOT NULL"
        )) or db.execute("SELECT currency FROM reconciliations EXCEPT SELECT code FROM currencies").fetchone():
            raise ValueError("Unknown currency in settings or reconciliation")
        bad = db.execute("""
            SELECT e.id FROM entries e LEFT JOIN postings p ON p.entry_id = e.id
            GROUP BY e.id HAVING COUNT(p.line) < 2 OR SUM(p.cad_minor) <> 0
              OR MIN(p.line) <> 1 OR MAX(p.line) <> COUNT(p.line)
        """).fetchone()
        if bad:
            raise ValueError(f"Unbalanced, missing or misnumbered postings for entry {bad[0]}")
        bad_batch = db.execute("""
            SELECT b.id FROM budget_batches b LEFT JOIN budget_batch_entries p ON b.id = p.batch_id
            LEFT JOIN entries e ON e.id = p.entry_id GROUP BY b.id
            HAVING COUNT(p.position) = 0 OR MIN(p.position) <> 1 OR MAX(p.position) <> COUNT(p.position)
                OR SUM(e.kind NOT IN ('grossing', 'budget', 'reserve')) > 0
                OR COUNT(DISTINCT e.booked_on) <> 1
        """).fetchone()
        if bad_batch:
            raise ValueError(f"Invalid distribution batch {bad_batch[0]}")


def restore_archive(source: Path, destination: Path | None = None):
    if destination is not None and os.path.lexists(destination):
        raise FileExistsError(f"Destination already exists: {destination}")
    data = load_archive(source)
    parent = destination.parent if destination is not None else None
    with TemporaryDirectory(prefix="budget-restore-", dir=parent) as folder:
        staged = Path(folder) / "validated.sqlite3"
        populate(Ledger(staged), data)
        if destination is not None:
            # A same-volume link publishes the complete, closed database without replacing an existing file.
            os.link(staged, destination)
    return {table: len(rows) for table, rows in data.items()}


def restore_uploaded(ledger: Ledger, payload: bytes, previous: Path):
    """Validate into a clean database before replacing live data in a SQLite transaction."""
    with TemporaryDirectory(prefix="budget-upload-", dir=previous.parent) as directory:
        folder = Path(directory)
        upload = folder / "upload"
        upload.write_bytes(payload)
        staged = Ledger(folder / "validated.sqlite3")
        if payload.startswith(b"SQLite format 3\0"):
            with closing(sqlite3.connect(upload.as_uri() + "?mode=ro", uri=True)) as source:
                source.execute("PRAGMA trusted_schema = OFF")
                if source.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise ValueError("Invalid SQLite backup")
                data = read_tables(source, allow_old_backup=True)
        else:
            data = load_archive(upload)
        populate(staged, data)
        snapshot = folder / "previous.sqlite3"
        with closing(ledger._connect()) as live, closing(sqlite3.connect(snapshot)) as backup:
            live.backup(backup)
        os.replace(snapshot, previous)
        with closing(staged._connect()) as source, closing(ledger._connect()) as target:
            source.backup(target)
        return {key: len(rows) for key, rows in data.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("source", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        counts = restore_archive(args.source, getattr(args, "destination", None))
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(2, f"Archive rejected: {error}\n")
    print(f"Validated {counts['accounts']} accounts, {counts['entries']} entries and {counts['postings']} postings.")


if __name__ == "__main__":
    main()
