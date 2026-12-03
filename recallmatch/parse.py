"""Read the donation CSV and the two recall snapshot files."""
import csv
import html
import json
import re
from datetime import date

from .model import Donation, Recall, Snapshot


class DataError(Exception):
    """A file cannot be read. The CLI turns this into exit code 2."""


DONATION_COLUMNS = ["item_id", "brand", "description", "upc", "lot", "best_by"]


def _s(value):
    return "" if value is None else str(value)


def _clean(value):
    """Plain text: drop HTML tags, decode entities, collapse spaces."""
    text = re.sub(r"<[^>]+>", " ", _s(value))
    return " ".join(html.unescape(text).split())


def parse_date(text):
    """Accept YYYYMMDD or YYYY-MM-DD (extra text after it is ignored)."""
    t = _s(text).strip()
    for pattern in (r"(\d{4})-(\d{2})-(\d{2})", r"(\d{4})(\d{2})(\d{2})"):
        m = re.match(pattern, t)
        if m:
            try:
                return date(int(m[1]), int(m[2]), int(m[3]))
            except ValueError:
                return None
    return None


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except OSError as exc:
        raise DataError(f"Cannot read {path}: {exc.strerror or exc}")
    except ValueError:
        raise DataError(f"{path} is not valid JSON.")


def fda_record(rec):
    description = _clean(rec.get("product_description"))
    code_info = _clean(rec.get("code_info"))
    return Recall(
        source="FDA",
        recall_id=_clean(rec.get("recall_number")),
        text=f"{description} {code_info}",
        name_text=description,
        classification=_clean(rec.get("classification")),
        firm=_clean(rec.get("recalling_firm")),
        recall_date=parse_date(rec.get("report_date")),
        closed=_clean(rec.get("status")).lower() == "terminated",
    )


def fsis_record(rec):
    title = _clean(rec.get("field_title"))
    items = _clean(rec.get("field_product_items"))
    active = _clean(rec.get("field_active_notice")).lower()
    return Recall(
        source="FSIS",
        recall_id=_clean(rec.get("field_recall_number")),
        text=f"{title} {items}",
        name_text=f"{title} {items}",
        classification=_clean(rec.get("field_recall_classification")),
        recall_date=parse_date(rec.get("field_recall_date")),
        closed=active in ("false", "0", "no", "n"),
    )


def _records(data, path):
    """Accept a bare list or an object with a 'results' list."""
    if isinstance(data, dict):
        data = data.get("results", [])
    if not isinstance(data, list):
        raise DataError(f"{path} does not hold a list of recalls.")
    return [r for r in data if isinstance(r, dict)]


def _fetched(data, fallback=""):
    if isinstance(data, dict):
        d = parse_date(data.get("fetched")) or parse_date(fallback)
        return d
    return None


def load_fda(path):
    data = read_json(path)
    meta = data.get("meta", {}) if isinstance(data, dict) else {}
    fallback = meta.get("last_updated", "") if isinstance(meta, dict) else ""
    recalls = [fda_record(r) for r in _records(data, path)]
    return Snapshot("FDA", str(path), recalls, _fetched(data, fallback))


def load_fsis(path):
    data = read_json(path)
    recalls = [fsis_record(r) for r in _records(data, path)]
    return Snapshot("FSIS", str(path), recalls, _fetched(data))


def load_donations(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in DONATION_COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise DataError(f"{path} lacks the column(s): {', '.join(missing)}.")
            rows = []
            for row in reader:
                if not any((v or "").strip() for v in row.values() if v is not None):
                    continue  # blank line
                rows.append(Donation(*[_s(row.get(c)).strip() for c in DONATION_COLUMNS]))
            return rows
    except OSError as exc:
        raise DataError(f"Cannot read {path}: {exc.strerror or exc}")
    except UnicodeDecodeError:
        raise DataError(f"{path} is not a text file.")
    except csv.Error as exc:
        raise DataError(f"{path} is not a valid CSV file: {exc}")
