from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import config
from .silnik.rdzen import (TZ, jakosc, kraj as kraj_rek, kto_disp, moment,
                           przelicz, status)

# Etykiety zadań po telefonie (pole `oznaczenia`) — jak w żywej zakładce.
ETYKIETY_OZNACZEN = {
    "instrukcja_pakowania": "instrukcja pakowania",
    "wymaga_maila": "mail do klienta",
    "kontakt_ze_sprzedawca": "kontakt ze sprzedawcą",
    "anulowanie_odbioru": "anulowanie odbioru",
    "zmiana_kanalu": "inny kanał",
}
from .sso import read_operator, require_user
from .store import PamieciowyStore

app = FastAPI(title="wiezowiec2 — Rejestr telefonów")
_KATALOG = Path(__file__).parent
app.mount("/static", StaticFiles(directory=_KATALOG / "static"), name="static")
szablony = Jinja2Templates(directory=_KATALOG / "widok")

# Okna historyczne odczytu — jak w żywej zakładce: delegacje -30 dni wstecz,
# rozmowy -14 dni wstecz / +5 dni w przód, twardy limit 150 dni zakresu.
DELEG_WSTECZ, CALLS_WSTECZ, CALLS_WPRZOD, MAX_DNI = 30, 14, 5, 150


def _zbuduj_store():
    if config.STORE == "firestore":
        from .store_firestore import FirestoreStore
        return FirestoreStore(config.KOLEKCJE_PREFIKS)
    from .dane_przykladowe import zasil_przyklady
    return zasil_przyklady(PamieciowyStore())


store = _zbuduj_store()


def _dni(od, do):
    a, b = date.fromisoformat(od), date.fromisoformat(do)
    if b < a:
        a, b = b, a
    return [(a + timedelta(days=i)).isoformat()
            for i in range(min((b - a).days + 1, MAX_DNI))]


def _wczytaj(dni):
    d0, d1 = date.fromisoformat(dni[0]), date.fromisoformat(dni[-1])
    deleg = store.czytaj_zakres(_dni((d0 - timedelta(days=DELEG_WSTECZ)).isoformat(),
                                     dni[-1]), "delegacje")
    calls = store.czytaj_zakres(_dni((d0 - timedelta(days=CALLS_WSTECZ)).isoformat(),
                                     (d1 + timedelta(days=CALLS_WPRZOD)).isoformat()), "calls")
    obsada = store.czytaj_zakres(dni, "obsada")
    return calls, deleg, obsada


def _filtruj(calls, deleg, obsada, kraje, ludzie):
    """Filtry zakładki: rozmowy po grupie/operatorze, delegacje po zlecił/do_kogo."""
    if kraje:
        k = set(kraje)
        calls = [c for c in calls if str(c.get("grupa") or "?") in k]
        deleg = [d for d in deleg if str(d.get("grupa") or "?") in k]
        obsada = [o for o in obsada if str(o.get("grupa") or "?") in k]
    if ludzie:
        u = set(ludzie)
        calls = [c for c in calls if (c.get("operator") or "?") in u]
        deleg = [d for d in deleg if (d.get("zlecil") or "") in u
                 or (d.get("do_kogo") or "") in u]
        obsada = [o for o in obsada if (o.get("operator") or "") in u]
    return calls, deleg, obsada


def _zakladki(aktywna):
    return [{"nazwa": n, "url": u, "aktywna": u == aktywna}
            for n, u in (("Rejestr", "/"), ("Ocena rozmów", "/ocena"),
                         ("Historia spraw", "/historia"))]


def _dzis():
    return datetime.now(TZ).date().isoformat()


@app.get("/zdrowie")
def zdrowie():
    return {"app": "wiezowiec2", "status": "ok"}


