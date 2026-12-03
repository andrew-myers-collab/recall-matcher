"""Shared test helpers. Importing this module blocks the network for every test."""
import urllib.request
from datetime import date

from recallmatch.model import Donation, Snapshot
from recallmatch.parse import fda_record, fsis_record


def _no_network(*args, **kwargs):
    raise AssertionError("A test tried to use the network.")


urllib.request.urlopen = _no_network

UPC_A = "012345678905"   # valid UPC-A (check digit 5)


def donation(item_id="D-1", brand="Demo Farms", description="Peanut Butter Creamy 16 oz",
             upc=UPC_A, lot="", best_by=""):
    return Donation(item_id, brand, description, upc, lot, best_by)


def fda(num="F-1", code_info="", desc="Demo Farms Peanut Butter Creamy 16 oz",
        status="Ongoing", firm="Demo Farms", report_date="20260515"):
    return fda_record({"recall_number": num, "status": status, "classification": "Class II",
                       "recalling_firm": firm, "product_description": desc,
                       "code_info": code_info, "report_date": report_date})


def fsis(num="001-2026", title="", items="", active="True"):
    return fsis_record({"field_recall_number": num, "field_title": title,
                        "field_product_items": items, "field_active_notice": active,
                        "field_recall_classification": "Class I",
                        "field_recall_date": "2026-05-10"})


def snap(name, recalls, fetched=date(2026, 5, 30)):
    return Snapshot(name, name.lower() + ".json", recalls, fetched)
