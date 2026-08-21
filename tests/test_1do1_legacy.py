# UMOWA (koniec_gdy, pkt 2–3): strona pod /telefonistki ma te same sekcje, nagłówki, podpisy, pola,
# przyciski, rozwinięcia, metryki, opcje statusów i KOLUMNY tabel co zakładka „📞 Rejestr telefonów”
# w app.py Wieżowca — w tej samej kolejności. Wzorzec: tests/legacy/etykiety.json (wyciąg z legacy
# narzędziem tests/legacy_etykiety.py). Porównujemy z kilkoma wyrenderowanymi stanami strony, bo część
# etykiet pokazuje się tylko w pustym zakresie albo tylko przy konkretnych danych.
import json
import os
import re
from pathlib import Path

import pytest

from tests.pomoc import P, klient, magazyn_z_danymi, tekst_strony, ustaw

WZORZEC = json.loads((Path(__file__).parent / "legacy" / "etykiety.json").read_text(encoding="utf-8"))

# Gałąź martwa w legacy: `_oc_dni = list(_dni)` i odsiew `if _ds in _dni_set` → licznik „stare” jest
# zawsze 0, więc rozwinięcie 🧹 (z tabelą, CSV i 🗑️) nigdy się nie pokazuje. Przeniesione 1:1 (kod
# jest), ale nie da się go zobaczyć — ani w legacy, ani tu.
MARTWE_W_LEGACY = {
    "🧹 Rozmowy bez oceny spoza wybranych dni", "do przejrzenia",
    "Rozmowy spoza bieżącej pracy — starsze niż dzień przerobienia lub przerobione w innych dniach. "
    "Najczęściej historia wątku wciągnięta starym mechanizmem. NIE trzeba ich oceniać ani usuwać — "
    "nie liczą się do skuteczności. Usunięcie jest nieodwracalne.",
    "⬇️ CSV — stare zapisy",
    "Przejrzyj listę przed usunięciem. Zapisy z „POWIĄZANE ZE ZLECENIEM = NIE\" to odpowiedzi na "
    "prośby, których nie ma w rejestrze — zwykle historia wątku wciągnięta przy pierwszym otwarciu sprawy.",
    "🗑️ Usuń te", "zapisów",
    ("NR ZAMÓWIENIA", "GRUPA TELEFONISTEK", "OSOBA", "DATA ROZMOWY", "PRZEROBIONE DNIA", "KRAJ",
     "POWIĄZANE ZE ZLECENIEM"),
}


@pytest.fixture(scope="module")
def strony():
    """Cztery stany strony: bogaty (3 dni + szukaj + ostrzeżenie oceny), pusty, tylko d3, tylko d1."""
    bog = klient(magazyn_z_danymi(duzo=True))
    ustaw(bog, od="2026-08-19", do="2026-08-21", szukaj="377")
    # 💾 bez wybranego statusu → „Najpierw wybierz status.” (jak st.warning w legacy)
    bog.post(P + "/akcja", data={"akcja": "ocena:377256", "od": "2026-08-19", "do": "2026-08-21",
                                 "szukaj": "377", "oc_377256": "— wybierz status —"})
    bogaty = bog.get(P).text
    pusty = klient().get(P).text
    d3 = ustaw(klient(magazyn_z_danymi()), od="2026-08-19", do="2026-08-19").text
    d1 = ustaw(klient(magazyn_z_danymi()), od="2026-08-21", do="2026-08-21").text
    return {"bogaty": tekst_strony(bogaty), "pusty": tekst_strony(pusty),
            "d3": tekst_strony(d3), "d1": tekst_strony(d1), "html_bogaty": bogaty}


def _szukaj(tekst, e):
    if e["typ"] == "kolumny":
        return tekst.find("⟦KOL:" + "|".join(e["tekst"]) + "⟧")
    return tekst.find(e["tekst"])