@app.get("/")
def rejestr(request: Request, od: str = "", do: str = "", szukaj: str = "",
            kraj: Optional[List[str]] = Query(None),
            kto: Optional[List[str]] = Query(None),
            sesja: dict = Depends(require_user)):
    od, do = od or _dzis(), do or (od or _dzis())
    dni = _dni(od, do)
    dni_set = set(dni)
    calls, deleg, obsada = _wczytaj(dni)
    w_zakresie = [r for r in calls + deleg if r.get("_dzien") in dni_set] + obsada
    kraje_opcje = sorted({str(r.get("grupa") or "?") for r in w_zakresie})
    ludzie_opcje = sorted({c.get("operator") or "?" for c in calls
                           if c.get("_dzien") in dni_set}
                          | {d.get("zlecil") for d in deleg
                             if d.get("_dzien") in dni_set and d.get("zlecil")}
                          | {o.get("operator") for o in obsada if o.get("operator")})
    calls, deleg, obsada = _filtruj(calls, deleg, obsada, kraj, kto)
    w = przelicz(dni, calls, deleg, obsada, szukaj_nr=szukaj.strip())
    proc, n_oc = jakosc(w["calls_pelne"])
    def _kontrola(c, co):
        return {"NR": c.get("numer_zamowienia", ""), "KTO": kto_disp(c),
                "ID": str(c.get("zlecenie_post_id") or c.get("post_id") or ""),
                "GODZINA": c.get("forum_godzina") or c.get("godzina") or "",
                "KRAJ": kraj_rek(c), "STATUS": status(c), "CO": co,
                "TRESC": str(c.get("tresc") or c.get("tresc_skrot") or "")[:90],
                "_mom": moment(c)}
    nieprod = sorted(
        [_kontrola(c, "NIEPRODUKTYWNE") for c in w["calls_pelne"]
         if (c.get("wynik") or "") in ("nieproduktywne", "kontakt_bez_konkretu")]
        + [_kontrola(c, "NIE-ROZMOWA") for c in w["nie_rozmowy"]],
        key=lambda r: r["_mom"], reverse=True)
    do_zrobienia = [{"NR": c.get("numer_zamowienia", ""),
                     "DO ZROBIENIA": ", ".join(ETYKIETY_OZNACZEN.get(o, o)
                                               for o in (c.get("oznaczenia") or [])),
                     "STATUS": status(c),
                     "ID": str(c.get("zlecenie_post_id") or c.get("post_id") or ""),
                     "KRAJ": kraj_rek(c)}
                    for c in w["calls_pelne"] if c.get("oznaczenia")]
    osoby_wykres = [r for r in w["osoby"] if r["_n"] > 0]
    max_n = max([r["_n"] for r in osoby_wykres], default=1) or 1
    # obsada per dzień — jak notka w zakładce (🟢 dzwoniący / ⚪ tylko zleca)
    obsada_dni = {d: sorted([o for o in w["obsada"] if o.get("_dzien") == d],
                            key=lambda o: (str(o.get("grupa") or ""),
                                           str(o.get("operator") or "")))
                  for d in dni}
    deleg_zakres = [d for d in deleg if d.get("_dzien") in dni_set]
    surowy = ([{"MOMENT": moment(z), "TYP": (z.get("typ") or "zlecenie").upper(),
                "NR": z.get("numer_zamowienia", ""), "KTO": z.get("zlecil", ""),
                "DO KOGO": z.get("do_kogo", ""), "WYNIK": "", "ŹRÓDŁO": "",
                "GRUPA": kraj_rek(z), "ID POSTU": z.get("id_postu", ""), "WYKRYTE": "—"}
               for z in deleg_zakres]
              + [{"MOMENT": moment(c),
                  "TYP": ("TELEFON" if (c.get("wynik") or "") != "bez_rozmowy"
                          else "WPIS BEZ ROZMOWY"),
                  "NR": c.get("numer_zamowienia", ""), "KTO": kto_disp(c), "DO KOGO": "",
                  "WYNIK": c.get("wynik", ""), "ŹRÓDŁO": c.get("zrodlo", ""),
                  "GRUPA": kraj_rek(c), "ID POSTU": str(c.get("zlecenie_post_id") or ""),
                  "WYKRYTE": (c.get("wykryte_dnia") or "—")}
                 for c in w["calls_pelne"]])
    surowy.sort(key=lambda r: r["MOMENT"], reverse=True)
    return szablony.TemplateResponse(request, "glowna.html", {
        "operator": read_operator(request) or {},
        "zakladki": _zakladki("/"), "od": od, "do": do, "szukaj": szukaj,
        "kraje_opcje": kraje_opcje, "kraj_wyb": kraj or [],
        "ludzie_opcje": ludzie_opcje, "kto_wyb": kto or [],
        "w": w, "jakosc_proc": proc, "jakosc_n": n_oc,
        "nieprod": nieprod, "do_zrobienia": do_zrobienia,
        "osoby_wykres": osoby_wykres, "max_n": max_n,
        "obsada_dni": obsada_dni, "surowy": surowy,
        "surowy_liczby": {"deleg": len(deleg_zakres), "calls": len(w["calls_pelne"])
                          - len(w["nie_rozmowy"]) - len(w["bez_rozmowy"]),
                          "bez_rozmowy": len(w["bez_rozmowy"]),
                          "obsada": len(w["obsada"])},
    })


@app.get("/csv")
def eksport_csv(od: str = "", do: str = "", szukaj: str = "",
                kraj: Optional[List[str]] = Query(None),
                kto: Optional[List[str]] = Query(None),
                sesja: dict = Depends(require_user)):
    import csv
    import io
    od, do = od or _dzis(), do or (od or _dzis())
    dni = _dni(od, do)
    calls, deleg, obsada = _filtruj(*_wczytaj(dni), kraj, kto)
    wiersze = przelicz(dni, calls, deleg, obsada, szukaj_nr=szukaj.strip())["wiersze"]
    kol = ["NR ZAMÓWIENIA", "WPIS", "ZLECONO", "OD KOGO", "DO KOGO",
           "PODJĘTE", "CZY W TERMINIE", "STATUS", "UWAGI"]
    buf = io.StringIO()
    pisarz = csv.DictWriter(buf, fieldnames=kol)
    pisarz.writeheader()
    pisarz.writerows({k: r.get(k, "") for k in kol} for r in wiersze)
    from fastapi.responses import Response
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition":
                             f'attachment; filename="telefony_zlecenia_{od}_{do}.csv"'})


