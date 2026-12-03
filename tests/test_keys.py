import unittest
from datetime import date

import helpers  # noqa: F401  (blocks the network)
from recallmatch import keys


class KeyTests(unittest.TestCase):
    def test_upc_normalize_removes_spaces_and_hyphens(self):
        self.assertEqual(keys.normalize_upc("0 12345-67890 5"), "00012345678905")

    def test_upc_pads_to_14(self):
        self.assertEqual(keys.normalize_upc("12345670"), "00000012345670")
        self.assertEqual(len(keys.normalize_upc("0123456789012")), 14)

    def test_upc_spaced_digits_found_in_text(self):
        self.assertEqual(keys.find_codes("UPC 0 12345 67890 5; LOT X"), {"00012345678905"})

    def test_upc_wrong_length_or_letters(self):
        for bad in ("", "12345", "1234567890123456", "01234567890A"):
            self.assertIsNone(keys.normalize_upc(bad), bad)

    def test_check_digit(self):
        self.assertTrue(keys.check_digit_ok(keys.normalize_upc("012345678905")))
        self.assertFalse(keys.check_digit_ok(keys.normalize_upc("012345678906")))

    def test_upc_a_inside_longer_run_is_not_matched(self):
        # 13-digit run that contains the 12-digit UPC-A as its tail
        codes = keys.find_codes("UPC 1012345678905")
        self.assertEqual(codes, {"01012345678905"})
        self.assertNotIn(keys.normalize_upc("012345678905"), codes)

    def test_each_lot_separator(self):
        for sep in (", ", "; ", "/", " AND "):
            info = keys.find_lots(f"LOT AB123{sep}CD456")
            self.assertEqual(info.tokens, {"AB123", "CD456"}, repr(sep))

    def test_lot_keywords_and_stop_word(self):
        info = keys.find_lots("BATCH B77. CODES: C88, C99. L#D55. LOT K11; UPC 012345678905")
        self.assertEqual(info.tokens, {"B77", "C88", "C99", "D55", "K11"})

    def test_short_lot_ignored(self):
        self.assertIsNone(keys.normalize_lot("A1"))
        self.assertEqual(keys.normalize_lot("a-1 b"), "A1B")

    def test_lot_range_not_expanded(self):
        info = keys.find_lots("LOT L100-L120")
        self.assertTrue(info.has_range)
        self.assertEqual(info.tokens, {"L100", "L120"})
        self.assertNotIn("L110", info.tokens)

    def test_date_forms(self):
        text = ("03/01/2027 and 2027-04-02 and MAR 15 2027 and 11/30/27 "
                "and SEPTEMBER 9, 2027")
        dates, _ = keys.find_dates(text)
        self.assertEqual(dates, {date(2027, 3, 1), date(2027, 4, 2), date(2027, 3, 15),
                                 date(2027, 11, 30), date(2027, 9, 9)})

    def test_month_only(self):
        dates, months = keys.find_dates("BEST BY AUG 2027")
        self.assertEqual(dates, set())
        self.assertEqual(months, {(2027, 8)})

    def test_invalid_date_skipped(self):
        self.assertEqual(keys.find_dates("02/30/2027"), (set(), set()))


if __name__ == "__main__":
    unittest.main()
