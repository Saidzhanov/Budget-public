import csv
import io
import sqlite3
import tempfile
import unittest
from datetime import date
from contextlib import closing
from pathlib import Path

from ledger import Ledger, Operation


class LedgerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledger = Ledger(Path(folder.name) / "test.sqlite3")
        for account in ("wallet", "income", "gross", "budget"):
            self.ledger.add_account(account, account.title(), account)

    def operation(self, key, kind, sender, recipient, amount, currency=None, units=None):
        return Operation(key, date(2026, 12, 1), kind, sender, recipient, amount, currency, units)

    def test_income_to_expense(self):
        ledger = self.ledger
        ledger.post(self.operation("1", "income", "income", "wallet", 100_000, "CAD", 100_000))
        self.assertEqual(ledger.balances(), {
            "wallet": 100_000, "income": -100_000, "gross": 0, "budget": 0,
        })
        ledger.post(self.operation("2", "grossing", "gross", "income", 100_000))
        self.assertEqual(ledger.balances()["gross"], -100_000)
        ledger.post(self.operation("3", "budget", "budget", "gross", 80_000))
        self.assertEqual(ledger.balances()["gross"], -20_000)
        self.assertEqual(ledger.balances()["budget"], -80_000)
        self.assertEqual(ledger.wallet_balances(), {("wallet", "CAD"): 100_000})
        ledger.post(self.operation("4", "expense", "wallet", "budget", 6_000, "CAD", 6_000))
        self.assertEqual(ledger.balances(), {
            "wallet": 94_000, "income": 0, "gross": -20_000, "budget": -74_000,
        })
        self.assertEqual(ledger.wallet_balances(), {("wallet", "CAD"): 94_000})

        output = io.StringIO()
        ledger.export_csv(output)
        lines = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual(len(lines), 8)
        for key in ("1", "2", "3", "4"):
            self.assertEqual(sum(int(row["cad_minor"]) for row in lines if row["entry_id"] == key), 0)

    def test_debt_and_reserve_postings(self):
        ledger = self.ledger
        ledger.add_account("loan", "Loan", "receivable")
        ledger.add_account("card", "Card", "payable")
        ledger.post(self.operation("1", "give debt", "wallet", "loan", 13_500, "USD", 10_000))
        ledger.post(self.operation("2", "collect debt", "loan", "wallet", 5_400, "USD", 4_000))
        self.assertEqual(ledger.wallet_balances(), {("loan", "USD"): 6000, ("wallet", "USD"): -6000})
        ledger.post(self.operation("3", "expense", "card", "budget", 2000))
        ledger.post(self.operation("4", "return debt", "wallet", "card", 2000, "CAD", 2000))
        ledger.post(self.operation("5", "reserve", "budget", "gross", 5000))
        self.assertEqual(ledger.balances()["card"], 0)
        self.assertEqual(ledger.balances()["budget"], -3000)
        self.assertEqual(ledger.wallet_balances()["wallet", "CAD"], -2000)

    def test_conversion_and_reversal_move_the_correct_currency(self):
        ledger = self.ledger
        ledger.add_account("cash", "Cash", "wallet")
        ledger.post(self.operation("1", "income", "income", "wallet", 10_000, "RUB", 570_000))
        ledger.post(Operation("2", date(2026, 12, 1), "convert to cad",
                              "wallet", "cash", 4000, "RUB", 230_000))
        self.assertEqual(ledger.wallet_balances(), {("wallet", "RUB"): 340_000, ("cash", "CAD"): 4000})
        ledger.post(Operation("3", date(2026, 12, 1), "expense",
                              "cash", "budget", 500, "CAD", 500, reversal=True))
        self.assertEqual(ledger.wallet_balances()["cash", "CAD"], 4500)
        self.assertEqual(ledger.balances()["budget"], -500)

    def test_close_receivable_fx_after_full_collection(self):
        ledger = self.ledger
        ledger.add_account("loan", "Loan", "receivable")
        ledger.post(self.operation("give", "give debt", "wallet", "loan", 10000, "EUR", 1200))
        ledger.post(self.operation("partial", "collect debt", "loan", "wallet", 900, "EUR", 600))
        with closing(ledger._connect()) as db, db:
            self.assertIsNone(ledger.close_receivable_fx(db, "loan", "partial", date(2026, 12, 1)))
        ledger.post(self.operation("final", "collect debt", "loan", "wallet", 900, "EUR", 600))
        with closing(ledger._connect()) as db, db:
            self.assertEqual(ledger.close_receivable_fx(db, "loan", "final", date(2026, 12, 1)), "fx:final")
            self.assertIsNone(ledger.close_receivable_fx(db, "loan", "final", date(2026, 12, 1)))
        self.assertEqual(ledger.balances()["loan"], 0)
        self.assertEqual(ledger.balances()["system:realized-fx"], 8200)
        self.assertEqual(ledger.wallet_balances()[("loan", "EUR")], 0)

    def test_rejected_operations_leave_ledger_unchanged(self):
        operation = self.operation("1", "income", "income", "wallet", 13_500, "USD", 10_000)
        self.ledger.post(operation)
        with self.assertRaises(sqlite3.IntegrityError):
            self.ledger.post(operation)
        with self.assertRaises(ValueError):
            self.ledger.post(self.operation("2", "expense", "wallet", "gross", 100, "USD", 100))
        self.assertEqual(self.ledger.balances()["wallet"], 13_500)
        self.assertEqual(self.ledger.wallet_balances(), {("wallet", "USD"): 10_000})


if __name__ == "__main__":
    unittest.main()
