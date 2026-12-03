"""Text, CSV, JSON, and hold-list output."""
import csv
import io
import json

from .model import CHECK, HOLD, REVIEW

CLOSING = "A clear result only means no match in the saved data."


def summary_line(rep):
    c = rep.counts
    return (f"Checked {rep.checked} items against {rep.fda_count} FDA and "
            f"{rep.fsis_count} USDA recalls. HOLD {c[HOLD]}, CHECK {c[CHECK]}, "
            f"REVIEW {c[REVIEW]}, clear {c['clear']}.")


def text_report(rep):
    lines = list(rep.age_lines)
    lines += [summary_line(rep), ""]
    lines += [r.message for r in rep.results]
    if rep.warnings:
        lines += ["", "Notes:"]
        lines += [f"NOTE {w['item_id']} {w['code']}: {w['message']}" for w in rep.warnings]
    lines += ["", CLOSING]
    return "\n".join(lines) + "\n"


def csv_report(rep):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["item_id", "level", "recall_id", "source", "keys", "message"])
    for r in rep.results:
        w.writerow([r.item_id, r.level, r.recall_id, r.source, "".join(r.keys), r.message])
    return buf.getvalue()


def json_report(rep):
    doc = {
        "checked": rep.checked,
        "snapshots": rep.snapshots,
        "results": [r.to_dict() for r in rep.results],
        "warnings": rep.warnings,
        "summary": {k: rep.counts[k] for k in (HOLD, CHECK, REVIEW, "clear")},
        "note": CLOSING,
    }
    return json.dumps(doc, indent=2) + "\n"


def hold_list(rep):
    """One page for the shelf team: HOLD items only, one line per item."""
    by_row = {}
    for r in rep.results:
        if r.level == HOLD:
            by_row.setdefault(r.row, []).append(r)
    lines = list(rep.age_lines)
    lines += ["HOLD LIST: do not put these items on the shelf", ""]
    if not by_row:
        lines.append("No items to hold.")
    for row, results in sorted(by_row.items(), key=lambda kv: rep.donations[kv[0]].item_id):
        d = rep.donations[row]
        recalls = ", ".join(f"{r.recall_id} ({r.source})" for r in results)
        lines.append(f"[ ] {d.item_id}  {d.brand} {d.description}".rstrip())
        lines.append(f"    lot {d.lot or '-'}  best by {d.best_by or '-'}  recall {recalls}")
    lines += ["", "Ask the coordinator about every item on this list.", CLOSING]
    return "\n".join(lines) + "\n"


FORMATS = {"text": text_report, "csv": csv_report, "json": json_report}
