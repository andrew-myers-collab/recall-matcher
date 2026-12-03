import csv
import io
import json
import unittest

import helpers
from helpers import donation, fda, snap
from recallmatch import output
from recallmatch.match import check_all

U = helpers.UPC_A


def report():
    donations = [donation("D-1", lot="L2207"),
                 donation("D-2", brand="Other", description="Soup", upc="", lot="")]
    rec = fda("F-1", f"Lot L2207; UPC {U}")
    return check_all(donations, snap("FDA", [rec]), snap("FSIS", []))


class OutputTests(unittest.TestCase):
    def test_text_lines(self):
        text = output.text_report(report())
        self.assertIn("HOLD  D-1 Demo Farms Peanut Butter Creamy 16 oz: matches recall F-1 "
                      "(Class II). Do not put it on the shelf. Ask the coordinator.", text)

    def test_csv(self):
        rows = list(csv.reader(io.StringIO(output.csv_report(report()))))
        self.assertEqual(rows[0], ["item_id", "level", "recall_id", "source", "keys", "message"])
        self.assertEqual(rows[1][:5], ["D-1", "HOLD", "F-1", "FDA", "ULN"])

    def test_json_shape(self):
        doc = json.loads(output.json_report(report()))
        self.assertEqual(doc["checked"], 2)
        self.assertIn("snapshots", doc)
        self.assertEqual(set(doc["results"][0]),
                         {"item_id", "level", "recall_id", "source", "keys", "message"})
        self.assertEqual(doc["results"][0]["keys"], ["U", "L", "N"])

    def test_summary_and_closing_line(self):
        text = output.text_report(report())
        self.assertIn("Checked 2 items against 1 FDA and 0 USDA recalls. "
                      "HOLD 1, CHECK 0, REVIEW 0, clear 1.", text)
        self.assertTrue(text.endswith("A clear result only means no match in the saved data.\n"))

    def test_hold_list(self):
        text = output.hold_list(report())
        self.assertIn("[ ] D-1", text)
        self.assertNotIn("D-2", text)


if __name__ == "__main__":
    unittest.main()
