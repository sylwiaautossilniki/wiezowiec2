# Składa KONTEKST dla szablonu zakładki — sekcje w tej samej kolejności co w legacy.
import html
from datetime import date

from . import historia, oceny, podsumowania, surowy, tabela
from .narzedzia import KOL, OPCJE, kraj, nr
from .wiazanie import zaladuj


def _data(s, dzis):
    try:
        return date.fromisoformat(str(s)[:10])
    except Exception:
        return dzis


def obsada_linie(K):
    """Notka o obsadzie — jedna linia na dzień, jak markdown w legacy (z escapingiem)."""
    e = html.escape
    out = []
    for ds in K.dni:
        ob_d = [o for o in K.obsada if o.get("_dzien") == ds]
        if not ob_d:
            out.append({"dzien": ds, "html": "brak danych o obsadzie"})
            continue
        txt = []
        for o in sorted(ob_d, key=lambda x: (str(x.get("grupa")), str(x.get("operator")))):
            jz = "/".join(o.get("jezyki") or []) or "—"
            txt.append((f'🟢 <b>{e(str(o.get("operator")))}</b> ({e(str(o.get("grupa")))}, dzwoni {e(jz)})'
                        if o.get("dzwoni") else
                        f'⚪ {e(str(o.get("operator")))} ({e(str(o.get("grupa")))}, nie dzwoni)'))
        out.append({"dzien": ds, "html": " · ".join(txt)})
    return out


def zbuduj_kontekst(magazyn, stan, dzis):
    t_from, t_to = _data(stan.get("od"), dzis), _data(stan.get("do"), dzis)
    szukaj_nr = str(stan.get("szukaj") or "").strip()
    K = zaladuj(magazyn, t_from, t_to, stan.get("kraj") or [], stan.get("user") or [])

    tab = tabela.zbuduj(K, szukaj_nr)
    kraje_ = podsumowania.kraje(K)
    rows_os = podsumowania.osobowe(K)
    kur = podsumowania.kurierzy(K)
    kon = podsumowania.kontrola(K)
    karty = historia.karty(K)
    limit = int(stan.get("hist_limit") or 25)
    do_oceny_all, oc_stare_lista = oceny.kolejka(magazyn, K.dni, K.dni_set)
    nr_oc = sorted({str(x.get("numer_zamowienia") or "?") for x in do_oceny_all})
    grupy_oc = []
    for nr_oc2, lst_oc in oceny.grupy(do_oceny_all):
        c = lst_oc[0]
        os_ = (c.get("osoba") or "").strip() or "nie udało się określić"
        wpisy = []
        for cx in lst_oc:
            tx = str(cx.get("tresc") or "").strip()
            wd_x = cx.get("wykryte_dnia")
            info_wd = (f' · wykryte {wd_x}' if (wd_x and wd_x != cx.get("_dzien")) else "")
            wpisy.append(f'🕒 {cx.get("_dzien","")} {cx.get("forum_godzina") or cx.get("godzina","")}{info_wd}'
                         + (f' — „{tx[:180]}”' if tx else " — (treść niezapisana)"))
        grupy_oc.append({
            "nr": nr_oc2,
            "naglowek": (f'{c.get("operator","?")} / {os_} · {kraj(c)}'
                         + (f' · wpisów: {len(lst_oc)}' if len(lst_oc) > 1 else '')),
            "zlecenie": str(c.get("zlecenie_post_id") or "").strip(),
            "wpisy": wpisy,
            "wybor": (stan.get("oceny") or {}).get(nr_oc2) or "— wybierz status —",
        })

    return {
        "od": t_from.isoformat(), "do": t_to.isoformat(), "szukaj": szukaj_nr,
        "kraje_all": K.kraje_all, "f_kraj": K.f_kraj, "userzy": K.userzy, "f_user": K.f_user,
        "dni": K.dni, "obsada_jest": bool(K.obsada), "obsada_linie": obsada_linie(K),
        "tabela": tab, "KOL": KOL,
        "rows_os": rows_os, "KOL_OSOBOWE": podsumowania.KOL_OSOBOWE,
        "niewyk_kraj": podsumowania.niewyk_kraj(K),
        "wykresy": podsumowania.wykresy(rows_os),
        "vs": podsumowania.vs(K, kraje_), "KOL_VS": podsumowania.KOL_VS,
        "kur": kur, "KOL_KURIERZY": podsumowania.KOL_KURIERZY,
        "karty_html": historia.karty_html(karty, limit), "karty_razem": len(karty),
        "hist_limit": limit, "hist_wiecej": max(0, len(karty) - limit),
        "kontrola": kon, "KOL_NIEPRO": podsumowania.KOL_NIEPRO, "KOL_Z_OZN": podsumowania.KOL_Z_OZN,
        "do_oceny": do_oceny_all, "ile_do_oceny": len(do_oceny_all), "nr_oc": nr_oc,
        "oc_stare": len(oc_stare_lista), "stare": oceny.stare_wiersze(oc_stare_lista),
        "KOL_STARE": oceny.KOL_STARE,
        "grupy_oc": grupy_oc, "OPCJE": list(OPCJE.keys()),
        "surowy": surowy.log(K), "KOL_SUROWY": surowy.KOL_SUROWY,
        "clr_ok": bool(stan.get("clr_ok")),
        "komunikat": stan.get("komunikat") or None,
        "_K": K,
    }


def csv_tabela(magazyn, stan, dzis):
    ctx = zbuduj_kontekst(magazyn, stan, dzis)
    return tabela.csv_tekst(ctx["tabela"]["wiersze"], KOL), ctx["od"], ctx["do"]


def csv_stare(magazyn, stan, dzis):
    ctx = zbuduj_kontekst(magazyn, stan, dzis)
    return tabela.csv_tekst(ctx["stare"], oceny.KOL_STARE)
