# recall-matcher

[![ci](https://github.com/andrew-myers-collab/recall-matcher/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/recall-matcher/actions/workflows/ci.yml)

Donated food can be under a public recall, and a volunteer cannot read every recall notice. `recallmatch` compares a donation list (CSV) with saved copies of public FDA and USDA recall data. It tells the volunteer, in plain words, which items to hold back and which to check by hand.

**This tool compares codes. It does not say that food is safe.**

## Quick start

Python 3.12 or newer. No third-party package.

```
python -m recallmatch demo
python -m recallmatch check donation_sample.csv
python -m recallmatch holdlist donation_sample.csv
```

Run the tests: `python -m unittest discover -s tests -v`

## Sample output

Output of `python -m recallmatch demo` (the notes section is shortened here):

```
Demo: bundled synthetic data. Real recalls are not used.

Checked 20 items against 12 FDA and 6 USDA recalls. HOLD 3, CHECK 2, REVIEW 1, clear 14.

HOLD  D-001 Demo Farms Peanut Butter Creamy 16 oz: matches recall F-0001-2026 (Class II). Do not put it on the shelf. Ask the coordinator.
HOLD  D-002 Sample Mills Whole Wheat Flour 5 lb: matches recall F-0002-2026 (Class II). Do not put it on the shelf. Ask the coordinator.
HOLD  D-003 Demo Farms Chicken Noodle Soup 14 oz: matches recall 001-2026 (Class I). Do not put it on the shelf. Ask the coordinator.
CHECK D-004 Demo Farms Strawberry Jam 12 oz: the product is on recall F-0003-2026 (Class II) for some lots. Read the lot on the package: the recall lists L3301, L3302.
CHECK D-005 Sample Mills Pancake Mix 32 oz: the product is on recall F-0004-2026 (Class I) for some lots. Read the lot on the package: the recall lists L100-L120.
REVIEW D-006 Sample Mills Frozen Beef Dumplings 10 oz: the name looks like recall 002-2026 (Class II) but no product code matches.

Notes:
NOTE D-003 KEY002: the UPC check digit is wrong. Check that the UPC was typed correctly. The tool still used it.
NOTE D-005 KEY003: recall F-0004-2026 lists a lot range. The tool does not expand ranges. Check by hand.
NOTE D-006 KEY001: the UPC is empty or is not 8, 12, 13, or 14 digits, so the tool cannot match it by product code. Compare the name by hand.

A clear result only means no match in the saved data.
```

## The four matching keys in plain words

- **U, product code.** The UPC on the donation (spaces and hyphens removed, padded to 14 digits) equals a product code written in the recall text. Whole numbers are compared. A 12-digit UPC is not matched inside a longer number.
- **L, lot.** The donation lot equals a lot code that follows `LOT`, `LOTS`, `BATCH`, `CODE`, `CODES`, or `L#` in the recall text. The lot needs 3 or more letters and digits. A range such as `L100-L120` is not expanded: only its two ends can match, and the tool adds the note `KEY003`.
- **D, date.** The best-by date equals a date in the recall text (`03/01/2027`, `2027-03-01`, `MAR 1 2027`, `03/01/27`) or falls in a month-only value such as `MARCH 2027`.
- **N, name.** Brand plus description share half or more of their words with the recall product text (Jaccard score 0.5 or more), and the brand appears in the recall.

A lot alone or a date alone never makes a result.

## What HOLD, CHECK, and REVIEW mean

- **HOLD**: the product code matches, and the lot or date also matches, or the recall names no lots and no dates. Do not shelve the item. Ask the coordinator.
- **CHECK**: the product code matches, the recall lists lots or dates, and the donation has none or none match. Read the lot and date on the package and compare. A CHECK is never hidden because it is weak.
- **REVIEW**: only the name looks like a recall. No product code matches. A person decides.
- **Clear**: no match in the saved data. Clear does not mean safe.

Exit codes: 0 = no HOLD, CHECK, or REVIEW; 1 = at least one; 2 = usage error or unreadable file.

The notes: `KEY001` the UPC has a wrong length (the item still gets the name key); `KEY002` the UPC check digit is wrong (the item is still matched); `KEY003` the recall lists a lot range.

## Commands

```
check DONATION.csv [--fda FILE] [--fsis FILE] [--format text|csv|json] [--out FILE] [--include-closed]
holdlist DONATION.csv [--fda FILE] [--fsis FILE] [--out FILE] [--include-closed]
fetch [--out DIR] [--days N]
age [--fda FILE] [--fsis FILE] --today YYYY-MM-DD
demo
```

Donation CSV columns: `item_id,brand,description,upc,lot,best_by` (`best_by` is `YYYY-MM-DD` or empty). `holdlist` prints one page with only the HOLD items for the shelf team. Terminated FDA recalls and inactive FSIS recalls are skipped unless you use `--include-closed`.

## Refreshing the data

Connect the computer to the internet and run `python -m recallmatch fetch`. It saves `snapshots/fda_food_enforcement.json` and `snapshots/fsis_recalls.json`, each with a `fetched` date. If a download fails, the tool prints a plain message and keeps the old file. `fetch` is the only command that uses the network. If a snapshot is more than 7 days old, `check` prints `The recall data is N days old. Refresh it before you rely on this check.` The exit code does not change.

## Data sources

- openFDA food enforcement: `https://api.fda.gov/food/enforcement.json` (fields used: `recall_number`, `status`, `classification`, `recalling_firm`, `product_description`, `code_info`, `report_date`).
- USDA FSIS recall API: `https://www.fsis.usda.gov/fsis/api/recall/v/1` (fields used: `field_recall_number`, `field_title`, `field_product_items`, `field_recall_classification`, `field_recall_date`, `field_active_notice`). Real records can have empty fields; the parser reads a missing key as empty text.
- GS1 General Specifications: the mod-10 check digit.

The field names come from the project spec and were not checked against the live services by the builder (no network use during the build). Check them before real use.

## Design notes

- Standard library only. Output is text, CSV, or JSON. There is no database.
- Each recall is read once into a record with its codes, lots, dates, and name words. Matching is a loop over donations and recalls.
- The name key uses the product text only (FDA `product_description`; FSIS title plus items), so code text does not lower the score.
- The sample data is made by `scripts/make_fixtures.py`. `tests/test_sample.py` checks every planted case (a match on each key, a closed recall, a lot range, a bad UPC length, a bad check digit, an empty FSIS product list, and clear items).
- Tests never use the network. `tests/helpers.py` replaces `urlopen` with a function that fails, and `fetch` takes an opener you can replace.
- `holdlist` and the `--format` output are additions that follow the user cases in the spec.

## Limits

- It reads recall text with simple patterns. A lot list written in free prose can be missed or read wrongly; a wrong lot list leads to a CHECK, not to a silent clear.
- A lot range with spaces around the hyphen (`L100 - L120`) is not read as a range.
- The name key needs a similar name and the brand in the recall.
- The saved data is only as new as the last `fetch`.
- No store brand feeds, no email alerts, no image reading, no drug or device recalls.

## All data is synthetic

Every name, product, code, lot, and date in this repository is made up. Do not use the sample files as real recall data.

## License

MIT. See `LICENSE`.
