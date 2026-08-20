# Test trójnogu (zatwierdzony przez właścicielkę 2026-08-20):
# „ma być tak jak w obecnej zakładce — sprawdź po czym łączy".
# Wzorzec: kanoniczny app.py legacy (żywy Wieżowiec TEST), blok tab_telefony.
# Oczekiwane wartości policzone RĘCZNIE z definicji legacy — nie z uruchomienia kodu.
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.silnik.rdzen import przelicz, biz_min

TZ = ZoneInfo("Europe/Warsaw")
DNI = ["2026-08-12", "2026-08-13"]  # środa-czwartek
TERAZ = datetime(2026, 8, 14, 12, 0, tzinfo=TZ)  # piątek 12:00


def _rekordy():
    deleg = [
        # Z1 — zlecenie z odpowiedzią telefonistki POD wpisem (reguła 1: zlecenie_post_id)
        {"_dzien": "2026-08-12", "_id": "d1", "numer_zamowienia": "500001", "typ": "zlecenie",
         "id_postu": "9001", "godzina": "10:00", "zlecil": "kasia",
         "do_kogo": "Telefoniści_DE", "grupa": "DE", "tresc": "Zamówienie: 500001 — delegacja telefonu"},
        # Z1b — DRUGIE zlecenie tej samej sprawy, wcześniejsze niż odpowiedź C1:
        # odpowiedź wisząca pod wpisem 9001 NIE może domknąć wpisu 9007 (reguła 1 na ostro)
        {"_dzien": "2026-08-12", "_id": "d1b", "numer_zamowienia": "500001", "typ": "zlecenie",
         "id_postu": "9007", "godzina": "11:30", "zlecil": "renata",
         "do_kogo": "Telefoniści_DE", "grupa": "DE", "tresc": "Zamówienie: 500001 — ponowna delegacja"},
        # Z2 — zlecenie POWSTAŁE PO nieudanym telefonie operatora (reguła 2: zlec_po_tel)
        {"_dzien": "2026-08-12", "_id": "d2", "numer_zamowienia": "500002", "typ": "zlecenie",
         "id_postu": "9002", "godzina": "09:31", "zlecil": "marek",
         "do_kogo": "Telefoniści_DE", "grupa": "DE", "tresc": "Zamówienie: 500002 — kolejna próba"},
        # Z3 — zlecenie, do którego jest stara rozmowa BEZ numerów wpisów (reguła 4: po numerze)
        {"_dzien": "2026-08-12", "_id": "d3", "numer_zamowienia": "500003", "typ": "zlecenie",
         "id_postu": "9003", "godzina": "11:00", "zlecil": "ola",
         "do_kogo": "Telefoniści_DE", "grupa": "DE", "tresc": "Zamówienie: 500003 — delegacja telefonu"},
        # P4 — OSIEROCONE podbicie bota (reguła 5: własny wiersz mimo braku korzenia)
        {"_dzien": "2026-08-13", "_id": "d4", "numer_zamowienia": "500004", "typ": "ponaglenie",
         "id_postu": "9004", "godzina": "08:30", "zlecil": "chatoszturek (automat)", "bot": True,
         "do_kogo": "Telefoniści_DE", "grupa": "DE", "tresc": "Zamówienie: 500004 — ponowienie"},
    ]
    calls = [
        # C1 — odpowiedź telefonistki pod wpisem 9001
        {"_dzien": "2026-08-12", "_id": "c1", "numer_zamowienia": "500001",
         "zrodlo": "telefonista_zewn", "operator": "TELEFONIŚCI_DE", "osoba": "anna",
         "grupa": "DE", "godzina": "12:30", "wynik": "ustalono_termin", "zlecenie_post_id": "9001"},
        # T2 — telefon operatora, który WYWOŁAŁ wpis 9002 (nie może być jego wykonaniem)
        {"_dzien": "2026-08-12", "_id": "c2", "numer_zamowienia": "500002",
         "zrodlo": "operator_dzwoniacy", "operator": "marek", "grupa": "DE",
         "godzina": "09:30", "wynik": "nieodebral", "zlec_po_tel": "9002"},
        # C3 — telefon operatora z woreczka BEZ żadnych numerów wpisów
        {"_dzien": "2026-08-12", "_id": "c3", "numer_zamowienia": "500003",
         "zrodlo": "operator_dzwoniacy", "operator": "piotr", "grupa": "DE",
         "godzina": "14:00", "wynik": "zwrot"},
        # C5 — zły numer: widoczny w logu, ale POZA liczbami i POZA wiązaniem
        {"_dzien": "2026-08-13", "_id": "c5", "numer_zamowienia": "500001",
         "zrodlo": "telefonista_zewn", "operator": "TELEFONIŚCI_DE", "osoba": "ewa",
         "grupa": "DE", "godzina": "09:00", "wynik": "zly_numer", "zlecenie_post_id": "9001"},
    ]
    obsada = [
        {"_dzien": "2026-08-12", "_id": "o1", "operator": "marek", "grupa": "DE",
         "dzwoni": True, "jezyki": ["DE"], "od_godziny": "08:00", "dzien": "2026-08-12"},
    ]
    return deleg, calls, obsada


@pytest.fixture()
def wynik():
    deleg, calls, obsada = _rekordy()
    return przelicz(DNI, calls, deleg, obsada, teraz=TERAZ)


def _wiersz(wynik, nr):
    w = [r for r in wynik["wiersze"] if r["NR ZAMÓWIENIA"] == nr]
    assert w, f"brak wiersza dla {nr}"
    return w


