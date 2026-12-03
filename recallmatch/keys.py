"""The four matching keys: product code (U), lot (L), date (D), name (N)."""
import re
from dataclasses import dataclass, field
from datetime import date

CODE_LENGTHS = (8, 12, 13, 14)

# Run of 8 to 14 digits; single spaces or hyphens may sit between digits.
# The look-arounds make the tool compare whole runs only.
_RUN = re.compile(r"(?<!\d)\d(?:[ -]?\d){7,13}(?!\d)")


def normalize_upc(text):
    """Return the 14-digit form of a product code, or None if the length is wrong."""
    s = re.sub(r"[ \-]", "", (text or "").strip())
    if not re.fullmatch(r"[0-9]+", s) or len(s) not in CODE_LENGTHS:
        return None
    return s.zfill(14)


def check_digit_ok(code14):
    """GS1 mod-10 check digit for a 14-digit code."""
    total = sum(int(c) * (3 if i % 2 == 0 else 1)
                for i, c in enumerate(reversed(code14[:-1])))
    return (10 - total % 10) % 10 == int(code14[-1])


def find_codes(text):
    """All product codes (14-digit form) found in a recall text."""
    found = set()
    for m in _RUN.finditer(text):
        code = normalize_upc(m.group())
        if code:
            found.add(code)
    return found


# ---- lots -----------------------------------------------------------------

_LOT_KEY = re.compile(
    r"(?<![A-Z0-9])(?:LOTS?|BATCH|CODES?)(?![A-Z0-9])"
    r"(?:\s*(?:NO\b\.?|NUMBERS?\b))?\s*[:#]?\s*"
    r"|(?<![A-Z0-9])L#\s*")
_ITEM = r"[A-Z0-9][A-Z0-9]*(?:-[A-Z0-9]+)*"
_LIST = re.compile(rf"{_ITEM}(?:\s*(?:[,;/]|\bAND\b)\s*{_ITEM})*")
_SPLIT = re.compile(r"\s*(?:[,;/]|\bAND\b)\s*")
# Words that end a lot list. They are not lot codes.
_STOP = {"UPC", "BEST", "BY", "EXP", "EXPIRES", "USE", "SELL", "DATE", "DATES",
         "NUMBER", "NUMBERS", "NO", "SIZE", "PACKAGE", "PACKAGES", "CODE",
         "CODES", "LOT", "LOTS", "BATCH", "ALL", "SEE", "AS", "FOR", "ON",
         "WITH", "THE", "OF", "A", "IS", "ARE", "AND", "PRODUCT", "PRODUCTS"}


def normalize_lot(text):
    """Upper-case letters and digits only. Return None if shorter than 3."""
    s = re.sub(r"[^A-Z0-9]", "", (text or "").upper())
    return s if len(s) >= 3 else None


@dataclass
class LotInfo:
    tokens: set = field(default_factory=set)    # normalized lots (range ends included)
    display: list = field(default_factory=list)  # lots as the recall writes them
    has_range: bool = False


def find_lots(text):
    info = LotInfo()
    for km in _LOT_KEY.finditer(text):
        lm = _LIST.match(text, km.end())
        if not lm:
            continue
        for raw in _SPLIT.split(lm.group()):
            raw = raw.strip()
            if not raw:
                continue
            if raw in _STOP:
                break
            parts = raw.split("-")
            if len(parts) == 2 and all(re.search(r"\d", p) for p in parts):
                info.has_range = True  # a range is not expanded
                ends = parts
            else:
                ends = [raw]
            for e in ends:
                norm = re.sub(r"[^A-Z0-9]", "", e)
                if norm:
                    info.tokens.add(norm)
            if raw not in info.display:
                info.display.append(raw)
    return info


# ---- dates ----------------------------------------------------------------

_MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
           "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
_MON = (r"(JANUARY|JAN|FEBRUARY|FEB|MARCH|MAR|APRIL|APR|MAY|JUNE|JUN|JULY|JUL|"
        r"AUGUST|AUG|SEPTEMBER|SEPT|SEP|OCTOBER|OCT|NOVEMBER|NOV|DECEMBER|DEC)"
        r"\.?(?![A-Z])")
_D_MDY4 = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
_D_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_D_MONDY = re.compile(rf"(?<![A-Z]){_MON}\s+(\d{{1,2}})(?:ST|ND|RD|TH)?,?\s+(\d{{4}})(?!\d)")
_D_MDY2 = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{2})(?![\d/])")
_D_MONY = re.compile(rf"(?<![A-Z]){_MON}\s+(\d{{4}})(?!\d)")


def _mon(name):
    return _MONTHS[name[:3]]


def _add(found, y, m, d):
    try:
        found.add(date(y, m, d))
    except ValueError:
        pass  # not a real date


def find_dates(text):
    """Return (full dates, month-only values as (year, month))."""
    dates, months = set(), set()
    for m in _D_MDY4.finditer(text):
        _add(dates, int(m[3]), int(m[1]), int(m[2]))
    for m in _D_ISO.finditer(text):
        _add(dates, int(m[1]), int(m[2]), int(m[3]))
    for m in _D_MONDY.finditer(text):
        _add(dates, int(m[3]), _mon(m[1]), int(m[2]))
    for m in _D_MDY2.finditer(text):
        _add(dates, 2000 + int(m[3]), int(m[1]), int(m[2]))
    for m in _D_MONY.finditer(text):
        months.add((int(m[2]), _mon(m[1])))
    return dates, months


def parse_best_by(text):
    """Donation best-by date (YYYY-MM-DD) or None."""
    try:
        return date.fromisoformat((text or "").strip())
    except ValueError:
        return None


# ---- names ----------------------------------------------------------------

NAME_STOP = {"oz", "lb", "the", "and", "of", "with", "net", "wt", "pack", "can"}


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if w not in NAME_STOP}


def jaccard(a, b):
    union = a | b
    return len(a & b) / len(union) if union else 0.0
