"""Compare donations with recalls and build plain-language results."""
from . import keys
from .model import CHECK, HOLD, RANK, REVIEW, Report, Result


def _join(items):
    return ", ".join(items)


def _message(level, item, recall, lots_hit):
    cls = f" ({recall.classification})" if recall.classification else ""
    if level == HOLD:
        text = (f"{level}  {item.label}: matches recall {recall.recall_id}{cls}. "
                "Do not put it on the shelf. Ask the coordinator.")
    elif level == CHECK:
        lots = recall.lots.display
        dates = sorted(d.isoformat() for d in recall.dates)
        dates += [f"{y}-{m:02d}" for y, m in sorted(recall.months)]
        if lots and not dates:
            tail = f"Read the lot on the package: the recall lists {_join(lots)}."
            scope = "lots"
        else:
            parts = []
            if lots:
                parts.append("lots " + _join(lots))
            if dates:
                parts.append("dates " + _join(dates))
            tail = ("Read the lot and date on the package and compare: "
                    f"the recall lists {'; '.join(parts)}.")
            scope = "lots and dates" if lots else "dates"
        text = (f"{level} {item.label}: the product is on recall "
                f"{recall.recall_id}{cls} for some {scope}. {tail}")
    else:
        text = (f"{level} {item.label}: the name looks like recall "
                f"{recall.recall_id}{cls} but no product code matches.")
    if recall.closed:
        text += " This recall is closed."
    return text


def match_item(row, item, recalls, include_closed=False):
    """Return (results, warnings) for one donation."""
    warnings = []
    code = keys.normalize_upc(item.upc)
    if code is None:
        warnings.append(("KEY001", "the UPC is empty or is not 8, 12, 13, or 14 digits, "
                         "so the tool cannot match it by product code. Compare the name by hand."))
    elif not keys.check_digit_ok(code):
        warnings.append(("KEY002", "the UPC check digit is wrong. Check that the UPC was typed "
                         "correctly. The tool still used it."))
    lot = keys.normalize_lot(item.lot)
    best_by = keys.parse_best_by(item.best_by)
    brand = " ".join(item.brand.lower().split())
    item_words = keys.words(f"{item.brand} {item.description}")

    results = []
    for r in recalls:
        if r.closed and not include_closed:
            continue
        u = code is not None and code in r.codes
        l = lot is not None and lot in r.lots.tokens
        d = best_by is not None and (best_by in r.dates or (best_by.year, best_by.month) in r.months)
        n = bool(brand) and brand in r.brand_text and keys.jaccard(item_words, r.name_words) >= 0.5
        if u:
            level = HOLD if (l or d or not r.has_codes) else CHECK
        elif n:
            level = REVIEW
        else:
            continue  # lot alone or date alone never makes a result
        hit = [k for k, on in (("U", u), ("L", l), ("D", d), ("N", n)) if on]
        results.append(Result(row, item.item_id, level, r.recall_id, r.source, hit,
                              _message(level, item, r, l), r.recall_date, r.closed))
        if r.lots.has_range:
            warnings.append(("KEY003", f"recall {r.recall_id} lists a lot range. "
                             "The tool does not expand ranges. Check by hand."))
    # highest level first, then newest recall, then recall number
    results.sort(key=lambda x: (RANK[x.level],
                                -(x.recall_date.toordinal() if x.recall_date else 0),
                                x.recall_id))
    return results, warnings


def check_all(donations, fda, fsis, include_closed=False):
    """Check every donation. Return a Report (snapshots and age lines left empty)."""
    recalls = list(fda.recalls) + list(fsis.recalls)
    all_results, all_warnings = [], []
    counts = {HOLD: 0, CHECK: 0, REVIEW: 0}
    for row, item in enumerate(donations):
        results, warns = match_item(row, item, recalls, include_closed)
        all_results.extend(results)
        all_warnings.extend({"item_id": item.item_id, "code": c, "message": m}
                            for c, m in warns)
        if results:
            counts[results[0].level] += 1
    all_results.sort(key=lambda x: (RANK[x.level], x.item_id))  # stable sort
    counts["clear"] = len(donations) - counts[HOLD] - counts[CHECK] - counts[REVIEW]
    return Report(len(donations), fda.count, fsis.count, all_results, all_warnings,
                  counts, donations=list(donations))
