import sqlite3
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from ledger import Ledger, Operation
from monthly_budget import BudgetChanged, BudgetTarget, MonthlyBudget


class MonthlyBudgetTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledger = Ledger(Path(folder.name) / "test.sqlite3")
        self.day = date(2026, 12, 10)
        for account, kind in (
            ("cash", "wallet"), ("salary", "income"), ("gross", "gross"),
            ("food", "budget"), ("reserve", "budget"),
        ):
            self.ledger.add_account(account, account, kind)
        self.ledger.post(Operation("income", self.day, "income", "salary", "cash", 100_000, "CAD", 100_000))
        self.budget = MonthlyBudget(self.ledger)
        self.targets = (BudgetTarget("food", 80_000), BudgetTarget("reserve", 20_000, "reserve"))

    def preview(self):
        return self.budget.preview(self.day, "gross", self.targets)

    def test_reserve_suggestion_is_monthly_contribution(self):
        self.ledger.post(Operation("collection", self.day, "grossing", "gross", "salary", 30_000))
        self.ledger.post(Operation("allocation", self.day, "reserve", "reserve", "gross", 30_000))
        reserve = self.preview().lines[1]
        self.assertEqual((reserve.carried, reserve.suggested), (30_000, 20_000))

        self.ledger.post(Operation("reserve-spend", self.day, "expense", "cash", "reserve", 35_000, "CAD", 35_000))
        reserve = self.preview().lines[1]
        self.assertEqual((reserve.carried, reserve.suggested), (-5000, 20_000))

    def test_tops_up_and_confirms_once(self):
        self.ledger.post(Operation("old-collection", self.day, "grossing", "gross", "salary", 10_000))
        self.ledger.post(Operation("old-allocation", self.day, "budget", "food", "gross", 10_000))
        self.ledger.post(Operation("food-spend", self.day, "expense", "cash", "food", 15_000, "CAD", 15_000))
        draft = self.preview()
        self.assertEqual(draft.available, 90_000)
        self.assertEqual(draft.lines[0].deficit, 5000)
        self.assertEqual(draft.lines[0].suggested, 85_000)

        with self.assertRaisesRegex(ValueError, "Gross must be zero"):
            self.budget.confirm("dec", draft, {"food": 85_000, "reserve": 20_000})
        allocations = {"food": 85_000, "reserve": 5000}
        ids = self.budget.confirm("dec", draft, allocations)
        self.assertEqual(len(ids), 3)
        self.assertEqual(self.budget.confirm("dec", draft, allocations), ids)
        self.assertEqual(self.ledger.balances(), {
            "cash": 85_000, "salary": 0, "gross": 0, "food": -80_000, "reserve": -5000,
        })
        self.assertEqual(self.preview().available, 0)

    def test_changed_and_partial_batches_are_rejected(self):
        draft = self.preview()
        allocations = {"food": 80_000, "reserve": 20_000}
        self.ledger.post(Operation("expense", self.day, "expense", "cash", "food", 1000, "CAD", 1000))
        with self.assertRaises(BudgetChanged):
            self.budget.confirm("dec", draft, allocations)

        self.ledger.post(Operation("monthly:dec:2", self.day, "expense",
                                   "cash", "food", 1000, "CAD", 1000))
        before = self.ledger.balances()
        with self.assertRaises(sqlite3.IntegrityError):
            self.budget.confirm("dec", self.preview(), allocations)
        self.assertEqual(self.ledger.balances(), before)
        with self.assertRaises(sqlite3.IntegrityError):
            self.budget.confirm("dec", self.preview(), allocations)