def test_minuty_robocze():
    # 9-17 pon-pt; 12.08 10:00 -> 12.08 12:30 = 150 min
    a = datetime(2026, 8, 12, 10, 0, tzinfo=TZ)
    b = datetime(2026, 8, 12, 12, 30, tzinfo=TZ)
    assert biz_min(a, b) == 150
    # przez noc i weekend: pt 16:00 -> pn 10:00 = 60 + 60
    a = datetime(2026, 8, 14, 16, 0, tzinfo=TZ)
    b = datetime(2026, 8, 17, 10, 0, tzinfo=TZ)
    assert biz_min(a, b) == 120


def test_regula_1_odpowiedz_pod_wpisem(wynik):
    w1 = _wiersz(wynik, "500001")
    assert len(w1) == 2  # dwa wpisy sprawy = dwa wiersze
    (z1,) = [r for r in w1 if "id=9001" in r["WPIS"]]
    assert z1["STATUS"] == "USTALONO TERMIN"
    assert z1["CZY W TERMINIE"] == "✅ +2h 30min"
    # łańcuch ruchów WŁASNEJ sprawy (w legacy bug: numer z poprzedniej pętli)
    assert "TELEFONIŚCI_DE / anna · 12:30 (USTALONO TERMIN)" in z1["PODJĘTE"]
    # zły numer (C5, ewa) nie może zostać „najnowszą odpowiedzią"
    assert "ewa" not in z1["PODJĘTE"] and "ZŁY NUMER" not in z1["STATUS"]
    # odpowiedź spod wpisu 9001 NIE domyka drugiego wpisu 9007, choć jest późniejsza
    (z1b,) = [r for r in w1 if "id=9007" in r["WPIS"]]
    assert z1b["CZY W TERMINIE"] == "⏳ czeka"
    assert z1b["STATUS"] == ""
    assert "brak telefonu" in z1b["UWAGI"]


def test_regula_2_telefon_wywolujacy(wynik):
    (z2,) = _wiersz(wynik, "500002")
    # telefon marka WYWOŁAŁ wpis — nie jest jego wykonaniem…
    assert z2["CZY W TERMINIE"] == "⏳ czeka"
    # …ale jest widoczny jako początek ciągu ruchów
    assert z2["PODJĘTE"].startswith("📞 SESJA — marek · 09:30")
    assert "⏳ czeka" in z2["PODJĘTE"]
    assert "przeterminowane" in z2["UWAGI"]
    # i nie tworzy OSOBNEGO wiersza (jest wchłonięty przez zlecenie)
    assert len(_wiersz(wynik, "500002")) == 1


def test_regula_4_awaryjnie_po_numerze(wynik):
    w3 = _wiersz(wynik, "500003")
    zlec = [r for r in w3 if r["DO KOGO"] == "Telefoniści_DE"]
    assert zlec and zlec[0]["STATUS"] == "ZWROT TOWARU"
    assert zlec[0]["CZY W TERMINIE"] == "✅ +3h 0min"
    # telefon operatora bez wpisu ma też własny wiersz sesyjny (jak w zakładce)
    sesja = [r for r in w3 if r["DO KOGO"] == "— telefon bez wpisu"]
    assert len(sesja) == 1


def test_regula_5_osierocone_podbicie(wynik):
    (p4,) = _wiersz(wynik, "500004")
    assert "podbicie" in p4["UWAGI"]
    assert p4["CZY W TERMINIE"] == "⏳ czeka"
    assert p4["PODJĘTE"] == "⏳ czeka na aktualizację"


def test_podsumowanie_osobowe(wynik):
    os_ = {r["KTO"]: r for r in wynik["osoby"]}
    anna = os_["TELEFONIŚCI_DE / anna"]
    assert (anna["TELEFONY"], anna["KURIER"], anna["SKUTECZNOŚĆ"]) == (1, 1, "100%")
    assert anna["TYP"] == "telefonistka"
    marek = os_["marek"]
    assert (marek["TELEFONY"], marek["NIEODEBRANE"], marek["SKUTECZNOŚĆ"]) == (1, 1, "0%")
    assert marek["ZLECIŁ"] == 1
    assert marek["TYP"] == "dzwoniący (1 dzień)"
    piotr = os_["piotr"]
    # zwrot: kategoria NIEEFEKTYWNE, ale wliczany do skuteczności — jak w zakładce
    assert (piotr["NIEEFEKTYWNE"], piotr["SKUTECZNOŚĆ"]) == (1, "100%")
    assert piotr["TYP"] == "operator"
    kasia = os_["kasia"]
    assert (kasia["TELEFONY"], kasia["ZLECIŁ"], kasia["SKUTECZNOŚĆ"]) == (0, 1, "—")
    # ewa (zły numer) nie istnieje w podsumowaniu
    assert not any("ewa" in k for k in os_)


def test_telefony_do_zlecen(wynik):
    tz_ = {r["KTO"]: r for r in wynik["telefony_do_zlecen"]}
    assert tz_["TELEFONIŚCI_DE / anna"]["TERMIN"] == 1
    # telefon-wywołujący POLICZONY (poprawka z żywej zakładki)
    assert tz_["marek"]["NIEODEBRANE"] == 1
    # rozmowa bez numerów wpisów dopasowana zapasowo po numerze zamówienia
    assert tz_["piotr"]["INNE"] == 1


def test_niewykonane_i_kto_zlecil(wynik):
    assert wynik["niewykonane_kraj"] == {"DE": 2}  # Z2 i Z1b (bez telefonu-wykonania)
    kz = {(r["Operator"], r["Grupa"]): r for r in wynik["kto_zlecil"]}
    assert kz[("kasia", "DE")]["Podjęte"] == 1
    assert kz[("renata", "DE")]["Czeka"] == 1
    assert kz[("marek", "DE")]["Czeka"] == 1
    assert kz[("chatoszturek (automat)", "DE")]["Zlecił"] == 1
