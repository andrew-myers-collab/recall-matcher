"""One test per planted case in the sample data."""
import ast
import os
import sys
import unittest
from datetime import date

import helpers  # noqa: F401
from recallmatch import cli
from recallmatch.parse import load_donations

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.path.join(ROOT, "snapshots")
FDA = os.path.join(SNAP, "fda_food_enforcement.json")
FSIS = os.path.join(SNAP, "fsis_recalls.json")
SAMPLE = os.path.join(ROOT, "donation_sample.csv")
NOW = date(2026, 5, 30)


class SampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = cli.build_report(SAMPLE, FDA, FSIS, False, NOW)
        cls.by_item = {}
        for r in cls.rep.results:
            cls.by_item.setdefault(r.item_id, []).append(r)
        cls.codes = {(w["item_id"], w["code"]) for w in cls.rep.warnings}

    def level(self, item):
        return self.by_item[item][0].level if item in self.by_item else "clear"

    def test_counts_and_sizes(self):
        self.assertEqual((self.rep.checked, self.rep.fda_count, self.rep.fsis_count), (20, 12, 6))
        self.assertEqual(self.rep.counts, {"HOLD": 3, "CHECK": 2, "REVIEW": 1, "clear": 14})

    def test_u_plus_l_hold_and_spaced_upc(self):
        self.assertEqual(self.by_item["D-001"][0].keys, ["U", "L", "D", "N"])
        self.assertEqual(load_donations(SAMPLE)[0].upc, "0 12345 67890 5")

    def test_u_plus_d_hold_and_upc12_vs_14_digit_run(self):
        self.assertEqual((self.level("D-002"), self.by_item["D-002"][0].keys), ("HOLD", ["U", "D", "N"]))

    def test_u_no_codes_hold_from_fsis_with_key002(self):
        self.assertEqual((self.level("D-003"), self.by_item["D-003"][0].source), ("HOLD", "FSIS"))
        self.assertIn(("D-003", "KEY002"), self.codes)

    def test_listed_lots_other_lot_check(self):
        self.assertEqual(self.level("D-004"), "CHECK")

    def test_blank_lot_check_and_range_key003(self):
        self.assertEqual(self.level("D-005"), "CHECK")
        self.assertIn(("D-005", "KEY003"), self.codes)

    def test_name_only_review_empty_fsis_items_and_key001(self):
        self.assertEqual(self.level("D-006"), "REVIEW")
        self.assertIn(("D-006", "KEY001"), self.codes)

    def test_closed_recall_skipped_then_included(self):
        self.assertEqual(self.level("D-007"), "clear")
        rep = cli.build_report(SAMPLE, FDA, FSIS, True, NOW)
        closed = [r for r in rep.results if r.item_id == "D-007"]
        self.assertEqual(closed[0].level, "HOLD")
        self.assertIn("closed", closed[0].message)

    def test_lot_alone_and_date_alone_are_clear(self):
        self.assertEqual((self.level("D-010"), self.level("D-011")), ("clear", "clear"))

    def test_two_plain_clear_items(self):
        self.assertEqual((self.level("D-008"), self.level("D-009")), ("clear", "clear"))

    def test_no_third_party_import(self):
        pkg = os.path.join(ROOT, "recallmatch")
        for name in os.listdir(pkg):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(pkg, name), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    mods = [node.module]
                for m in mods:
                    self.assertIn(m.split(".")[0], sys.stdlib_module_names, f"{name} imports {m}")


if __name__ == "__main__":
    unittest.main()
