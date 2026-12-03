"""Command line: check, holdlist, fetch, age, demo."""
import argparse
import sys
from datetime import date
from pathlib import Path

from . import fetch as fetch_mod
from .match import check_all
from .output import FORMATS, hold_list, summary_line
from .parse import DataError, load_donations, load_fda, load_fsis

DEFAULT_FDA = "snapshots/fda_food_enforcement.json"
DEFAULT_FSIS = "snapshots/fsis_recalls.json"
STALE_DAYS = 7
ROOT = Path(__file__).resolve().parent.parent


def today():
    return date.today()


def _age_days(snap, now):
    return (now - snap.fetched).days if snap.fetched else None


def stale_line(snaps, now):
    """The warning line for old data, or an empty list."""
    ages = [_age_days(s, now) for s in snaps]
    known = [a for a in ages if a is not None]
    if known and max(known) > STALE_DAYS:
        return [f"The recall data is {max(known)} days old. "
                "Refresh it before you rely on this check."]
    if len(known) < len(ages):
        return ["The age of the recall data is unknown. "
                "Refresh it before you rely on this check."]
    return []


def snapshot_info(snap, now):
    return {"file": snap.path,
            "fetched": snap.fetched.isoformat() if snap.fetched else None,
            "records": snap.count, "age_days": _age_days(snap, now)}


def build_report(donation, fda_path, fsis_path, include_closed, now):
    fda, fsis = load_fda(fda_path), load_fsis(fsis_path)
    rep = check_all(load_donations(donation), fda, fsis, include_closed)
    rep.age_lines = stale_line([fda, fsis], now)
    rep.snapshots = {"fda": snapshot_info(fda, now), "fsis": snapshot_info(fsis, now)}
    return rep


def _exit_code(rep):
    return 1 if rep.results else 0


def _emit(text, rep, fmt, out):
    """Write the report. Age lines go to stderr when the format is csv or json."""
    if fmt != "text" and rep.age_lines:
        print("\n".join(rep.age_lines), file=sys.stderr)
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"Report written to {out}.")
        print(summary_line(rep))
    else:
        sys.stdout.write(text)


def cmd_check(args):
    rep = build_report(args.donation, args.fda, args.fsis, args.include_closed, today())
    _emit(FORMATS[args.format](rep), rep, args.format, args.out)
    return _exit_code(rep)


def cmd_holdlist(args):
    rep = build_report(args.donation, args.fda, args.fsis, args.include_closed, today())
    _emit(hold_list(rep), rep, "text", args.out)
    return _exit_code(rep)


def cmd_age(args):
    now = date.fromisoformat(args.today)
    snaps = [load_fda(args.fda), load_fsis(args.fsis)]
    for s in snaps:
        age = _age_days(s, now)
        when = f"fetched {s.fetched}, {age} days old" if age is not None else "fetch date unknown"
        print(f"{s.name} snapshot: {when}.")
    for line in stale_line(snaps, now):
        print(line)
    return 0


def cmd_fetch(args):
    return fetch_mod.fetch_all(args.out, args.days, today())


def cmd_demo(args):
    snaps = ROOT / "snapshots"
    fda_path, fsis_path = snaps / "fda_food_enforcement.json", snaps / "fsis_recalls.json"
    now = load_fda(fda_path).fetched or today()   # the demo data never looks old
    rep = build_report(ROOT / "donation_sample.csv", fda_path, fsis_path, False, now)
    print("Demo: bundled synthetic data. Real recalls are not used.\n")
    sys.stdout.write(FORMATS["text"](rep))
    return 0  # the demo always succeeds


def build_parser():
    p = argparse.ArgumentParser(prog="recallmatch",
                                description="Compare donated food with saved recall data.")
    sub = p.add_subparsers(dest="command", required=True)

    def snap_args(sp):
        sp.add_argument("--fda", default=DEFAULT_FDA, help="FDA snapshot file")
        sp.add_argument("--fsis", default=DEFAULT_FSIS, help="USDA FSIS snapshot file")

    c = sub.add_parser("check", help="check a donation list")
    c.add_argument("donation")
    snap_args(c)
    c.add_argument("--format", choices=sorted(FORMATS), default="text")
    c.add_argument("--out")
    c.add_argument("--include-closed", action="store_true")
    c.set_defaults(func=cmd_check)

    h = sub.add_parser("holdlist", help="print the one-page hold list")
    h.add_argument("donation")
    snap_args(h)
    h.add_argument("--out")
    h.add_argument("--include-closed", action="store_true")
    h.set_defaults(func=cmd_holdlist)

    f = sub.add_parser("fetch", help="download the public recall data")
    f.add_argument("--out", default="snapshots")
    f.add_argument("--days", type=int, default=365)
    f.set_defaults(func=cmd_fetch)

    a = sub.add_parser("age", help="show how old the snapshots are")
    snap_args(a)
    a.add_argument("--today", required=True, metavar="YYYY-MM-DD")
    a.set_defaults(func=cmd_age)

    d = sub.add_parser("demo", help="run the bundled demo")
    d.set_defaults(func=cmd_demo)
    return p


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
        return args.func(args)
    except SystemExit as exc:       # argparse exits 2 on a usage error
        return exc.code if isinstance(exc.code, int) else 0
    except (DataError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