@app.get("/historia")
def historia(request: Request, od: str = "", do: str = "", nr: str = "",
             limit: int = 25, sesja: dict = Depends(require_user)):
    od, do = od or _dzis(), do or (od or _dzis())
    dni = _dni(od, do)
    calls, deleg, obsada = _wczytaj(dni)
    karty = przelicz(dni, calls, deleg, obsada)["historia"]
    if nr.strip():
        karty = [k for k in karty if nr.strip() in k["nr"]]
    limit = max(1, min(limit, 500))
    return szablony.TemplateResponse(request, "historia.html", {
        "operator": read_operator(request) or {},
        "zakladki": _zakladki("/historia"), "od": od, "do": do, "nr": nr,
        "karty": karty[:limit], "razem": len(karty), "limit": limit,
    })


# Pełna lista statusów panelu ocen — 1:1 z żywą zakładką (etykieta → zapisywany wynik).
OCENY = [
    ("ustalono_termin", "USTALONO TERMIN"),
    ("ustalono_termin_na_termin", "USTALONO TERMIN NA TERMIN"),
    ("nieodebral", "NIEODEBRAŁ"),
    ("nieproduktywne", "NIEPRODUKTYWNE"),
    ("zwrot", "ZWROT TOWARU (klient rezygnuje z wymiany)"),
    ("zly_numer", "☎️✖ ZŁY NUMER (nie liczy się jako rozmowa)"),
    ("brak_telefonu", "— NIE ZADZWONIŁA (odpisała, ale telefonu nie było)"),
    ("bez_rozmowy", "❌ to nie była rozmowa (zostaje w logu, poza statystyką)"),
    ("archiwum", "📦 zarchiwizuj — nie da się ocenić"),
]
_OCENY_DOZWOLONE = {k for k, _ in OCENY}


def _kolejka_ocen(dni):
    """Rozmowy do_oceny z wybranych dni — bez filtrów kraju/użytkownika (jak w zakładce)."""
    out = [c for c in store.czytaj_zakres(dni, "calls")
           if (c.get("wynik") or "") == "do_oceny"]
    out.sort(key=lambda c: (c.get("_dzien", ""), c.get("godzina", "")))
    return out


@app.get("/ocena")
def ocena(request: Request, od: str = "", do: str = "",
          sesja: dict = Depends(require_user)):
    od, do = od or _dzis(), do or (od or _dzis())
    kolejka = _kolejka_ocen(_dni(od, do))
    sprawy = {}
    for c in kolejka:
        nr = str(c.get("numer_zamowienia") or "").strip() or "?"
        sprawy.setdefault(nr, []).append(c)
    return szablony.TemplateResponse(request, "ocena.html", {
        "operator": read_operator(request) or {},
        "zakladki": _zakladki("/ocena"), "od": od, "do": do,
        "sprawy": sprawy, "ile_rozmow": len(kolejka), "oceny": OCENY,
        "numery": sorted(sprawy)[:20],
    })


@app.post("/ocena/zapisz")
def ocena_zapisz(od: str = Form(...), do: str = Form(...), nr: str = Form(...),
                 wynik: str = Form(...), sesja: dict = Depends(require_user)):
    if wynik not in _OCENY_DOZWOLONE:
        raise HTTPException(status_code=422, detail="Nieznany status oceny.")
    # Jeden zapis obejmuje WSZYSTKIE wpisy do_oceny tej sprawy (jak w zakładce).
    wpisy = [c for c in _kolejka_ocen(_dni(od, do))
             if (str(c.get("numer_zamowienia") or "").strip() or "?") == nr]
    if not wpisy:
        raise HTTPException(status_code=404, detail="Brak wpisów do_oceny tej sprawy.")
    for c in wpisy:
        store.ocen_rozmowe(c["_dzien"], c["_id"], wynik)
    return RedirectResponse(f"/ocena?od={od}&do={do}", status_code=303)


@app.post("/ocena/archiwum-wszystkie")
def ocena_archiwum(od: str = Form(...), do: str = Form(...),
                   sesja: dict = Depends(require_user)):
    for c in _kolejka_ocen(_dni(od, do)):
        store.archiwizuj(c["_dzien"], c["_id"])
    return RedirectResponse(f"/ocena?od={od}&do={do}", status_code=303)
