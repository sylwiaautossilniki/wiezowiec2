# Zapisy do magazynu działają jak guziki w legacy: 💾 ocenia WSZYSTKIE wpisy sprawy (nie kasuje — oznacza),
# 📦 archiwizuje kolejkę, 🗑️ kasują naprawdę (czyszczenie tylko po zaznaczeniu zgody).
from tests.pomoc import P, klient, magazyn_z_danymi, ustaw


def _do_oceny(baza, dzien):
    return [c for c in baza.czytaj(dzien, "calls") if c.get("wynik") == "do_oceny"]


def test_zapis_oceny_obejmuje_wszystkie_wpisy_sprawy():
    baza = magazyn_z_danymi()
    k = klient(baza)
    ustaw(k, od="2026-08-21", do="2026-08-21")
    assert len(_do_oceny(baza, "2026-08-21")) == 2            # c5 i c8 — ta sama sprawa 377256
    odp = k.post(P + "/akcja", data={"akcja": "ocena:377256", "od": "2026-08-21", "do": "2026-08-21",
                                     "oc_377256": "USTALONO TERMIN"})
    assert odp.status_code == 303
    wpisy = [c for c in baza.czytaj("2026-08-21", "calls") if c["numer_zamowienia"] == "377256"]
    assert len(wpisy) == 2 and all(c["wynik"] == "ustalono_termin" for c in wpisy)
    assert all(c["ocena_reczna"] is True and c["efektywny"] is True for c in wpisy)
    assert _do_oceny(baza, "2026-08-21") == []
    # w tabeli status ze znacznikiem ✍️ (jak w legacy)
    assert "USTALONO TERMIN ✍️" in k.get(P).text


def test_bez_wybranego_statusu_ostrzezenie_i_brak_zapisu():
    baza = magazyn_z_danymi()
    k = klient(baza)
    ustaw(k, od="2026-08-21", do="2026-08-21")
    k.post(P + "/akcja", data={"akcja": "ocena:377256", "od": "2026-08-21", "do": "2026-08-21",
                               "oc_377256": "— wybierz status —"})
    html = k.get(P).text
    assert "Najpierw wybierz status." in html
    assert len(_do_oceny(baza, "2026-08-21")) == 2
    assert "Najpierw wybierz status." not in k.get(P).text      # komunikat jednorazowy


def test_opcje_specjalne_mapuja_sie_jak_w_legacy():
    baza = magazyn_z_danymi()
    k = klient(baza)
    ustaw(k, od="2026-08-20", do="2026-08-21")
    k.post(P + "/akcja", data={"akcja": "ocena:377254", "od": "2026-08-20", "do": "2026-08-21",
                               "oc_377254": "❌ to nie była rozmowa (zostaje w logu, poza statystyką)"})
    c3 = [c for c in baza.czytaj("2026-08-20", "calls") if c["_id"] == "c3"][0]
    assert c3["wynik"] == "bez_rozmowy" and c3["efektywny"] is False and c3["ocena_reczna"] is True


def test_archiwizuj_wszystkie_oznacza_nie_kasuje():
    baza = magazyn_z_danymi()
    k = klient(baza)
    ustaw(k, od="2026-08-20", do="2026-08-21")
    przed = len(baza.czytaj("2026-08-20", "calls")) + len(baza.czytaj("2026-08-21", "calls"))
    k.post(P + "/akcja", data={"akcja": "arch_all", "od": "2026-08-20", "do": "2026-08-21"})
    po = baza.czytaj("2026-08-20", "calls") + baza.czytaj("2026-08-21", "calls")
    assert len(po) == przed
    assert not [c for c in po if c.get("wynik") == "do_oceny"]
    assert [c for c in po if c["_id"] == "c3"][0]["zarchiwizowane"] is True


def test_wyczysc_wymaga_zgody_i_kasuje_tylko_zakres():
    baza = magazyn_z_danymi()
    k = klient(baza)
    ustaw(k, od="2026-08-19", do="2026-08-19")
    k.post(P + "/akcja", data={"akcja": "clr", "od": "2026-08-19", "do": "2026-08-19"})   # bez zgody
    assert baza.czytaj("2026-08-19", "calls"), "bez zaznaczonej zgody nic nie wolno skasować"
    k.post(P + "/akcja", data={"akcja": "clr", "od": "2026-08-19", "do": "2026-08-19", "clr_ok": "1"})
    assert baza.czytaj("2026-08-19", "calls") == [] and baza.czytaj("2026-08-19", "delegacje") == []
    assert baza.czytaj("2026-08-20", "calls"), "dane spoza zakresu zostają"
