"""Make the synthetic sample data. Run from the project folder:

    python scripts/make_fixtures.py

It writes snapshots/fda_food_enforcement.json, snapshots/fsis_recalls.json,
and donation_sample.csv. All names, codes, and dates are made up.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FETCHED = "2026-05-30"


def upc(base11):
    """12-digit UPC-A from 11 digits, with a valid check digit."""
    total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(base11)))
    return base11 + str((10 - total % 10) % 10)


def spaced(code):
    return f"{code[0]} {code[1:6]} {code[6:11]} {code[11]}"


def bad(code):
    """Same code with a wrong check digit."""
    return code[:-1] + str((int(code[-1]) + 1) % 10)


U = {n: upc(f"0999{n:07d}") for n in range(1, 40)}
U_JAM, U_FLOUR, U_PANCAKE, U_GRANOLA, U_SOUP = U[1], U[2], U[3], U[4], bad(U[5])


def fda(num, firm, desc, code_info, status="Ongoing", cls="Class II", date="20260515"):
    return {"recall_number": f"F-{num:04d}-2026", "status": status, "classification": cls,
            "recalling_firm": firm, "product_description": desc, "code_info": code_info,
            "reason_for_recall": "Synthetic reason for the demo.", "report_date": date}


FDA = [
    fda(1, "Demo Farms", "Demo Farms Peanut Butter Creamy 16 oz jar",
        "Lot L2207; UPC 012345678905; Best By 03/01/2027", date="20260515"),
    fda(2, "Sample Mills", "Sample Mills Whole Wheat Flour 5 lb bag",
        f"Lot M0001; UPC 00{U_FLOUR}; Best By 06/15/2027", date="20260518"),
    fda(3, "Demo Farms", "Demo Farms Strawberry Jam 12 oz",
        f"Lots L3301, L3302; UPC {U_JAM}", date="20260520"),
    fda(4, "Sample Mills", "Sample Mills Pancake Mix 32 oz box",
        f"Lot L100-L120; UPC {U_PANCAKE}", date="20260521", cls="Class I"),
    fda(5, "Demo Farms", "Demo Farms Granola Bars 8 ct",
        f"Lot L5500; UPC {U_GRANOLA}; Best By AUG 2027", status="Terminated", date="20260301"),
    fda(6, "Sample Mills", "Sample Mills Rice Crackers 7 oz",
        f"Lot L2207; UPC {U[6]}; Best By 2027-03-01", date="20260522"),
    fda(7, "Demo Farms", "Demo Farms Tomato Sauce 24 oz",
        f"Lot T7001 and T7002; UPC {U[7]}; Best By MAR 15 2027", date="20260523"),
    fda(8, "Sample Mills", "Sample Mills Oat Cereal 12 oz",
        f"Batch O8800/O8801; UPC {U[8]}; Best By 11/30/27", date="20260524"),
    fda(9, "Demo Farms", "Demo Farms Apple Juice 64 oz",
        f"L#J9100; UPC {U[9]}", date="20260525", cls="Class III"),
    fda(10, "Sample Mills", "Sample Mills Corn Muffin Mix 15 oz",
        f"Codes: C1010, C1011; UPC {U[10]}; Best By 12/01/2027", date="20260526"),
    fda(11, "Demo Farms", "Demo Farms Pickles 32 oz",
        f"Lot P1111; UPC {U[11]}", date="20260527"),
    fda(12, "Sample Mills", "Sample Mills Brown Rice 2 lb",
        f"Lot R1212; UPC {U[12]}; Best By JANUARY 2028", date="20260528"),
]


def fsis(num, title, items, active="True", cls="Class I", date="2026-05-10", **extra):
    rec = {"field_recall_number": f"{num:03d}-2026", "field_title": title,
           "field_product_items": items, "field_recall_classification": cls,
           "field_recall_reason": "Synthetic reason for the demo.",
           "field_recall_date": date, "field_active_notice": active}
    rec.update(extra)
    return rec


FSIS = [
    fsis(1, "Demo Farms Recalls Chicken Noodle Soup Products",
         f"Demo Farms Chicken Noodle Soup 14 oz can. UPC {U_SOUP}."),
    fsis(2, "Sample Mills Recalls Frozen Beef Dumplings", "", cls="Class II", date="2026-05-12"),
    fsis(3, "Demo Farms Recalls Turkey Sausage Products", f"Turkey sausage. UPC {U[20]}.",
         active="False", date="2026-04-02"),
    fsis(4, "Example Foods Recalls Pork Tamales", f"UPC {U[21]}; Lot T220", date="2026-05-14"),
    fsis(5, "Example Foods Recalls Ham Slices",
         f"<p>Sliced ham.</p><p>UPC {U[22]}</p>", date="2026-05-16", field_extra_note="ignored"),
    {"field_recall_number": "006-2026", "field_title": "Example Foods Recalls Meatballs",
     "field_product_items": "", "field_active_notice": "True"},   # many keys missing
]

DONATIONS = [
    # item_id, brand, description, upc, lot, best_by
    ("D-001", "Demo Farms", "Peanut Butter Creamy 16 oz", "0 12345 67890 5", "L2207", "2027-03-01"),
    ("D-002", "Sample Mills", "Whole Wheat Flour 5 lb", U_FLOUR, "Q555", "2027-06-15"),
    ("D-003", "Demo Farms", "Chicken Noodle Soup 14 oz", U_SOUP, "S900", ""),
    ("D-004", "Demo Farms", "Strawberry Jam 12 oz", U_JAM, "L4400", "2027-01-10"),
    ("D-005", "Sample Mills", "Pancake Mix 32 oz", U_PANCAKE, "", ""),
    ("D-006", "Sample Mills", "Frozen Beef Dumplings 10 oz", "12345", "", ""),
    ("D-007", "Demo Farms", "Granola Bars 8 ct", U_GRANOLA, "L5500", "2027-08-10"),
    ("D-008", "Acme Pantry", "Oat Bran 18 oz", U[30], "A100", "2027-02-01"),
    ("D-009", "Acme Pantry", "Tuna Chunk Light 5 oz", U[31], "A101", "2027-04-01"),
    ("D-010", "Acme Pantry", "Chocolate Chips 12 oz", U[32], "L2207", ""),
    ("D-011", "Example Foods", "Black Beans 15 oz", U[33], "", "2027-03-01"),
    ("D-012", "Example Foods", "Diced Tomatoes 14 oz", U[34], "E201", "2027-05-05"),
    ("D-013", "Example Foods", "Green Beans 15 oz", U[35], "E202", "2027-05-06"),
    ("D-014", "Acme Pantry", "Spaghetti 16 oz", U[36], "A102", "2027-07-01"),
    ("D-015", "Acme Pantry", "Macaroni 16 oz", U[37], "A103", "2027-07-02"),
    ("D-016", "Example Foods", "Corn 15 oz", U[38], "E203", "2027-09-09"),
    ("D-017", "Acme Pantry", "Raisins 12 oz", U[39], "A104", "2027-10-10"),
    ("D-018", "Acme Pantry", "Brown Sugar 2 lb", spaced(upc("09998000018")), "A105", ""),
    ("D-019", "Example Foods", "Peas 15 oz", upc("09998000019"), "E204", ""),
    ("D-020", "Acme Pantry", "Honey 12 oz", upc("09998000020"), "", ""),
]


def main():
    snaps = ROOT / "snapshots"
    snaps.mkdir(exist_ok=True)
    fda_doc = {"meta": {"last_updated": "2026-05-28"}, "fetched": FETCHED, "results": FDA}
    fsis_doc = {"fetched": FETCHED, "results": FSIS}
    (snaps / "fda_food_enforcement.json").write_text(json.dumps(fda_doc, indent=1) + "\n")
    (snaps / "fsis_recalls.json").write_text(json.dumps(fsis_doc, indent=1) + "\n")
    with open(ROOT / "donation_sample.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["item_id", "brand", "description", "upc", "lot", "best_by"])
        w.writerows(DONATIONS)
    print(f"Wrote {len(FDA)} FDA, {len(FSIS)} FSIS records and {len(DONATIONS)} donations.")


if __name__ == "__main__":
    main()
