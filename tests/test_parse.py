import json
import os
import tempfile
import unittest
from datetime import date

import helpers  # noqa: F401
from recallmatch import cli
from recallmatch.parse import DataError, load_donations, load_fda, load_fsis

FDA_REC = {"recall_number": "F-0001-2026", "status": "Ongoing", "classification": "Class II",
           "recalling_firm": "Demo Farms", "product_description": "Peanut Butter",
           "code_info": "Lot L2207", "report_date": "20260515"}


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def write(self, name, data, raw=False):
        path = os.path.join(self.dir.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(data if raw else json.dumps(data))
        return path

    def test_fda_shape(self):
        p = self.write("f.json", {"meta": {"last_updated": "2026-05-28"}, "results": [FDA_REC]})
        snap = load_fda(p)
        r = snap.recalls[0]
        self.assertEqual((r.recall_id, r.classification, r.recall_date, r.closed),
                         ("F-0001-2026", "Class II", date(2026, 5, 15), False))
        self.assertEqual(snap.fetched, date(2026, 5, 28))     # falls back to meta

    def test_fsis_list_and_wrapped(self):
        rec = {"field_recall_number": "001-2026", "field_title": "Demo", "field_active_notice": "False"}
        a = load_fsis(self.write("a.json", [rec]))
        b = load_fsis(self.write("b.json", {"fetched": "2026-05-30", "results": [rec]}))
        self.assertEqual((a.count, a.fetched), (1, None))
        self.assertEqual((b.count, b.fetched), (1, date(2026, 5, 30)))
        self.assertTrue(a.recalls[0].closed)

    def test_missing_keys_read_as_empty(self):
        r = load_fsis(self.write("m.json", [{}])).recalls[0]
        self.assertEqual((r.recall_id, r.text.strip(), r.closed), ("", "", False))
        self.assertEqual(load_fda(self.write("n.json", {"results": [{}]})).recalls[0].recall_id, "")

    def test_unknown_keys_and_html_ignored(self):
        rec = {"field_recall_number": "9", "field_title": "T", "surprise": [1],
               "field_product_items": "<p>UPC 012345678905</p>", "field_active_notice": None}
        r = load_fsis(self.write("u.json", [rec])).recalls[0]
        self.assertIn("012345678905", r.text)
        self.assertNotIn("<", r.text)

    def test_bad_json_and_missing_file_exit_2(self):
        bad = self.write("bad.json", "{not json", raw=True)
        with self.assertRaises(DataError):
            load_fda(bad)
        csv_path = self.write("d.csv", "item_id,brand\nD-1,x\n", raw=True)
        with self.assertRaises(DataError):
            load_donations(csv_path)
        self.assertEqual(cli.main(["age", "--fda", bad, "--fsis", bad, "--today", "2026-06-01"]), 2)
        self.assertEqual(cli.main(["check", os.path.join(self.dir.name, "none.csv")]), 2)


if __name__ == "__main__":
    unittest.main()
