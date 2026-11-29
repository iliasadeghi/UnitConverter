"""Tests for history, favorites and settings persistence."""

import csv

from core.settings import AppSettings, SettingsManager
from core.storage import Favorite, FavoritesStore, HistoryEntry, HistoryStore


def make_entry(category="Length", value=1.0):
    return HistoryEntry(category, value, "Metre (m)", "Foot (ft)", value * 3.28084)


# ------------------------------------------------------------------ history
def test_history_record_and_reload(tmp_path):
    path = tmp_path / "history.json"
    store = HistoryStore(path)
    store.record(make_entry(value=1))
    store.record(make_entry("Mass", 2))
    assert [e.value for e in store.entries] == [2, 1]      # newest first

    reloaded = HistoryStore(path)
    assert len(reloaded.entries) == 2
    assert reloaded.total_conversions == 2
    assert reloaded.entries[0].category == "Mass"


def test_history_cap_and_stats(tmp_path):
    store = HistoryStore(tmp_path / "h.json", max_entries=3)
    for i in range(5):
        store.record(make_entry("Length" if i < 4 else "Mass", i))
    assert len(store.entries) == 3
    assert store.total_conversions == 5                     # stats survive trimming
    assert store.most_used_category() == "Length"

    store.set_max_entries(1)
    assert len(store.entries) == 1


def test_history_not_saved_when_disabled(tmp_path):
    store = HistoryStore(tmp_path / "h.json")
    store.record(make_entry(), keep_in_history=False)
    assert store.entries == []
    assert store.total_conversions == 1


def test_history_delete_clear_filter(tmp_path):
    store = HistoryStore(tmp_path / "h.json")
    store.record(make_entry("Length", 1))
    store.record(make_entry("Mass", 2))
    store.record(make_entry("Mass", 3))

    assert len(store.filtered("Mass")) == 2
    assert len(store.filtered(None, "metre")) == 3
    assert len(store.filtered("Length", "zzz")) == 0

    victim = store.entries[0].id
    assert store.delete(victim)
    assert not store.delete(victim)
    assert len(store.entries) == 2

    store.clear()
    assert HistoryStore(tmp_path / "h.json").entries == []


def test_history_export_csv(tmp_path):
    store = HistoryStore(tmp_path / "h.json")
    store.record(make_entry(value=5))
    out = tmp_path / "out.csv"
    assert store.export_csv(out) == 1
    with open(out, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["Timestamp", "Category", "Value", "From", "Result", "To"]
    assert rows[1][1] == "Length" and float(rows[1][2]) == 5


def test_corrupt_history_file_starts_empty(tmp_path):
    path = tmp_path / "h.json"
    path.write_text("[[[", encoding="utf-8")
    assert HistoryStore(path).entries == []


# ---------------------------------------------------------------- favorites
def test_favorites(tmp_path):
    path = tmp_path / "fav.json"
    store = FavoritesStore(path)
    fav = Favorite("Length", "Metre (m)", "Foot (ft)")
    assert store.add(fav)
    assert not store.add(fav)                  # no duplicates
    assert FavoritesStore(path).contains(fav)  # persisted
    assert store.toggle(fav) is False
    assert store.items == []


# ----------------------------------------------------------------- settings
def test_settings_defaults_save_and_notify(tmp_path):
    path = tmp_path / "settings.json"
    manager = SettingsManager(path)
    assert manager.values == AppSettings()

    seen = []
    manager.subscribe(lambda name, value: seen.append((name, value)))
    manager.set("decimals", 7)
    manager.set("decimals", 7)                 # unchanged -> no second notification
    assert seen == [("decimals", 7)]
    assert SettingsManager(path).get("decimals") == 7


def test_settings_are_sanitized(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"decimals": 99, "ui_scaling": 10, "appearance": "Purple", '
                    '"scientific": "yes", "theme": "green"}', encoding="utf-8")
    manager = SettingsManager(path)
    assert manager.get("decimals") == 10        # clamped
    assert manager.get("ui_scaling") == 80      # clamped
    assert manager.get("appearance") == "System"
    assert manager.get("scientific") is True    # wrong type -> default
    assert manager.get("theme") == "green"      # valid value kept


def test_settings_reset(tmp_path):
    manager = SettingsManager(tmp_path / "s.json")
    manager.set("theme", "green")
    manager.set("live_conversion", False)
    seen = []
    manager.subscribe(lambda name, value: seen.append(name))
    manager.reset()
    assert manager.values == AppSettings()
    assert set(seen) == {"theme", "live_conversion"}
