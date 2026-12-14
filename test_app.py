import json
import threading
import unittest
from contextlib import closing
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from app import handler_for, seed_demo
from budget_archive import export_archive, restore_archive
from ledger import Ledger
from monthly_budget import MonthlyBudget


class AppTest(unittest.TestCase):
    def test_budget_exact_date_includes_month_to_date_income_and_current_balances(self):
        for day, cents in (("2005-01-15", 500), ("2005-01-16", 800)):
            self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": day, "kind": "income",
                                      "account": "cash", "category": "salary", "currency": "CAD",
                                      "amount_minor": cents, "cad_minor": cents})
        data = self.api("/api/budget/overview?date=2005-01-15")
        self.assertEqual(data["as_of"], "2005-01-15")
        self.assertEqual(data["income"], [{"id": "salary", "name": "Salary", "received": 500}])
        self.assertEqual(self.api("/api/budget/overview?month=2005-01")["income"][0]["received"], 1300)
        self.assertEqual(next(row for row in data["current"] if row["id"] == "groceries")["available"], 10000)

    def test_gross_cannot_be_edited(self):
        with self.assertRaises(HTTPError) as error:
            self.api("/api/accounts/update", {"id": "gross", "name": "Renamed Gross",
                                              "hidden": False, "currencies": []})
        self.assertEqual(error.exception.code, 400)
        gross = next(account for account in self.api("/api/accounts")["accounts"] if account["id"] == "gross")
        self.assertEqual(gross["name"], "Gross")

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        ledger = Ledger(self.folder / "test.sqlite3")
        seed_demo(ledger)

        class QuietHandler(handler_for(MonthlyBudget(ledger))):
            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.base = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def stop():
            server.shutdown()
            thread.join()
            server.server_close()

        self.addCleanup(stop)

    def raw(self, path, payload=None, headers=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.base + path, data=data, headers={"Content-Type": "application/json", **(headers or {})})
        with urlopen(request, timeout=3) as response:
            return response.read()

    def api(self, path, payload=None):
        return json.loads(self.raw(path, payload))

    def test_reset_and_book_currency_use_new_precision(self):
        new_currency = {"code": "JPY", "digits": 0}
        with self.assertRaises(HTTPError) as error:
            self.api("/api/book-currency", new_currency)
        self.assertEqual(error.exception.code, 409)
        with self.assertRaises(HTTPError) as error:
            self.api("/api/data/reset", new_currency)
        self.assertEqual(error.exception.code, 403)
        self.raw("/api/data/reset", new_currency, {"X-Budget-Reset": "confirm"})
        self.assertTrue(self.raw("/download/pre-reset").startswith(b"SQLite format 3"))
        settings = self.api("/api/accounts")
        self.assertEqual(settings["precision"], {"JPY": 0})
        self.assertEqual(settings["book_currency"], "JPY")
        self.assertEqual([row["id"] for row in settings["accounts"]], ["gross"])
        self.assertEqual(self.api("/api/journal")["groups"], [])
        self.api("/api/book-currency", {"code": "KWD", "digits": 3})
        self.assertEqual(self.api("/api/accounts")["precision"], {"KWD": 3})
        self.api("/api/currencies", new_currency)
        wallet = self.api("/api/accounts", {"name": "Cash", "kind": "wallet"})["id"]
        category = self.api("/api/accounts", {"name": "Food", "kind": "budget", "norm": 1500})["id"]
        self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": date.today().isoformat(),
                                  "account": wallet, "category": category, "currency": "JPY",
                                  "amount_minor": 1000, "rate": "0.002"})
        self.assertEqual(self.api("/api/reports")["expenses"], {"Food": 2000})
        self.assertIn(b"kwd_minor", self.raw("/download/journal.csv").splitlines()[0])
        archived = self.api("/download/archive")["data"]
        self.assertEqual(archived["book_settings"], [{"id": 1, "currency": "KWD"}])
        export = self.folder / "new-currency.budget.json"
        export.write_bytes(self.raw("/download/archive"))
        restored = self.folder / "new-currency.sqlite3"
        restore_archive(export, restored)
        self.assertEqual(json.loads(export_archive(Ledger(restored)))["data"], archived)
        with self.assertRaises(HTTPError) as error:
            self.api("/api/book-currency", new_currency)
        self.assertEqual(error.exception.code, 409)

    def test_journal_pages_have_25_groups_and_keep_focus_and_filters(self):
        for _ in range(27):
            self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": date.today().isoformat(),
                                      "account": "cash", "category": "groceries", "currency": "CAD",
                                      "amount_minor": 100, "cad_minor": 100, "memo": "Page test"})
        items = [self.api(f"/api/journal?kind=expense&q=Page+test&page={page}") for page in (1, 2)]
        self.assertEqual([(len(item["groups"]), item["more"]) for item in items], [(25, True), (2, False)])
        ids = [group["operations"][0]["id"] for item in items for group in item["groups"]]
        self.assertEqual(len(set(ids)), 27)
        focused = self.api("/api/journal?" + urlencode({"kind": "income", "entry": ids[-1]}))
        self.assertEqual(focused["groups"][0]["operations"][0]["id"], ids[-1])

    def test_restore_rejects_invalid_backup_and_recovers_previous_sqlite(self):
        def upload(payload):
            request = Request(self.base + "/api/restore", data=payload, headers={
                "Content-Type": "application/octet-stream", "X-Budget-Restore": "confirm",
            })
            with urlopen(request, timeout=5) as response:
                return json.load(response)

        original = self.raw("/download/archive")
        with self.assertRaises(HTTPError) as error:
            upload(b"not a backup")
        self.assertEqual(error.exception.code, 400)
        self.assertEqual(self.raw("/download/archive"), original)
        payload = {"name": "Before restore", "kind": "wallet"}
        account = self.api("/api/accounts", payload)["id"]
        self.assertGreater(upload(original)["entries"], 0)
        self.assertEqual(self.raw("/download/archive"), original)
        previous = self.raw("/download/pre-restore")
        upload(previous)
        self.assertIn(account, {row["id"] for row in self.api("/api/accounts")["accounts"]})

    def test_budget_purchase_reports_and_archive(self):
        draft = self.api("/api/budget/draft")
        request = {
            **draft, "batch_id": str(uuid4()),
            "allocations": {row["target"]["account"]: row["suggested"] for row in draft["draft"]["lines"]},
        }
        batch = self.api("/api/budget/confirm", request)
        self.assertEqual(self.api("/api/budget/confirm", request), batch)
        purchase = {
            "request_id": str(uuid4()), "booked_on": date.today().isoformat(), "account": "cash",
            "category": "groceries", "currency": "CAD", "amount_minor": 6000,
            "cad_minor": 6000, "memo": "Paper towels",
        }
        entry = self.api("/api/expense", purchase)
        self.assertEqual(self.api("/api/expense", purchase), entry)

        filters = urlencode({"q": "PAPER", "account": "cash", "kind": "expense", "month": purchase["booked_on"][:7]})
        journal = self.api("/api/journal?" + filters)
        self.assertEqual(len(journal["groups"]), 1)
        self.assertEqual(journal["groups"][0]["operations"][0]["id"], entry["entry"])
        report = self.api("/api/reports")
        self.assertEqual(report["expenses"], {"Groceries": 6000})
        self.assertEqual(len(report["timeline"]), 6)
        latest = report["timeline"][-1]
        self.assertEqual(latest["month"], purchase["booked_on"][:7])
        self.assertEqual((latest["income"], latest["expenses"], latest["allocated"], latest["money"]),
                         (140000, 6000, 140000, 134000))
        overview = self.api("/api/budget/overview")
        food = next(item for item in overview["categories"] if item["id"] == "groceries")
        self.assertEqual((food["allocated"], food["spent"], food["available"]), (80000, 6000, 74000))
        wallet = next(row for row in self.api("/api/money")["accounts"] if row["id"] == "cash")
        self.assertEqual(wallet["units"], {"CAD": 134000})

        source = self.folder / "web-export.budget.json"
        source.write_bytes(self.raw("/download/archive"))
        restored = self.folder / "restored.sqlite3"
        restore_archive(source, restored)
        self.assertEqual(export_archive(Ledger(restored)), source.read_bytes())

    def test_shell_and_budget_history(self):
        for path in ("/", "/money", "/journal", "/reports", "/settings", "/budget/prepare", "/expense", "/movement"):
            with self.subTest(path=path):
                self.assertIn(b'class="app-navigation"', self.raw(path))
        self.assertIn(b'class="app-navigation"', self.raw("/money"))
        self.assertIn(b'id="report-from"', self.raw("/reports"))
        self.assertIn(b'id="budget-categories"', self.raw("/"))
        self.assertNotIn(b'id="confirm"', self.raw("/"))
        self.assertIn(b'id="confirm"', self.raw("/budget/prepare"))
        self.assertIn(b'class="operation-embedded"', self.raw("/expense?panel=1"))
        overview = self.api("/api/budget/overview")
        food = next(item for item in overview["categories"] if item["id"] == "groceries")
        self.assertEqual((food["allocated"], food["spent"], food["available"]), (10000, 0, 10000))
        for line in self.api("/api/budget/draft")["draft"]["lines"]:
            self.assertEqual(len(line["history"]), 3)

    def test_reports_and_journal_share_inclusive_dates(self):
        ids = []
        for day, amount in (("2001-01-14", 100), ("2001-01-15", 200),
                            ("2001-03-04", 300), ("2001-03-05", 400)):
            result = self.api("/api/expense", {
                "request_id": str(uuid4()), "booked_on": day, "account": "cash", "category": "groceries",
                "currency": "CAD", "amount_minor": amount, "cad_minor": amount,
            })
            ids.append(result["entry"])
        query = "?from=2001-01-15&to=2001-03-04"
        report = self.api("/api/reports" + query)
        self.assertEqual(report["expenses"], {"Groceries": 500})
        self.assertEqual(
            [(row["from"], row["to"], row["expenses"], row["money"]) for row in report["timeline"]],
            [("2001-01-15", "2001-01-31", 200, -300), ("2001-02-01", "2001-02-28", 0, -300),
             ("2001-03-01", "2001-03-04", 300, -600)],
        )
        groups = self.api("/api/journal" + query)["groups"]
        self.assertEqual([group["operations"][0]["id"] for group in groups], [ids[2], ids[1]])
        for invalid in ("?from=&to=", "?from=2001-01-15", "?from=2001-03-04&to=2001-01-15"):
            with self.subTest(query=invalid), self.assertRaises(HTTPError) as error:
                self.api("/api/reports" + invalid)
            self.assertEqual(error.exception.code, 400)

    def test_receivable_currency_preferences_and_hidden_history(self):
        receivable = self.api("/api/accounts", {"kind": "receivable", "name": "Loan", "currencies": ["EUR"]})["id"]
        payload = {"kind": "give debt", "sender": "cash", "recipient": receivable,
                   "booked_on": date.today().isoformat(), "request_id": str(uuid4()),
                   "currency": "USD", "amount_minor": 1200, "cad_minor": 1800}
        with self.assertRaises(HTTPError) as rejected:
            self.api("/api/movement", payload)
        self.assertEqual(rejected.exception.code, 400)
        payload["currency"] = "EUR"
        entry = self.api("/api/movement", payload)
        self.api("/api/accounts/update", {"id": receivable, "name": "Old loan", "currencies": [], "hidden": True})
        self.assertEqual(self.api("/api/movement", payload), entry)
        account = next(a for a in self.api("/api/money")["accounts"] if a["id"] == receivable)
        self.assertEqual((account["name"], account["hidden"], account["units"]), ("Old loan", True, {"EUR": 1200}))

    def test_return_to_gross_changes_allocations_and_is_idempotent(self):
        payload = {"request_id": str(uuid4()), "account": "groceries",
                   "cad_minor": 2500, "booked_on": date.today().isoformat()}
        entry = self.api("/api/budget/return", payload)
        self.assertEqual(self.api("/api/budget/return", payload), entry)
        category = next(row for row in self.api("/api/budget/overview")["categories"] if row["id"] == "groceries")
        self.assertEqual((category["available"], category["allocated"], category["spent"]), (7500, 7500, 0))
        self.assertEqual(self.api("/api/budget/draft")["draft"]["available"], 132500)
        with self.assertRaises(HTTPError) as error:
            self.api("/api/budget/return", {**payload, "request_id": str(uuid4()), "cad_minor": 7501})
        self.assertEqual(error.exception.code, 409)

    def test_reconciliation_adjusts_balance_and_detects_backdated_change(self):
        today = date.today().isoformat()

        def check():
            wallet = next(account for account in self.api("/api/money")["accounts"] if account["id"] == "cash")
            return wallet["reconciliation"]["CAD"]

        payload = {"request_id": str(uuid4()), "account": "cash", "currency": "CAD", "booked_on": today,
                   "actual_minor": 139500, "fingerprint": check()["fingerprint"]}
        entry = self.api("/api/reconcile", payload)
        self.assertEqual(self.api("/api/reconcile", payload), entry)
        self.assertEqual((check()["amount"], check()["status"]), (139500, "matched"))
        operation = self.api("/api/journal?" + urlencode(entry))["groups"][0]["operations"][0]
        self.assertEqual([row["cad_minor"] for row in operation["postings"]], [-500, 500])
        self.assertEqual(self.api("/api/reports")["expenses"], {})
        self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": today, "account": "cash",
                                  "category": "groceries", "currency": "CAD", "amount_minor": 100, "cad_minor": 100})
        self.assertEqual((check()["amount"], check()["status"]), (139400, "outdated"))
        with self.assertRaises(HTTPError) as error:
            self.api("/api/reconcile", {**payload, "request_id": str(uuid4())})
        self.assertEqual(error.exception.code, 409)
        source = self.folder / "reconciled.budget.json"
        source.write_bytes(self.raw("/download/archive"))
        restored = self.folder / "reconciled.sqlite3"
        restore_archive(source, restored)
        self.assertEqual(export_archive(Ledger(restored)), source.read_bytes())

    def test_correction_keeps_original_and_reversal_and_replaces_totals(self):
        today = date.today().isoformat()
        payload = {"request_id": str(uuid4()), "booked_on": today, "account": "cash",
                   "category": "groceries", "currency": "CAD", "amount_minor": 600, "cad_minor": 600}
        original = self.api("/api/expense", payload)["entry"]
        correction = {**payload, "request_id": str(uuid4()), "corrects": original,
                      "category": "household", "amount_minor": 750, "cad_minor": 750}
        result = self.api("/api/expense", correction)
        self.assertEqual(self.api("/api/expense", correction), result)
        groups = self.api("/api/journal?" + urlencode({"kind": "expense"}))["groups"]
        operations = {operation["id"]: operation for group in groups for operation in group["operations"]}
        self.assertTrue(operations[original]["corrected"])
        self.assertEqual(operations["correction:" + original]["replacement"], result["entry"])
        self.assertEqual(self.api("/api/reports")["expenses"], {"Groceries": 0, "Household": 750})

    def test_legacy_template_can_be_edited_without_posting(self):
        template = str(uuid4())
        ledger = Ledger(self.folder / "test.sqlite3")
        with closing(ledger._connect()) as db, db:
            db.execute("INSERT INTO recurring_expenses VALUES (?, 'Internet', 'cash', 'household', 6500, 31, 1)", (template,))
        original = self.api("/api/templates")["templates"][0]
        self.assertEqual(original["id"], template)
        self.assertEqual(original["draft"]["amount_minor"], 6500)
        self.assertNotIn("booked_on", original["draft"])
        journal = self.api("/api/journal")
        updated = {**original, "name": "Home internet", "editing": True}
        self.api("/api/templates", updated)
        self.assertEqual(self.api("/api/templates")["templates"], [{key: updated[key] for key in original}])
        self.assertEqual(self.api("/api/journal"), journal)

    def test_wallet_closure_books_fx_separately_and_correction_reverses_it(self):
        today = date.today().isoformat()
        receipt = {"request_id": str(uuid4()), "booked_on": today, "account": "cash",
                   "category": "salary", "kind": "income", "currency": "EUR", "amount_minor": 1200, "cad_minor": 1500}
        self.api("/api/expense", receipt)
        expense = {**receipt, "request_id": str(uuid4()), "kind": "expense", "category": "groceries", "cad_minor": 1800}
        entry = self.api("/api/expense", expense)["entry"]
        report = self.api("/api/reports")
        self.assertEqual((report["expenses"]["Groceries"], report["realized_fx"]), (1800, 300))
        self.api("/api/expense", {**expense, "request_id": str(uuid4()), "corrects": entry,
                                  "amount_minor": 600, "cad_minor": 900})
        report = self.api("/api/reports")
        self.assertEqual((report["expenses"]["Groceries"], report["realized_fx"]), (900, 0))

    def test_custom_currency_precision_survives_archive_and_movement_correction(self):
        today = date.today().isoformat()
        self.assertEqual(self.api("/api/currencies", {"code": "JPY", "digits": 0}), {"code": "JPY"})
        self.api("/api/accounts/update", {"id": "cash", "name": "Wallet", "hidden": False, "currencies": ["CAD", "JPY"]})
        other = self.api("/api/accounts", {"kind": "wallet", "name": "Travel wallet", "currencies": ["JPY"]})["id"]
        self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": today, "account": "cash", "category": "salary",
                                  "kind": "income", "currency": "JPY", "amount_minor": 1000, "rate": "0.009"})
        payload = {"request_id": str(uuid4()), "booked_on": today, "sender": "cash", "recipient": other,
                   "kind": "transfer", "currency": "JPY", "amount_minor": 200, "cad_minor": 180}
        entry = self.api("/api/movement", payload)["entry"]
        correction = {**payload, "request_id": str(uuid4()), "corrects": entry, "amount_minor": 300, "cad_minor": 270}
        corrected = self.api("/api/movement", correction)
        self.assertEqual(self.api("/api/movement", correction), corrected)
        money = self.api("/api/money")
        self.assertEqual(money["precision"]["JPY"], 0)
        wallet = next(row for row in money["accounts"] if row["id"] == other)
        self.assertEqual((wallet["units"], wallet["booked_cad"]), ({"JPY": 300}, 270))
        self.assertEqual(self.api("/api/reports")["income"]["Salary"], 140900)
        source = self.folder / "custom.budget.json"
        source.write_bytes(self.raw("/download/archive"))
        restored = self.folder / "custom.sqlite3"
        restore_archive(source, restored)
        self.assertEqual(export_archive(Ledger(restored)), source.read_bytes())

    def test_foreign_transfer_carries_average_cost_and_only_closes_accrued_fx(self):
        today = date.today().isoformat()
        target = self.api("/api/accounts", {"kind": "wallet", "name": "Second wallet"})["id"]
        base = {"booked_on": today, "account": "cash", "currency": "EUR"}
        for cad_minor in (1000, 2000):
            self.api("/api/expense", {**base, "request_id": str(uuid4()), "kind": "income",
                                      "category": "salary", "amount_minor": 1000, "cad_minor": cad_minor})
        self.api("/api/expense", {**base, "request_id": str(uuid4()), "category": "groceries",
                                  "amount_minor": 1000, "cad_minor": 1750})
        self.api("/api/movement", {"request_id": str(uuid4()), "booked_on": today, "sender": "cash",
                                    "recipient": target, "kind": "transfer", "currency": "EUR",
                                    "amount_minor": 1000, "cad_minor": 1800})
        wallets = {row["id"]: row for row in self.api("/api/money")["accounts"]}
        self.assertEqual((wallets[target]["booked_cad"], wallets[target]["units"]), (1500, {"EUR": 1000}))
        self.assertEqual(wallets["cash"]["booked_cad"], 140000)
        self.assertEqual(self.api("/api/reports")["realized_fx"], 250)

    def test_budget_norm_change_preserves_previous_value(self):
        previous = (date.today() - timedelta(days=1)).isoformat()
        self.api("/api/accounts/update", {"id": "groceries", "name": "Groceries",
                                           "hidden": False, "currencies": [], "norm": 100000})
        for path, norm in (("/api/budget/draft?date=" + previous, 80000), ("/api/budget/draft", 100000)):
            draft = self.api(path)["draft"]
            grocery = next(line for line in draft["lines"] if line["target"]["account"] == "groceries")
            self.assertEqual(grocery["target"]["monthly_norm"], norm)

    def test_backdated_correction_reprices_dependent_transfer_and_fx(self):
        target = self.api("/api/accounts", {"kind": "wallet", "name": "Travel wallet"})["id"]
        income = {"request_id": str(uuid4()), "booked_on": "2005-01-10", "account": "cash",
                  "category": "salary", "kind": "income", "currency": "EUR", "amount_minor": 1000, "cad_minor": 1000}
        original = self.api("/api/expense", income)["entry"]
        transfer = self.api("/api/movement", {"request_id": str(uuid4()), "booked_on": "2005-01-11",
                            "sender": "cash", "recipient": target, "kind": "transfer", "currency": "EUR",
                            "amount_minor": 1000, "cad_minor": 1900})["entry"]
        self.api("/api/expense", {**income, "request_id": str(uuid4()), "booked_on": "2005-01-12",
                                  "kind": "expense", "account": target, "category": "groceries", "cad_minor": 1400})
        report = "/api/reports?month=2005-01"
        self.assertEqual(self.api(report)["realized_fx"], 400)

        self.api("/api/expense", {**income, "request_id": str(uuid4()), "corrects": original, "cad_minor": 1200})
        self.assertEqual(self.api(report)["realized_fx"], 200)
        transfer_entry = self.api("/api/journal?" + urlencode({"entry": transfer}))["groups"][0]["operations"][0]
        self.assertEqual([row["cad_minor"] for row in transfer_entry["postings"]], [-1200, 1200])
        self.api("/api/expense", {**income, "request_id": str(uuid4()), "booked_on": "2005-01-11",
                                  "account": target})
        self.assertEqual(self.api(report)["realized_fx"], 0)

    def test_foreign_template_preserves_currency_amount_and_cad_estimate(self):
        self.api("/api/currencies", {"code": "JPY", "digits": 0})
        self.api("/api/accounts/update", {"id": "cash", "name": "Wallet", "hidden": False, "currencies": ["CAD", "JPY"]})
        draft = {"kind": "expense", "account": "cash", "category": "household", "currency": "JPY",
                 "amount_minor": 1000, "cad_minor": 950, "memo": ""}
        self.api("/api/templates", {"id": str(uuid4()), "name": "Japanese subscription", "draft": draft})
        self.assertEqual(self.api("/api/templates")["templates"][0]["draft"], draft)
        payload = {**draft, "request_id": str(uuid4()), "booked_on": "2005-01-15", "rate": "0.0091"}
        payload.pop("cad_minor")
        result = self.api("/api/expense", payload)
        self.assertEqual(self.api("/api/expense", payload), result)
        self.assertEqual(self.api("/api/reports?month=2005-01")["expenses"], {"Household": 910})

    def test_delete_unused_currency_keeps_currencies_with_transaction_history(self):
        for code in ("JPY", "CHF"):
            self.api("/api/currencies", {"code": code, "digits": 2})
        self.api("/api/accounts/update", {"id": "cash", "name": "Wallet", "hidden": False,
                                           "currencies": ["CAD", "JPY", "CHF"]})
        self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": date.today().isoformat(),
                                  "account": "cash", "kind": "income", "category": "salary",
                                  "currency": "CHF", "amount_minor": 100, "cad_minor": 160})
        unused = self.api("/api/accounts")["unused_currencies"]
        self.assertIn("JPY", unused)
        self.assertNotIn("CHF", unused)
        self.api("/api/currencies/delete", {"code": "JPY"})
        settings = self.api("/api/accounts")
        self.assertNotIn("JPY", settings["precision"])
        self.assertEqual(next(row for row in settings["accounts"] if row["id"] == "cash")["currencies"], ["CAD", "CHF"])
        for code in ("CAD", "CHF"):
            with self.subTest(code=code), self.assertRaises(HTTPError) as error:
                self.api("/api/currencies/delete", {"code": code})
            self.assertEqual(error.exception.code, 409)

    def test_delete_expense_and_its_refund_with_audit_history(self):
        today = date.today().isoformat()
        entry = self.api("/api/expense", {"request_id": str(uuid4()), "booked_on": today,
                         "account": "cash", "category": "groceries", "currency": "CAD",
                         "amount_minor": 2500, "cad_minor": 2500})["entry"]
        refund = self.api("/api/refund", {"entry": entry, "booked_on": today})["entry"]
        self.assertEqual(self.api("/api/journal/delete", {"entry": entry}), {"deleted": True})
        self.assertEqual(self.api("/api/journal/delete", {"entry": entry}), {"deleted": True})
        rows = self.api("/api/journal")["groups"]
        operations = {op["id"]: op for group in rows for op in group["operations"]}
        self.assertTrue(operations[entry]["deleted"])
        self.assertTrue(operations[refund]["deleted"])
        self.assertTrue(operations["correction:" + entry]["reversal"])
        self.assertEqual(self.api("/api/reports")["expenses"]["Groceries"], 0)

    def test_delete_budget_batch_reverses_allocations_together(self):
        draft = self.api("/api/budget/draft")
        request = {**draft, "batch_id": str(uuid4()), "allocations": {
            row["target"]["account"]: row["suggested"] for row in draft["draft"]["lines"]
        }}
        batch = self.api("/api/budget/confirm", request)
        with self.assertRaises(HTTPError) as error:
            self.api("/api/journal/delete", {"entry": batch["entries"][0]})
        self.assertEqual(error.exception.code, 409)
        self.api("/api/journal/delete", {"batch": batch["batch_id"]})
        self.assertEqual(self.api("/api/budget/draft")["draft"]["available"], draft["draft"]["available"])