def test_kazda_etykieta_legacy_jest_na_stronie(strony):
    brak = []
    for e in WZORZEC:
        if e["typ"] == "opcje":
            continue
        klucz = tuple(e["tekst"]) if isinstance(e["tekst"], list) else e["tekst"]
        if klucz in MARTWE_W_LEGACY:
            continue
        if all(_szukaj(strony[s], e) < 0 for s in ("bogaty", "pusty", "d3", "d1")):
            brak.append((e["lineno"], e["typ"], e["tekst"]))
    assert brak == [], f"etykiet z legacy brak na stronie: {brak}"


def test_kolejnosc_sekcji_jak_w_legacy(strony):
    """Nagłówki/podpisy/pola/przyciski obecne na bogatej stronie idą w kolejności kodu legacy;
    kolumny tabel i metryki muszą leżeć w swojej sekcji (za ostatnim nagłówkiem)."""
    t = strony["bogaty"]
    poz, poz_sekcji, zle = 0, 0, []
    for e in WZORZEC:
        if e["typ"] == "opcje":
            continue
        klucz = tuple(e["tekst"]) if isinstance(e["tekst"], list) else e["tekst"]
        if klucz in MARTWE_W_LEGACY:
            continue
        if e["typ"] in ("kolumny", "metryka"):
            i = t.find(("⟦KOL:" + "|".join(e["tekst"]) + "⟧") if e["typ"] == "kolumny" else e["tekst"],
                       poz_sekcji)
            if i < 0 and _szukaj(t, e) >= 0:
                zle.append((e["lineno"], e["tekst"], "poza swoją sekcją"))
            continue
        i = t.find(e["tekst"], poz)
        if i < 0:
            if t.find(e["tekst"]) >= 0 and e["typ"] != "pole":
                zle.append((e["lineno"], e["tekst"], "za wcześnie na stronie"))
            continue                       # etykieta innego stanu strony (np. pusty zakres)
        if e["typ"] == "pole":
            continue   # pola w st.columns legacy wypełnia w innej kolejności niż je widać (Kraj w 3. kolumnie)
        poz = i
        if e["typ"] in ("naglowek", "rozwiniecie"):
            poz_sekcji = i
    assert zle == [], f"kolejność inna niż w legacy: {zle}"


def test_opcje_statusow_oceny_1do1(strony):
    wz = next(e for e in WZORZEC if e["typ"] == "opcje")["tekst"]
    m = re.search(r'<select name="oc_377256"[^>]*>(.*?)</select>', strony["html_bogaty"], re.S)
    assert m, "brak selecta statusu dla sprawy 377256"
    opcje = re.findall(r"<option[^>]*>(.*?)</option>", m.group(1))
    import html as htmlmod
    assert [htmlmod.unescape(o) for o in opcje] == wz


def test_tabela_glowna_ma_kolumny_legacy_i_link_do_wpisu(strony):
    t = strony["bogaty"]
    assert "⟦KOL:NR ZAMÓWIENIA|WPIS|ZLECONO|OD KOGO|DO KOGO|PODJĘTE|CZY W TERMINIE|STATUS|UWAGI⟧" in t
    # LinkColumn(display_text=r"odp-(\d+)") → tekst linku to numer wpisu (zlecenie 377252 = post 9001)
    assert re.search(r'<a href="[^"]*#odp-9001"[^>]*>9001</a>', strony["html_bogaty"])


@pytest.mark.skipif(not os.environ.get("LEGACY_APP_PY"), reason="podaj LEGACY_APP_PY, żeby porównać z żywym legacy")
def test_wzorzec_jest_swiezy_wzgledem_legacy():
    from tests.legacy_etykiety import wyciagnij
    assert wyciagnij(os.path.expanduser(os.environ["LEGACY_APP_PY"])) == WZORZEC, \
        "legacy się zmieniło — odśwież tests/legacy/etykiety.json (python tests/legacy_etykiety.py)"
