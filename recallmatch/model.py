"""Plain data classes."""
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from . import keys

HOLD, CHECK, REVIEW = "HOLD", "CHECK", "REVIEW"
RANK = {HOLD: 0, CHECK: 1, REVIEW: 2}


@dataclass
class Donation:
    item_id: str
    brand: str = ""
    description: str = ""
    upc: str = ""
    lot: str = ""
    best_by: str = ""

    @property
    def label(self):
        return " ".join(f"{self.item_id} {self.brand} {self.description}".split())


class Recall:
    """One recall record with its keys worked out once."""

    def __init__(self, source, recall_id, text, name_text, classification="",
                 firm="", recall_date: Optional[date] = None, closed=False):
        self.source = source
        self.recall_id = recall_id
        self.classification = classification
        self.firm = firm
        self.recall_date = recall_date
        self.closed = closed
        self.text = text.upper()
        self.codes = keys.find_codes(self.text)
        self.lots = keys.find_lots(self.text)
        self.dates, self.months = keys.find_dates(self.text)
        self.name_words = keys.words(name_text)
        self.brand_text = " ".join(f"{firm} {name_text} {text}".lower().split())

    @property
    def has_codes(self):
        """True when the recall text names lots or dates."""
        return bool(self.lots.display or self.dates or self.months)


@dataclass
class Snapshot:
    name: str          # "FDA" or "FSIS"
    path: str
    recalls: list
    fetched: Optional[date] = None

    @property
    def count(self):
        return len(self.recalls)


@dataclass
class Result:
    row: int
    item_id: str
    level: str
    recall_id: str
    source: str
    keys: list
    message: str
    recall_date: Optional[date] = None
    closed: bool = False

    def to_dict(self):
        return {"item_id": self.item_id, "level": self.level,
                "recall_id": self.recall_id, "source": self.source,
                "keys": self.keys, "message": self.message}


@dataclass
class Report:
    checked: int
    fda_count: int
    fsis_count: int
    results: list
    warnings: list                      # dicts: item_id, code, message
    counts: dict                        # HOLD, CHECK, REVIEW, clear (items)
    snapshots: dict = field(default_factory=dict)
    age_lines: list = field(default_factory=list)
    donations: list = field(default_factory=list)
