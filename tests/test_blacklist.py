"""Testy funkcjonalne: czarna lista najemców.

Perspektywa zarządcy: przed podpisaniem umowy (albo przy przeglądzie obecnych
najemców) chcę sprawdzić, czy dana osoba jest na czarnej liście i z jakiego
powodu.

KONTRAKT (wszystko, czego wymagają poniższe testy):

1. Model ``src.models.BlacklistEntry(BaseModel)``:
   - pola ``name: str`` i ``reason: str``, oba wymagane. Brak ``reason``
     powoduje ``pydantic.ValidationError``.
   - metoda statyczna ``BlacklistEntry.from_json_file(path) -> list[BlacklistEntry]``.
     Plik JSON jest listą obiektów ``{"name": ..., "reason": ...}``. Pusta
     lista ``[]`` daje ``[]``. Plik czytamy w UTF-8 (polskie znaki).

2. ``src.models.Parameters`` ma pole ``blacklist_json_path: str`` z domyślną
   wartością ``'data/blacklist.json'``. Plik ``data/blacklist.json`` istnieje
   w repozytorium i zawiera poprawną listę JSON.

3. ``src.manager.Manager``:
   - ``self.blacklist: list[BlacklistEntry]`` jest wczytywana w ``load_data()``
     z ``parameters.blacklist_json_path``.
   - ``is_blacklisted(name: str) -> bool``: True, jeśli osoba jest na liście.
     Porównanie ignoruje wielkość liter i białe znaki na początku i końcu,
     np. ``"  jan KOWALSKI "`` pasuje do wpisu ``"Jan Kowalski"``.
   - ``get_blacklist_reason(name: str) -> str | None``: powód z wpisu (ta sama
     normalizacja nazwy) albo ``None``, gdy osoby nie ma na liście.
   - ``find_blacklisted_tenants() -> list[str]``: KLUCZE najemców z
     ``self.tenants`` (np. ``'tenant-2'``), których ``name`` jest na czarnej
     liście, w kolejności występowania w ``self.tenants``. ``[]``, gdy nikt.

4. Przy pustej czarnej liście ``is_blacklisted`` zwraca False dla każdego,
   a ``find_blacklisted_tenants`` zwraca ``[]``.

Najemcy w domyślnych danych (data/tenants.json): tenant-1 Jan Nowak,
tenant-2 Adam Kowalski, tenant-3 Ewa Adamska.
"""
import json
import os

import pytest
from pydantic import ValidationError

from src.manager import Manager
from src.models import BlacklistEntry, Parameters


def _write_blacklist(tmp_path, entries) -> str:
    path = tmp_path / "blacklist.json"
    path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return str(path)


@pytest.fixture
def manager_with_blacklist(tmp_path):
    path = _write_blacklist(tmp_path, [
        {"name": "Jan Kowalski", "reason": "Zaległości w czynszu"},
        {"name": "Adam Kowalski", "reason": "Zniszczenie mieszkania"},
    ])
    return Manager(Parameters(blacklist_json_path=path))


@pytest.fixture
def manager_with_empty_blacklist(tmp_path):
    path = _write_blacklist(tmp_path, [])
    return Manager(Parameters(blacklist_json_path=path))


def test_default_blacklist_smoke():
    params = Parameters()
    assert params.blacklist_json_path == 'data/blacklist.json'
    assert os.path.isfile(params.blacklist_json_path)

    manager = Manager(params)
    assert isinstance(manager.blacklist, list)
    assert all(isinstance(entry, BlacklistEntry) for entry in manager.blacklist)


def test_blacklist_entry_from_json_file(tmp_path):
    path = _write_blacklist(tmp_path, [
        {"name": "Jan Kowalski", "reason": "Zaległości w czynszu"},
        {"name": "Zofia Wiśniewska", "reason": "Hałas"},
    ])
    entries = BlacklistEntry.from_json_file(path)

    assert len(entries) == 2
    assert entries[0] == BlacklistEntry(name="Jan Kowalski", reason="Zaległości w czynszu")
    assert entries[1].name == "Zofia Wiśniewska"


def test_manager_loads_blacklist(manager_with_blacklist):
    assert len(manager_with_blacklist.blacklist) == 2
    assert manager_with_blacklist.blacklist[0].name == "Jan Kowalski"


def test_person_on_blacklist(manager_with_blacklist):
    assert manager_with_blacklist.is_blacklisted("Jan Kowalski") is True


def test_person_not_on_blacklist(manager_with_blacklist):
    assert manager_with_blacklist.is_blacklisted("Ewa Adamska") is False
    assert manager_with_blacklist.is_blacklisted("Jan") is False


def test_blacklist_ignores_case_and_surrounding_whitespace(manager_with_blacklist):
    assert manager_with_blacklist.is_blacklisted("  jan KOWALSKI ") is True
    assert manager_with_blacklist.is_blacklisted("ADAM KOWALSKI") is True
    assert manager_with_blacklist.get_blacklist_reason("  jan kowalski\t") == "Zaległości w czynszu"


def test_blacklist_reason(manager_with_blacklist):
    assert manager_with_blacklist.get_blacklist_reason("Adam Kowalski") == "Zniszczenie mieszkania"
    assert manager_with_blacklist.get_blacklist_reason("Ewa Adamska") is None


def test_find_blacklisted_tenants(manager_with_blacklist):
    assert manager_with_blacklist.find_blacklisted_tenants() == ['tenant-2']


def test_find_blacklisted_tenants_keeps_tenants_order(tmp_path):
    path = _write_blacklist(tmp_path, [
        {"name": "ewa adamska", "reason": "Powód A"},
        {"name": "Jan Nowak", "reason": "Powód B"},
    ])
    manager = Manager(Parameters(blacklist_json_path=path))
    assert manager.find_blacklisted_tenants() == ['tenant-1', 'tenant-3']


def test_empty_blacklist(manager_with_empty_blacklist):
    assert manager_with_empty_blacklist.blacklist == []
    assert manager_with_empty_blacklist.is_blacklisted("Jan Nowak") is False
    assert manager_with_empty_blacklist.is_blacklisted("") is False
    assert manager_with_empty_blacklist.get_blacklist_reason("Jan Nowak") is None
    assert manager_with_empty_blacklist.find_blacklisted_tenants() == []


def test_blacklist_entry_requires_reason():
    with pytest.raises(ValidationError):
        BlacklistEntry(name="Jan Kowalski")


def test_blacklist_file_entry_without_reason_is_rejected(tmp_path):
    path = _write_blacklist(tmp_path, [{"name": "Jan Kowalski"}])
    with pytest.raises(ValidationError):
        BlacklistEntry.from_json_file(path)
