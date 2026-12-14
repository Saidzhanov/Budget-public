import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from budget_archive import export_archive, restore_archive
from ledger import Ledger


EXAMPLE = Path(__file__).parent / "examples" / "budget-v1.example.json"


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_round_trip_and_refuse_overwrite(self):
        first = self.folder / "first.sqlite3"
        restore_archive(EXAMPLE, first)
        archive = self.folder / "export.budget.json"
        archive.write_bytes(export_archive(Ledger(first)))
        restored = self.folder / "restored.sqlite3"
        restore_archive(archive, restored)
        self.assertEqual(export_archive(Ledger(restored)), archive.read_bytes())
        self.assertEqual(Ledger(restored).wallet_balances(), {("cash", "CAD"): 8500})
        with self.assertRaises(FileExistsError):
            restore_archive(archive, restored)
        self.assertEqual(export_archive(Ledger(restored)), archive.read_bytes())

    def test_unbalanced_unknown_version_and_bad_reference_are_rejected(self):
        for problem in ("amount", "version", "reference"):
            with self.subTest(problem=problem):
                data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
                if problem == "amount":
                    data["data"]["postings"][0]["cad_minor"] += 1
                elif problem == "version":
                    data["version"] = 999
                else:
                    data["data"]["postings"][0]["account_id"] = "missing"
                source = self.folder / "invalid.json"
                source.write_text(json.dumps(data), encoding="utf-8")
                destination = self.folder / "rejected.sqlite3"
                with self.assertRaises(ValueError):
                    restore_archive(source, destination)
                self.assertFalse(destination.exists())

    def test_version_two_archive_supplies_empty_foreign_template_collection(self):
        first = self.folder / "v1.sqlite3"
        restore_archive(EXAMPLE, first)
        archive = json.loads(export_archive(Ledger(first)))
        archive["version"] = 2
        archive["data"].pop("recurring_foreign")
        source = self.folder / "v2.budget.json"
        source.write_text(json.dumps(archive), encoding="utf-8")
        self.assertEqual(restore_archive(source)["recurring_foreign"], 0)
