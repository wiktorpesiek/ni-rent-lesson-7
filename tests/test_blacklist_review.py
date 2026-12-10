"""Dodatkowe testy czarnej listy wynikające z code review PR #2.

- brak pliku czarnej listy oznacza pustą listę, a nie błąd,
- duplikaty na liście: zwracany jest powód z pierwszego wpisu, a najemca
  pojawia się w wyniku find_blacklisted_tenants tylko raz,
- normalizacja nazw jest w jednej funkcji src.models.normalize_name.
"""
import json

from src.manager import Manager
from src.models import BlacklistEntry, Parameters, normalize_name


def test_missing_blacklist_file_returns_empty_list(tmp_path):
    assert BlacklistEntry.from_json_file(str(tmp_path / "nie_ma.json")) == []


def test_manager_with_missing_blacklist_file(tmp_path):
    manager = Manager(Parameters(blacklist_json_path=str(tmp_path / "nie_ma.json")))
    assert manager.blacklist == []
    assert manager.is_blacklisted("Jan Nowak") is False
    assert manager.find_blacklisted_tenants() == []


def test_duplicates_on_blacklist(tmp_path):
    path = tmp_path / "blacklist.json"
    path.write_text(json.dumps([
        {"name": "Adam Kowalski", "reason": "Pierwszy powód"},
        {"name": " adam kowalski ", "reason": "Drugi powód"},
    ], ensure_ascii=False), encoding="utf-8")
    manager = Manager(Parameters(blacklist_json_path=str(path)))

    assert manager.get_blacklist_reason("Adam Kowalski") == "Pierwszy powód"
    assert manager.find_blacklisted_tenants() == ['tenant-2']


def test_normalize_name():
    assert normalize_name("  jan KOWALSKI ") == normalize_name("Jan Kowalski")
    assert normalize_name("\tEwa Adamska\n") == "ewa adamska"
    assert normalize_name("Jan Nowak") != normalize_name("Jan Kowalski")
