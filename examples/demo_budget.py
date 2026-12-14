"""Build the fictional ledger shipped in Budget-server.zip."""

import argparse
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from app import initialize_settings
from ledger import Ledger, Operation
from monthly_budget import MonthlyBudget


def create_demo(destination: Path, today: date) -> None:
    if destination.exists():
        raise FileExistsError(f"Demo destination already exists: {destination}")
    with TemporaryDirectory(dir=destination.parent) as folder:
        staged = Path(folder) / destination.name
        ledger = Ledger(staged)
        MonthlyBudget(ledger)
        initialize_settings(ledger, demo=False)
        with closing(ledger._connect()) as db, db:
            db.execute("DELETE FROM currencies WHERE code NOT IN ('CAD', 'EUR')")
            db.executemany("INSERT INTO accounts VALUES (?, ?, ?)", (
                ("gross", "Demo · Allocation clearing", "gross"),
                ("pocket", "Demo · Paper Kite wallet", "wallet"),
                ("bank", "Demo · Lantern Bank", "wallet"),
                ("income", "Demo · Moonbeam Studio income", "income"),
                ("food", "Demo · Orchard basket", "budget"),
                ("hobbies", "Demo · Model railway", "budget"),
                ("reserve", "Demo · Lighthouse reserve", "budget"),
            ))
            db.executemany("INSERT INTO budget_targets VALUES (?, ?, ?)", (
                ("food", "budget", 34000), ("hobbies", "budget", 22000), ("reserve", "reserve", 44000),
            ))
        newest = today.year * 12 + today.month - 1
        for index in range(6):
            year, month = divmod(newest - 5 + index, 12)
            booked = date(year, month + 1, min(today.day, 10))
            key = booked.isoformat()[:7]
            for kind, sender, recipient, amount, currency, units, note in (
                ("income", "income", "bank", 100000, "CAD", 100000, "Moonbeam Studio fictional invoice"),
                ("grossing", "gross", "income", 100000, None, None, "Collect the fictional studio income"),
                ("budget", "food", "gross", 34000, None, None, "Orchard basket monthly allowance"),
                ("budget", "hobbies", "gross", 22000, None, None, "Model railway monthly allowance"),
                ("reserve", "reserve", "gross", 44000, None, None, "Lighthouse reserve contribution"),
                ("transfer", "bank", "pocket", 25000, "CAD", 25000, "Fund the Paper Kite wallet"),
                ("expense", "pocket", "food", 12600 + 900 * index, "CAD", 12600 + 900 * index, "Fictional orchard market purchase"),
                ("expense", "bank", "hobbies", 5200 + 300 * index, "CAD", 5200 + 300 * index, "Fictional model railway supplies"),
            ):
                entry = f"demo:{key}:{kind}:{sender}:{recipient}"
                ledger.post(Operation(entry, booked, kind, sender, recipient, amount,
                                      currency, units, f"Demo · {note}"))
        ledger.post(Operation("demo:exchange", today, "exchange", "bank", "pocket", 16000,
                              "CAD", 16000, "Demo · Fictional currency exchange",
                              received_currency="EUR", received_minor=10000))
        staged.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    create_demo(args.destination, args.as_of)
