# Dane przykładowe DEV (sprawy testowe, NIE realni klienci) — zasilają PamieciowyStore,
# żeby ekrany dało się obejrzeć lokalnie bez Firestore. Układ pól 1:1 z ew_phone_log.
from datetime import date, timedelta


def _dni_robocze_wstecz(ile):
    out, d = [], date.today()
    while len(out) < ile:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return list(reversed(out))


def zasil_przyklady(store):
    d3, d2, d1 = _dni_robocze_wstecz(3)   # trzy ostatnie dni robocze, d1 = dziś/ostatni
    store.zasil(d3, "delegacje", [
        {"_id": "d1", "numer_zamowienia": "377252", "typ": "zlecenie", "id_postu": "9001",
         "godzina": "10:00", "zlecil": "kasia", "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377252 — delegacja telefonu"},
        {"_id": "d2", "numer_zamowienia": "377253", "typ": "zlecenie", "id_postu": "9002",
         "godzina": "09:31", "zlecil": "marek", "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377253 — kolejna próba"},
    ])
    store.zasil(d2, "delegacje", [
        {"_id": "d3", "numer_zamowienia": "377254", "typ": "zlecenie", "id_postu": "9003",
         "godzina": "11:00", "zlecil": "ola", "do_kogo": "Telefoniści_FR", "grupa": "FR",
         "tresc": "Zamówienie: 377254 — delegacja telefonu"},
        {"_id": "d4", "numer_zamowienia": "377255", "typ": "ponaglenie", "id_postu": "9004",
         "godzina": "08:30", "zlecil": "chatoszturek (automat)", "bot": True,
         "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377255 — ponowienie"},
    ])
    store.zasil(d1, "delegacje", [
        {"_id": "d5", "numer_zamowienia": "377256", "typ": "zlecenie", "id_postu": "9005",
         "godzina": "09:15", "zlecil": "renata", "do_kogo": "Telefoniści_PL", "grupa": "PL",
         "tresc": "Zamówienie: 377256 — delegacja telefonu"},
        {"_id": "d6", "numer_zamowienia": "377252", "typ": "raport", "id_postu": "9006",
         "godzina": "13:05", "zlecil": "kasia", "do_kogo": "operatorzy", "grupa": "DE",
         "tresc": "Zamówienie: 377252 — raport z ustaleń"},
    ])
    store.zasil(d3, "calls", [
        {"_id": "c1", "numer_zamowienia": "377252", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_DE", "osoba": "anna", "grupa": "DE", "godzina": "12:30",
         "wynik": "ustalono_termin", "kurier_ustalony": True, "zlecenie_post_id": "9001",
         "post_id": "9101"},
        {"_id": "c2", "numer_zamowienia": "377253", "zrodlo": "operator_dzwoniacy",
         "operator": "marek", "grupa": "DE", "godzina": "09:30", "wynik": "nieodebral",
         "zlec_po_tel": "9002"},
    ])
    store.zasil(d2, "calls", [
        {"_id": "c3", "numer_zamowienia": "377254", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_FR", "osoba": "celine", "grupa": "FR", "godzina": "15:10",
         "wynik": "do_oceny", "zlecenie_post_id": "9003", "post_id": "9102"},
        {"_id": "c4", "numer_zamowienia": "377250", "zrodlo": "operator_dzwoniacy",
         "operator": "piotr", "grupa": "DE", "godzina": "14:00", "wynik": "zwrot",
         "oznaczenia": ["wymaga_maila", "kontakt_ze_sprzedawca"]},
    ])
    store.zasil(d1, "calls", [
        {"_id": "c5", "numer_zamowienia": "377256", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_PL", "osoba": "magda", "grupa": "PL", "godzina": "10:05",
         "wynik": "do_oceny", "zlecenie_post_id": "9005", "post_id": "9103"},
        {"_id": "c6", "numer_zamowienia": "377251", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_DE", "osoba": "ewa", "grupa": "DE", "godzina": "09:40",
         "wynik": "zly_numer", "zlecenie_post_id": ""},
    ])
    for d in (d3, d2, d1):
        store.zasil(d, "obsada", [
            {"_id": f"o-{d}-1", "operator": "marek", "grupa": "DE", "dzwoni": True,
             "jezyki": ["DE"], "od_godziny": "08:00", "dzien": d},
            {"_id": f"o-{d}-2", "operator": "ola", "grupa": "FR", "dzwoni": False,
             "jezyki": ["FR"], "od_godziny": "09:00", "dzien": d},
        ])
    return store
