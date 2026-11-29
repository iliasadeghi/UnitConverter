"""Saving and loading history and favorites as JSON files.

All files live in the user's data folder (see ``paths.data_dir``).
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
import uuid
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


def atomic_write_json(path: Path, data: Any) -> None:
    """Write JSON so the file is never left half-written.

    We first write to a temporary file in the same folder, then swap it in
    with ``os.replace``. The swap is atomic on Windows and Linux: other
    programs (and a crash) only ever see the old file or the complete new
    one, never a broken mix.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(temp_name, path)
    except BaseException:
        # Clean up the temp file if anything went wrong, then re-raise.
        try:
            os.remove(temp_name)
        except OSError:
            pass
        raise


def read_json(path: Path, default: Any) -> Any:
    """Read a JSON file, returning ``default`` if it's missing or corrupt."""
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------
@dataclass
class HistoryEntry:
    """One conversion the user did."""

    category: str
    value: float
    from_unit: str
    to_unit: str
    result: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def time_text(self) -> str:
        """Timestamp in a friendly format, e.g. ``2026-11-29 14:05``."""
        try:
            return datetime.fromisoformat(self.timestamp).strftime("%Y-%m-%d %H:%M")
        except ValueError:
            return self.timestamp

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HistoryEntry | None:
        """Build an entry from saved JSON; returns None if the data is broken."""
        try:
            return cls(category=str(data["category"]), value=float(data["value"]),
                       from_unit=str(data["from_unit"]), to_unit=str(data["to_unit"]),
                       result=float(data["result"]), timestamp=str(data["timestamp"]),
                       id=str(data.get("id") or uuid.uuid4().hex))
        except (KeyError, TypeError, ValueError):
            return None


class HistoryStore:
    """Past conversions (newest first) plus lifetime statistics.

    The statistics (total count, count per category) are kept separately
    from the list, so they stay correct even after old entries are trimmed
    or the history is cleared.
    """

    def __init__(self, path: Path, max_entries: int = 200) -> None:
        self.path = path
        self.max_entries = max_entries
        self.entries: list[HistoryEntry] = []
        self.total_conversions = 0
        self.category_counts: Counter[str] = Counter()
        self.load()

    def load(self) -> None:
        """Load history from disk (silently starts empty if the file is missing/corrupt)."""
        data = read_json(self.path, default={})
        if not isinstance(data, dict):
            data = {}
        raw_entries = data.get("entries", [])
        entries = [HistoryEntry.from_dict(item) for item in raw_entries if isinstance(item, dict)]
        self.entries = [entry for entry in entries if entry is not None]
        self.total_conversions = int(data.get("total_conversions", len(self.entries)) or 0)
        counts = data.get("category_counts", {})
        self.category_counts = Counter({str(k): int(v) for k, v in counts.items()}
                                       if isinstance(counts, dict) else {})

    def save(self) -> None:
        """Write history to disk."""
        atomic_write_json(self.path, {
            "total_conversions": self.total_conversions,
            "category_counts": dict(self.category_counts),
            "entries": [asdict(entry) for entry in self.entries],
        })

    def record(self, entry: HistoryEntry, keep_in_history: bool = True) -> None:
        """Count a conversion and (optionally) add it to the visible history list."""
        self.total_conversions += 1
        self.category_counts[entry.category] += 1
        if keep_in_history:
            self.entries.insert(0, entry)
            self.trim()
        self.save()

    def trim(self) -> None:
        """Drop the oldest entries beyond ``max_entries``."""
        if self.max_entries >= 0:
            del self.entries[self.max_entries:]

    def set_max_entries(self, max_entries: int) -> None:
        """Change the limit and immediately trim and save."""
        self.max_entries = max_entries
        self.trim()
        self.save()

    def delete(self, entry_id: str) -> bool:
        """Delete one entry by ID. Returns True if something was deleted."""
        before = len(self.entries)
        self.entries = [entry for entry in self.entries if entry.id != entry_id]
        if len(self.entries) != before:
            self.save()
            return True
        return False

    def clear(self) -> None:
        """Remove every entry (statistics are kept)."""
        self.entries.clear()
        self.save()

    def filtered(self, category: str | None = None, search: str = "") -> list[HistoryEntry]:
        """Return entries matching a category (None = all) and a search text."""
        needle = search.strip().lower()
        result = []
        for entry in self.entries:
            if category and entry.category != category:
                continue
            if needle:
                haystack = f"{entry.category} {entry.value} {entry.from_unit} {entry.to_unit} {entry.result}".lower()
                if needle not in haystack:
                    continue
            result.append(entry)
        return result

    def most_used_category(self) -> str | None:
        """The category converted most often, or None if nothing yet."""
        if not self.category_counts:
            return None
        return self.category_counts.most_common(1)[0][0]

    def export_csv(self, path: Path, entries: list[HistoryEntry] | None = None) -> int:
        """Write entries to a CSV file (opens nicely in Excel). Returns the row count.

        ``utf-8-sig`` adds a byte-order mark so Excel detects UTF-8 and shows
        symbols like "°C" and "m²" correctly.
        """
        rows = self.entries if entries is None else entries
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Timestamp", "Category", "Value", "From", "Result", "To"])
            for entry in rows:
                writer.writerow([entry.timestamp, entry.category, repr(entry.value),
                                 entry.from_unit, repr(entry.result), entry.to_unit])
        return len(rows)


# ---------------------------------------------------------------------------
# Favorites
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Favorite:
    """A saved unit pair, e.g. Length: Metre -> Foot."""

    category: str
    from_unit: str
    to_unit: str


class FavoritesStore:
    """A list of saved unit pairs without duplicates."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.items: list[Favorite] = []
        self.load()

    def load(self) -> None:
        """Load favorites from disk."""
        data = read_json(self.path, default=[])
        items: list[Favorite] = []
        if isinstance(data, list):
            for raw in data:
                try:
                    fav = Favorite(str(raw["category"]), str(raw["from_unit"]), str(raw["to_unit"]))
                except (KeyError, TypeError):
                    continue
                if fav not in items:
                    items.append(fav)
        self.items = items

    def save(self) -> None:
        """Write favorites to disk."""
        atomic_write_json(self.path, [asdict(fav) for fav in self.items])

    def contains(self, fav: Favorite) -> bool:
        """Return True if this pair is already a favorite."""
        return fav in self.items

    def add(self, fav: Favorite) -> bool:
        """Add a pair. Returns False if it was already there."""
        if fav in self.items:
            return False
        self.items.append(fav)
        self.save()
        return True

    def remove(self, fav: Favorite) -> bool:
        """Remove a pair. Returns False if it wasn't there."""
        if fav not in self.items:
            return False
        self.items.remove(fav)
        self.save()
        return True

    def toggle(self, fav: Favorite) -> bool:
        """Add the pair if missing, remove it if present. Returns True if it is now a favorite."""
        if self.contains(fav):
            self.remove(fav)
            return False
        self.add(fav)
        return True
