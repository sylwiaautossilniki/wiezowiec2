# Strażnik granicy zapisu (trójnóg, noga 1): apka ocenia i archiwizuje — NIGDY nie kasuje.
# Guziki czyszczenia danych z legacy świadomie NIE przechodzą (decyzja właścicielki).
import pathlib
import re

from app.store import PamieciowyStore

APP_DIR = pathlib.Path(__file__).resolve().parent.parent / "app"


def test_kod_apki_bez_operacji_kasowania():
    wzor = re.compile(r"\.delete\s*\(")
    winne = [p for p in APP_DIR.rglob("*.py") if wzor.search(p.read_text(encoding="utf-8"))]
    assert not winne, f"operacje kasowania w: {[str(p) for p in winne]}"


def test_store_nie_ma_metod_kasujacych():
    zakazane = [n for n in dir(PamieciowyStore) if "delete" in n.lower() or "usun" in n.lower()]
    assert not zakazane


def _store_z_rozmowa():
    s = PamieciowyStore()
    s.zasil("2026-08-12", "calls", [{"_id": "c1", "numer_zamowienia": "500001",
                                     "wynik": "do_oceny", "operator": "TELEFONIŚCI_DE"}])
    return s


def test_ocena_zmienia_tylko_dozwolone_pola():
    s = _store_z_rozmowa()
    s.ocen_rozmowe("2026-08-12", "c1", "ustalono_termin")
    (r,) = s.czytaj("2026-08-12", "calls")
    assert r["wynik"] == "ustalono_termin"
    assert r["efektywny"] is True
    assert r["ocena_reczna"] is True
    assert r["numer_zamowienia"] == "500001"  # reszta rekordu nietknięta


def test_archiwizacja_oznacza_nie_kasuje():
    s = _store_z_rozmowa()
    s.archiwizuj("2026-08-12", "c1")
    (r,) = s.czytaj("2026-08-12", "calls")
    assert r["wynik"] == "archiwum" and r["zarchiwizowane"] is True and r["efektywny"] is False
    assert len(s.czytaj("2026-08-12", "calls")) == 1  # rekord nigdy nie znika
