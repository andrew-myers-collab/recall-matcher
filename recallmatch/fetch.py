"""Download the public recall data. This is the only module that uses the network."""
import json
import os
import urllib.error
import urllib.request
from datetime import timedelta

from .parse import parse_date

FDA_URL = "https://api.fda.gov/food/enforcement.json"
FSIS_URL = "https://www.fsis.usda.gov/fsis/api/recall/v/1"
PAGE = 1000          # openFDA page size limit
MAX_SKIP = 25000     # openFDA skip limit


def _get_json(url, opener):
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                               "User-Agent": "recallmatch"})
    with opener(req, timeout=30) as resp:
        return json.load(resp)


def fda_url(start, end, skip=0):
    return (f"{FDA_URL}?search=report_date:[{start:%Y%m%d}+TO+{end:%Y%m%d}]"
            f"&limit={PAGE}&skip={skip}")


def fetch_fda(today, days, opener):
    start = today - timedelta(days=days)
    results, meta, skip = [], {}, 0
    while True:
        try:
            data = _get_json(fda_url(start, today, skip), opener)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:      # openFDA answers 404 when nothing matches
                break
            raise
        meta = meta or data.get("meta", {})
        page = data.get("results", [])
        results += page
        skip += PAGE
        if len(page) < PAGE or skip >= MAX_SKIP:
            break
    return {"meta": meta, "fetched": today.isoformat(), "results": results}


def fetch_fsis(today, days, opener):
    data = _get_json(FSIS_URL, opener)
    if isinstance(data, dict):
        data = data.get("results", [])
    start = today - timedelta(days=days)
    keep = []
    for rec in data:
        d = parse_date(rec.get("field_recall_date")) if isinstance(rec, dict) else None
        if d is None or d >= start:
            keep.append(rec)
    return {"fetched": today.isoformat(), "results": keep}


def _save(path, doc):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1)
    os.replace(tmp, path)   # the old snapshot stays until the new one is complete


def fetch_all(out_dir, days, today, opener=None):
    """Return 0 if both downloads worked, 2 if any failed."""
    opener = opener or urllib.request.urlopen
    os.makedirs(out_dir, exist_ok=True)
    status = 0
    for label, name, func in (("FDA", "fda_food_enforcement.json", fetch_fda),
                              ("FSIS", "fsis_recalls.json", fetch_fsis)):
        path = os.path.join(out_dir, name)
        try:
            doc = func(today, days, opener)
            _save(path, doc)
            print(f"Saved {len(doc['results'])} {label} recalls to {path}.")
        except (OSError, ValueError, AttributeError) as exc:
            print(f"Could not download the {label} recall data ({exc}). "
                  "The old snapshot stays in place.")
            status = 2
    return status
