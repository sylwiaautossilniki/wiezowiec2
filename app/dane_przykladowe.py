# Dane przykładowe (sprawy TESTOWE, nie realni klienci) — zasilają atrapę magazynu, żeby zakładkę
# dało się obejrzeć lokalnie bez Firestore i żeby testy 1:1 miały każdą sekcję czym wypełnić.
# Układ pól 1:1 z ew_phone_log ({dzień}/{calls|delegacje|obsada}).
from datetime import date, timedelta


def dni_robocze_wstecz(ile, dzis=None):
    out, d = [], (dzis or date.today())
    while len(out) < ile:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return list(reversed(out))


def zasil_przyklady(magazyn, dzis=None, duzo=False):
    """d3 < d2 < d1 (d1 = dziś/ostatni dzień roboczy). `duzo` dokłada 30 spraw pod „Pokaż więcej”."""
    d3, d2, d1 = dni_robocze_wstecz(3, dzis)
    magazyn.zasil(d3, "delegacje", [
        {"_id": "d1", "numer_zamowienia": "377252", "typ": "zlecenie", "id_postu": "9001",
         "godzina": "10:00", "zlecil": "kasia", "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377252 — delegacja telefonu"},
        {"_id": "d2", "numer_zamowienia": "377253", "typ": "zlecenie", "id_postu": "9002",
         "godzina": "09:31", "zlecil": "marek", "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377253 — kolejna próba"},
    ])
    magazyn.zasil(d2, "delegacje", [
        {"_id": "d3", "numer_zamowienia": "377254", "typ": "zlecenie", "id_postu": "9003",
         "godzina": "11:00", "zlecil": "ola", "do_kogo": "Telefoniści_FR", "grupa": "FR",
         "tresc": "Zamówienie: 377254 — delegacja telefonu"},
        {"_id": "d4", "numer_zamowienia": "377255", "typ": "ponaglenie", "id_postu": "9004",
         "godzina": "08:30", "zlecil": "chatoszturek (automat)", "bot": True,
         "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377255 — ponowienie"},
        {"_id": "d7", "numer_zamowienia": "377257", "typ": "zlecenie", "id_postu": "9007",
         "godzina": "12:10", "zlecil": "renata", "do_kogo": "Telefoniści_PL", "grupa": "PL",
         "anulowane": True, "tresc": "Zamówienie: 377257 — delegacja telefonu"},
    ])
    magazyn.zasil(d1, "delegacje", [
        {"_id": "d5", "numer_zamowienia": "377256", "typ": "zlecenie", "id_postu": "9005",
         "godzina": "09:15", "zlecil": "renata", "do_kogo": "Telefoniści_PL", "grupa": "PL",
         "tresc": "Zamówienie: 377256 — delegacja telefonu"},
        {"_id": "d6", "numer_zamowienia": "377252", "typ": "raport", "id_postu": "9006",
         "godzina": "13:05", "zlecil": "kasia", "do_kogo": "operatorzy", "grupa": "DE",
         "tresc": "Zamówienie: 377252 — raport z ustaleń"},
        {"_id": "d8", "numer_zamowienia": "377258", "typ": "zlecenie", "id_postu": "9008",
         "godzina": "08:40", "zlecil": "marek", "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377258 — delegacja telefonu"},
        {"_id": "d9", "numer_zamowienia": "377259", "typ": "zlecenie", "id_postu": "9009",
         "godzina": "08:45", "zlecil": "marek", "do_kogo": "Telefoniści_DE", "grupa": "DE",
         "tresc": "Zamówienie: 377259 — anulowanie delegacji, telefon nie jest już potrzebny"},
    ])
    magazyn.zasil(d3, "calls", [
        {"_id": "c1", "numer_zamowienia": "377252", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_DE", "osoba": "anna", "grupa": "DE", "godzina": "12:30",
         "wynik": "ustalono_termin", "kurier_ustalony": True, "zlecenie_post_id": "9001",
         "post_id": "9101", "ocena_zrodlo": "auto"},
        {"_id": "c2", "numer_zamowienia": "377253", "zrodlo": "operator_dzwoniacy",
         "operator": "marek", "grupa": "DE", "godzina": "09:30", "wynik": "nieodebral",
         "zlec_po_tel": "9002"},
        {"_id": "c4", "numer_zamowienia": "377250", "zrodlo": "operator_dzwoniacy",
         "operator": "piotr", "grupa": "DE", "godzina": "14:00", "wynik": "zwrot",
         "oznaczenia": ["wymaga_maila", "kontakt_ze_sprzedawca"], "post_id": "9150"},
    ])
    magazyn.zasil(d2, "calls", [
        {"_id": "c3", "numer_zamowienia": "377254", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_FR", "osoba": "celine", "grupa": "FR", "godzina": "15:10",
         "wynik": "do_oceny", "zlecenie_post_id": "9003", "post_id": "9102",
         "tresc": "Klient prosi o kontakt jutro rano."},
        {"_id": "c7", "numer_zamowienia": "377260", "zrodlo": "operator_dzwoniacy",
         "operator": "piotr", "grupa": "DE", "godzina": "16:00", "wynik": "nieproduktywne",
         "jezyk": "FR", "tresc": "Nikt nie odbiera, poczta głosowa."},
    ])
    magazyn.zasil(d1, "calls", [
        {"_id": "c5", "numer_zamowienia": "377256", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_PL", "osoba": "magda", "grupa": "PL", "godzina": "10:05",
         "wynik": "do_oceny", "zlecenie_post_id": "9005", "post_id": "9103"},
        {"_id": "c8", "numer_zamowienia": "377256", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_PL", "osoba": "magda", "grupa": "PL", "godzina": "11:20",
         "wynik": "do_oceny", "zlecenie_post_id": "9005", "post_id": "9104",
         "wykryte_dnia": d1, "tresc": "Druga próba — klient oddzwoni."},
        {"_id": "c6", "numer_zamowienia": "377251", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_DE", "osoba": "ewa", "grupa": "DE", "godzina": "09:40",
         "wynik": "zly_numer", "zlecenie_post_id": ""},
        {"_id": "c9", "numer_zamowienia": "377261", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_DE", "osoba": "ewa", "grupa": "DE", "godzina": "09:50",
         "wynik": "brak_telefonu"},
        {"_id": "c10", "numer_zamowienia": "377262", "zrodlo": "operator_dzwoniacy",
         "operator": "marek", "grupa": "DE", "godzina": "10:30", "wynik": "bez_rozmowy"},
        {"_id": "c11", "numer_zamowienia": "377258", "zrodlo": "telefonista_zewn",
         "operator": "TELEFONIŚCI_DE", "osoba": "anna", "grupa": "DE", "godzina": "15:40",
         "wynik": "ustalono_termin_na_termin", "zlecenie_post_id": "9008", "post_id": "9105",
         "ocena_reczna": True},
    ])
    for d in (d2, d1):          # d3 celowo BEZ obsady — legacy pisze wtedy „brak danych o obsadzie”
        magazyn.zasil(d, "obsada", [
            {"_id": f"o-{d}-1", "operator": "marek", "grupa": "DE", "dzwoni": True,
             "jezyki": ["DE"], "od_godziny": "08:00", "dzien": d},
            {"_id": f"o-{d}-2", "operator": "ola", "grupa": "FR", "dzwoni": False,
             "jezyki": ["FR"], "od_godziny": "09:00", "dzien": d},
            {"_id": f"o-{d}-3", "operator": "piotr", "grupa": "DE", "dzwoni": True,
             "jezyki": ["DE"], "od_godziny": "08:30", "dzien": d},
        ])
    if duzo:
        # 30 dodatkowych spraw „zlecone, czeka” z ostatniego dnia — żeby historia miała > 25 kart
        magazyn.zasil(d1, "delegacje", [
            {"_id": f"dx{i}", "numer_zamowienia": f"39{i:04d}", "typ": "zlecenie",
             "id_postu": f"95{i:03d}", "godzina": f"{8 + i % 8:02d}:{(i * 7) % 60:02d}",
             "zlecil": "kasia", "do_kogo": "Telefoniści_DE", "grupa": "DE",
             "tresc": f"Zamówienie: 39{i:04d} — delegacja telefonu"}
            for i in range(30)])
    return magazyn
