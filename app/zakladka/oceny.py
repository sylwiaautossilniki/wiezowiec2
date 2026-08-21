# „⏳ rozmowy czekają na ocenę”, „🧹 stare zapisy”, „✍️ Oceń rozmowy ręcznie”, archiwum,
# kasowanie — odczyt i ZAPISY do magazynu dokładnie jak w legacy (nie kasujemy — oznaczamy;
# wyjątkiem są dwa guziki 🗑️, które w legacy kasują naprawdę i tu robią to samo).
from .narzedzia import OPCJE, mom


def kolejka(magazyn, dni, dni_set):
    """(do_oceny_all, oc_stare_lista) — rozmowy `do_oceny` z wybranych dni."""
    do_oceny_all, oc_stare_lista = [], []
    for ds in list(dni):
        try:
            for v in magazyn.czytaj(ds, "calls"):
                if (v.get("wynik") or "") != "do_oceny":
                    continue
                # Ten sam klucz co w tabelach: rozmowa należy do DNIA, W KTÓRYM SIĘ ODBYŁA.
                if ds in dni_set:
                    do_oceny_all.append(v)
                else:
                    oc_stare_lista.append(v)
        except Exception:
            pass
    return do_oceny_all, oc_stare_lista


KOL_STARE = ["NR ZAMÓWIENIA", "GRUPA TELEFONISTEK", "OSOBA", "DATA ROZMOWY", "PRZEROBIONE DNIA",
             "KRAJ", "POWIĄZANE ZE ZLECENIEM"]


def stare_wiersze(lista):
    return [{
        "NR ZAMÓWIENIA": x.get("numer_zamowienia", ""),
        "GRUPA TELEFONISTEK": x.get("operator", ""),
        "OSOBA": (x.get("osoba") or "").strip() or "nie udało się określić",
        "DATA ROZMOWY": f'{x.get("data_str") or x.get("_dzien","")} {x.get("godzina","")}'.strip(),
        "PRZEROBIONE DNIA": x.get("wykryte_dnia", "") or "—",
        "KRAJ": x.get("grupa", ""),
        "POWIĄZANE ZE ZLECENIEM": ("TAK" if str(x.get("zlecenie_post_id") or "").strip() else "NIE"),
    } for x in sorted(lista,
                      key=lambda r: f'{r.get("data_str") or r.get("_dzien","")} {r.get("godzina","")}',
                      reverse=True)]


def grupy(do_oceny):
    """Jedna pozycja na ZAMÓWIENIE — kolejne wpisy tej samej sprawy pod spodem."""
    grp = {}
    for c in sorted(do_oceny, key=mom):
        grp.setdefault(str(c.get("numer_zamowienia") or "?"), []).append(c)
    return list(grp.items())


def zapisz_ocene(magazyn, lst_oc, etykieta):
    """Zapis statusu dla WSZYSTKICH wpisów sprawy. Zwraca (zapisano_ile, komunikat_ostrzezenia)."""
    val = OPCJE.get(etykieta, "__brak__")
    if val == "__brak__":
        return 0, "Najpierw wybierz status."
    for cx in lst_oc:
        # NIE kasujemy — oznaczamy. Nic wykonanego nie może zniknąć.
        magazyn.aktualizuj(cx["_dzien"], "calls", cx["_id"], {
            "wynik": ("bez_rozmowy" if val == "__usun__"
                      else ("archiwum" if val == "__arch__" else val)),
            "efektywny": val in ("ustalono_termin", "ustalono_termin_na_termin", "zwrot"),
            "ocena_reczna": True})
    return len(lst_oc), None


def archiwizuj_wszystkie(magazyn, do_oceny):
    n_ar = 0
    for cx in do_oceny:
        try:
            magazyn.aktualizuj(cx["_dzien"], "calls", cx["_id"],
                               {"wynik": "archiwum", "efektywny": False, "zarchiwizowane": True})
            n_ar += 1
        except Exception:
            pass
    return n_ar


def usun_stare(magazyn, lista):
    usun = 0
    for v in lista:
        try:
            magazyn.usun(v["_dzien"], "calls", v["_id"])
            usun += 1
        except Exception:
            pass
    return usun


def wyczysc(magazyn, dni):
    """🗑️ Wyczyść dane telefoniczne z zakresu — telefony, zlecenia i obsada (nieodwracalne)."""
    ile, bledy = 0, []
    for ds in dni:
        for sub in ("calls", "delegacje", "obsada"):
            try:
                for d in magazyn.czytaj(ds, sub):
                    magazyn.usun(ds, sub, d["_id"])
                    ile += 1
            except Exception as e:
                bledy.append(f"Błąd przy {ds}/{sub}: {e}")
    return ile, bledy
