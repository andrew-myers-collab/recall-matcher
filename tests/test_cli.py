import contextlib
import io
import json
import os
import tempfile
import unittest
import urllib.request
from datetime import date
from unittest import mock

import helpers
from recallmatch import cli, fetch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.path.join(ROOT, "snapshots")
FDA = os.path.join(SNAP, "fda_food_enforcement.json")
FSIS = os.path.join(SNAP, "fsis_recalls.json")
SAMPLE = os.path.join(ROOT, "donation_sample.csv")


def run(argv, today=date(2026, 5, 30)):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(cli, "today", lambda: today), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(run(["check", SAMPLE, "--fda", FDA, "--fsis", FSIS])[0], 1)
        with tempfile.TemporaryDirectory() as d:
            clear = os.path.join(d, "clear.csv")
            with open(clear, "w") as fh:
                fh.write("item_id,brand,description,upc,lot,best_by\n"
                         "C-1,Acme Pantry,Honey 12 oz,099980000200,,\n")
            self.assertEqual(run(["check", clear, "--fda", FDA, "--fsis", FSIS])[0], 0)
        self.assertEqual(run(["check"])[0], 2)                      # usage error
        self.assertEqual(run(["check", "missing.csv"])[0], 2)       # unreadable file

    def test_age_warning_at_8_days_not_at_7(self):
        line = "The recall data is 8 days old. Refresh it before you rely on this check."
        code, out, _ = run(["check", SAMPLE, "--fda", FDA, "--fsis", FSIS], today=date(2026, 6, 7))
        self.assertIn(line, out)
        self.assertEqual(code, 1)                                    # exit code unchanged
        self.assertNotIn("days old", run(["check", SAMPLE, "--fda", FDA, "--fsis", FSIS],
                                         today=date(2026, 6, 6))[1])
        _, out, _ = run(["age", "--fda", FDA, "--fsis", FSIS, "--today", "2026-06-07"])
        self.assertIn(line, out)

    def test_demo(self):
        code, out, _ = run(["demo"], today=date(2030, 1, 1))
        self.assertEqual(code, 0)
        self.assertIn("Checked 20 items against 12 FDA and 6 USDA recalls. "
                      "HOLD 3, CHECK 2, REVIEW 1, clear 14.", out)
        self.assertNotIn("days old", out)

    def test_fetch_builds_urls_with_fake_opener(self):
        seen = []

        def opener(req, timeout=None):
            seen.append(req.full_url)
            if req.full_url.startswith(fetch.FDA_URL):
                body = {"meta": {"last_updated": "2026-05-28"}, "results": [{"recall_number": "F-1"}]}
            else:
                body = [{"field_recall_number": "1", "field_recall_date": "2026-05-10"},
                        {"field_recall_number": "2", "field_recall_date": "2020-01-01"}]
            return io.BytesIO(json.dumps(body).encode())

        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            code = fetch.fetch_all(d, 30, date(2026, 6, 1), opener)
            with open(os.path.join(d, "fsis_recalls.json")) as fh:
                saved = json.load(fh)
            with open(os.path.join(d, "fda_food_enforcement.json")) as fh:
                fda_saved = json.load(fh)
        self.assertEqual(code, 0)
        self.assertEqual(seen[0], "https://api.fda.gov/food/enforcement.json?"
                         "search=report_date:[20260502+TO+20260601]&limit=1000&skip=0")
        self.assertEqual(seen[1], "https://www.fsis.usda.gov/fsis/api/recall/v/1")
        self.assertEqual([r["field_recall_number"] for r in saved["results"]], ["1"])  # --days filter
        self.assertEqual(saved["fetched"], "2026-06-01")
        self.assertEqual(fda_saved["results"][0]["recall_number"], "F-1")

    def test_fetch_failure_keeps_old_snapshot(self):
        def opener(req, timeout=None):
            raise OSError("offline")

        with tempfile.TemporaryDirectory() as d:
            old = os.path.join(d, "fsis_recalls.json")
            with open(old, "w") as fh:
                fh.write('{"keep": true}')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = fetch.fetch_all(d, 30, date(2026, 6, 1), opener)
            self.assertEqual(code, 2)
            with open(old) as fh:
                self.assertEqual(fh.read(), '{"keep": true}')
        self.assertIn("The old snapshot stays in place.", out.getvalue())

    def test_network_is_blocked_in_tests(self):
        with self.assertRaises(AssertionError):
            urllib.request.urlopen("https://example.invalid")
        # holdlist never calls urlopen
        self.assertEqual(run(["holdlist", SAMPLE, "--fda", FDA, "--fsis", FSIS])[0], 1)

    def test_format_and_out_options(self):
        code, out, _ = run(["check", SAMPLE, "--fda", FDA, "--fsis", FSIS, "--format", "json"])
        self.assertEqual(json.loads(out)["summary"]["HOLD"], 3)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "r.csv")
            run(["check", SAMPLE, "--fda", FDA, "--fsis", FSIS, "--format", "csv", "--out", path])
            with open(path) as fh:
                self.assertTrue(fh.read().startswith("item_id,level"))


if __name__ == "__main__":
    unittest.main()
