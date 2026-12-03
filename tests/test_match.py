import unittest
from datetime import date

import helpers
from helpers import donation, fda, fsis
from recallmatch.match import match_item

U = helpers.UPC_A


def run(d, recalls, closed=False):
    return match_item(0, d, recalls, closed)[0]


class MatchTests(unittest.TestCase):
    def test_hold_code_and_lot(self):
        r = run(donation(lot="L2207"), [fda(code_info=f"Lot L2207; UPC {U}")])
        self.assertEqual((r[0].level, r[0].keys[:2]), ("HOLD", ["U", "L"]))

    def test_hold_code_and_date(self):
        r = run(donation(lot="Q555", best_by="2027-03-01"),
                [fda(code_info=f"Lot M1; UPC {U}; Best By 03/01/2027")])
        self.assertEqual(r[0].level, "HOLD")
        self.assertIn("D", r[0].keys)

    def test_hold_code_with_no_lots_or_dates(self):
        r = run(donation(), [fda(code_info=f"UPC {U}")])
        self.assertEqual(r[0].level, "HOLD")

    def test_check_lot_differs_or_blank(self):
        rec = fda(code_info=f"Lots L2207, L2208; UPC {U}")
        for lot in ("L9999", ""):
            r = run(donation(lot=lot), [rec])
            self.assertEqual(r[0].level, "CHECK", lot)
            self.assertIn("L2207, L2208", r[0].message)

    def test_review_name_only(self):
        r = run(donation(upc=""), [fda(code_info=f"UPC {U}")])
        self.assertEqual((r[0].level, r[0].keys), ("REVIEW", ["N"]))
        self.assertIn("no product code matches", r[0].message)

    def test_lot_alone_gives_nothing(self):
        r = run(donation(brand="Other", description="Soup", upc="", lot="L2207"),
                [fda(desc="Demo Farms Jam", code_info="Lot L2207")])
        self.assertEqual(r, [])

    def test_date_alone_gives_nothing(self):
        r = run(donation(brand="Other", description="Soup", upc="", best_by="2027-03-01"),
                [fda(desc="Demo Farms Jam", code_info="Best By 03/01/2027")])
        self.assertEqual(r, [])

    def test_closed_skipped_and_include_closed(self):
        rec = fda(code_info=f"UPC {U}", status="Terminated")
        self.assertEqual(run(donation(), [rec]), [])
        r = run(donation(), [rec], closed=True)
        self.assertEqual(r[0].level, "HOLD")
        self.assertIn("closed", r[0].message)
        self.assertEqual(run(donation(), [fsis(items=f"UPC {U}", active="False")]), [])

    def test_several_recalls_order(self):
        recs = [fda("F-2", f"UPC {U}", report_date="20260101"),
                fda("F-3", f"Lots L2207; UPC {U}", report_date="20260601"),   # CHECK
                fda("F-4", f"UPC {U}", report_date="20260301"),
                fda("F-1", f"UPC {U}", report_date="20260301")]
        r = run(donation(lot="Z9999"), recs)
        self.assertEqual([x.recall_id for x in r], ["F-1", "F-4", "F-2", "F-3"])
        self.assertEqual([x.level for x in r], ["HOLD", "HOLD", "HOLD", "CHECK"])

    def test_name_score_edge(self):
        d = donation(brand="Demo", description="Alpha Beta", upc="")
        at_half = fda(desc="Demo Alpha Gamma", firm="Demo")       # 2 of 4 words = 0.5
        below = fda(desc="Demo Gamma Delta", firm="Demo")         # 1 of 5 words
        self.assertEqual(run(d, [at_half])[0].level, "REVIEW")
        self.assertEqual(run(d, [below]), [])

    def test_name_needs_brand(self):
        d = donation(brand="Other Brand", description="Peanut Butter Creamy 16 oz", upc="")
        self.assertEqual(run(d, [fda(code_info="x")]), [])

    def test_warnings_key001_key002_key003(self):
        _, w = match_item(0, donation(upc="123"), [])
        self.assertEqual([c for c, _ in w], ["KEY001"])
        _, w = match_item(0, donation(upc="012345678906"), [])
        self.assertEqual([c for c, _ in w], ["KEY002"])
        res, w = match_item(0, donation(lot="L120"), [fda(code_info=f"Lot L100-L120; UPC {U}")])
        self.assertEqual((res[0].level, [c for c, _ in w]), ("HOLD", ["KEY003"]))

    def test_upc12_matches_14_digit_run(self):
        r = run(donation(), [fda(code_info=f"UPC 00{U}")])
        self.assertEqual(r[0].level, "HOLD")

    def test_empty_fsis_items(self):
        r = run(donation(upc="", description="Peanut Butter"),
                [fsis(title="Demo Farms Recalls Peanut Butter", items="")])
        self.assertEqual(r[0].level, "REVIEW")
        self.assertEqual(r[0].recall_date, date(2026, 5, 10))


if __name__ == "__main__":
    unittest.main()
