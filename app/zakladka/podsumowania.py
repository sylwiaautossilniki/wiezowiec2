# „👥 Podsumowanie osobowe”, „⚠️ Zlecone, nikt nie zadzwonił”, dwa wykresy, „⚖️ Telefonistki vs
# operatorzy dzwoniący”, „💎 Telefony zakończone kurierem”, „🔍/📌 kontrola” — jak w legacy.
import html

from .narzedzia import KAT, ETYK, grupowy, jakosc, kraj, kto_disp, mom, nr, status, z_ust


def kraje(K):
    # Lista krajów — używana niżej (porównanie sił, kurierzy).
    return sorted({kraj(c) for c in K.calls} | {kraj(z) for z in K.zlecenia}) or ["?"]


def osobowe(K):
    # ── role z obsady dnia: ile dni ktoś był dzwoniący / niedzwoniący ──
    role_dni = {}
    for o in K.obsada:
        nk = str(o.get("operator") or "").strip()
        if not nk:
            continue
        a = role_dni.setdefault(nk, {"dzw": set(), "nie": set()})
        a["dzw" if o.get("dzwoni") else "nie"].add(str(o.get("dzien") or ""))

    def typ_osoby(nk, grupowa=False):
        if grupowa:
            return "telefonistka"
        r = role_dni.get(nk)
        if not r:
            return "operator"
        cz = []
        if r["dzw"]:
            cz.append(f'dzwoniący ({len(r["dzw"])} dni)' if len(r["dzw"]) > 1
                      else "dzwoniący (1 dzień)")
        if r["nie"]:
            cz.append(f'niedzwoniący ({len(r["nie"])} dni)' if len(r["nie"]) > 1
                      else "niedzwoniący (1 dzień)")
        return " / ".join(cz) or "operator"

    # ── zbieramy po osobie ──
    osoby = {}
    for c in K.calls:
        nk = kto_disp(c)
        a = osoby.setdefault(nk, {"Kto": nk, "_grup": grupowy(c), "_kraje": set(),
                                  "TERMIN NA TERMIN": 0, "KURIER": 0, "NIEODEBRANE": 0,
                                  "NIEEFEKTYWNE": 0, "_tel": 0, "_skut": 0})
        a["_kraje"].add(kraj(c))
        a["_tel"] += 1
        kat = KAT.get(c.get("wynik") or "")
        if kat:
            a[kat] += 1
        if z_ust(c):
            a["_skut"] += 1
    # zlecenia — dopisujemy do osób, także tych bez telefonów
    zlec_os = {}
    for z in K.zlec_only:
        nk = str(z.get("zlecil") or "?").strip()
        zlec_os[nk] = zlec_os.get(nk, 0) + 1
    for nk in zlec_os:
        osoby.setdefault(nk, {"Kto": nk, "_grup": False, "_kraje": set(),
                              "TERMIN NA TERMIN": 0, "KURIER": 0, "NIEODEBRANE": 0,
                              "NIEEFEKTYWNE": 0, "_tel": 0, "_skut": 0})

    rows_os = []
    for nk, a in osoby.items():
        rows_os.append({
            "KTO": nk,
            "TYP": typ_osoby(nk, a["_grup"]),
            "TERMIN NA TERMIN": a["TERMIN NA TERMIN"],
            "KURIER": a["KURIER"],
            "NIEODEBRANE": a["NIEODEBRANE"],
            "NIEEFEKTYWNE": a["NIEEFEKTYWNE"],
            "TELEFONY": a["_tel"],
            "ZLECIŁ": zlec_os.get(nk, 0),
            "SKUTECZNOŚĆ": (f'{round(100 * a["_skut"] / a["_tel"])}%' if a["_tel"] else "—"),
            "_n": a["_tel"],
            "_j": (round(100 * a["_skut"] / a["_tel"]) if a["_tel"] else 0),
            "_kraj": ", ".join(sorted(a["_kraje"])) or "—",
        })
    rows_os.sort(key=lambda r: (-r["TELEFONY"], -r["ZLECIŁ"]))
    return rows_os


KOL_OSOBOWE = ["KTO", "TYP", "TERMIN NA TERMIN", "KURIER", "NIEODEBRANE", "NIEEFEKTYWNE",
               "TELEFONY", "ZLECIŁ", "SKUTECZNOŚĆ"]


def niewyk_kraj(K):
    nw = {}
    for z in K.niewyk:
        nw[kraj(z)] = nw.get(kraj(z), 0) + 1
    return [{"KRAJ": k, "ZLECEŃ BEZ TELEFONU": v}
            for k, v in sorted(nw.items(), key=lambda x: -x[1])]


def slupki(dane, wart, maxv, kolor, fmt, oceny=False):
    """Wykres słupkowy HTML — ten sam układ i style co w legacy."""
    kol = []
    for d in dane:
        v = d[wart]
        brak = oceny and not d["_n"]
        if brak:
            kolor_s, h, podpis = "#6B6B7B", 24, "brak"
        else:
            kolor_s = kolor
            h = max(2, int(160 * v / maxv)) if maxv else 2
            podpis = fmt(d)
        op = ";opacity:.45" if d["_n"] < 3 else ""
        kol.append(
            '<div style="display:flex;flex-direction:column;align-items:center;min-width:88px;flex:1">'
            '<div style="display:flex;align-items:flex-end;height:170px">'
            f'<div style="width:34px;height:{h}px;background:{kolor_s};border-radius:3px 3px 0 0{op}"></div>'
            '</div>'
            f'<div style="font-size:12px;margin-top:5px;font-weight:500">{html.escape(str(podpis))}</div>'
            f'<div style="font-size:11px;color:#888;text-align:center;line-height:1.3;margin-top:2px">{html.escape(str(d["KTO"]))}</div>'
            f'<div style="font-size:10px;color:#666">{html.escape(str(d["_kraj"]))}</div>'
            '</div>')
    return ('<div style="display:flex;gap:10px;align-items:flex-end;overflow-x:auto;padding:6px 0">'
            + "".join(kol) + '</div>')


def wykresy(rows_os):
    """Dwa wykresy (przepięte na tabelę osobową) — None, gdy nie ma czego rysować."""
    if not rows_os:
        return None
    sort = [r for r in rows_os if r["_n"] > 0]
    maxn = max([r["_n"] for r in sort], default=1) or 1
    if not sort:
        return None
    return {"rozmowy": slupki(sort, "_n", maxn, "#7F77DD", lambda d: str(d["_n"])),
            "skutecznosc": slupki(sort, "_j", 100, "#1D9E75", lambda d: f'{d["_j"]}%', oceny=True)}


def vs(K, kraje_):
    rows_vs = []
    for k in kraje_:
        cl_k = [c for c in K.calls if kraj(c) == k]
        if not cl_k:
            continue
        tel = [c for c in cl_k if grupowy(c)]
        ope = [c for c in cl_k if not grupowy(c)]
        for lbl, lst_g in (("Telefonistki", tel), ("Operatorzy dzwoniący", ope)):
            jg, ocg = jakosc(lst_g)
            rows_vs.append({
                "Kraj": (k if lbl == "Telefonistki" else ""),
                "Grupa": lbl,
                "Rozmowy": len(lst_g),
                "Z ustaleniami": sum(1 for c in lst_g if z_ust(c)),
                "Udział w kraju": f"{round(100*len(lst_g)/len(cl_k))}%",
                "Jakość": (("⏳ czeka" if not ocg
                            else (f"{jg}%" if ocg == len(lst_g)
                                  else f"{jg}% (ocenione {ocg} z {len(lst_g)})"))),
            })
    return rows_vs


KOL_VS = ["Kraj", "Grupa", "Rozmowy", "Z ustaleniami", "Udział w kraju", "Jakość"]


def kurierzy(K):
    # Liczymy PO STATUSIE — status już mówi, jaki to rodzaj zakończenia.
    kur_by_nr, zwr_by_nr = {}, {}
    for c in K.calls:
        nr_k = nr(c)
        if not nr_k:
            continue
        w_k = c.get("wynik") or ""
        cel = (kur_by_nr if w_k in ("ustalono_termin", "konkret")
               else (zwr_by_nr if w_k == "zwrot" else None))
        if cel is None:
            continue
        prev = cel.get(nr_k)
        if prev is None or mom(c) > mom(prev):
            cel[nr_k] = c
    diamenty = list(kur_by_nr.values())
    zwroty = list(zwr_by_nr.values())
    d_tel = [c for c in diamenty if grupowy(c)]
    d_op = [c for c in diamenty if not grupowy(c)]
    rows_d, kr_d = {}, {}
    for c in diamenty:
        k2 = (kto_disp(c), kraj(c))
        a = rows_d.setdefault(k2, {"Kto": kto_disp(c), "Kraj": kraj(c),
                                   "Typ": ("telefonistka" if grupowy(c) else "operator"),
                                   "Kurierów": 0})
        a["Kurierów"] += 1
        kr_d[kraj(c)] = kr_d.get(kraj(c), 0) + 1
    return {
        "diamenty": len(diamenty), "tel": len(d_tel), "op": len(d_op),
        "proc": (f"{round(100*len(diamenty)/len(K.calls))}%" if K.calls else "—"),
        "wiersze": sorted(rows_d.values(), key=lambda r: -r["Kurierów"]),
        "per_kraj": " · ".join(f"{k}: {v}" for k, v in sorted(kr_d.items())),
        "zwroty": len(zwroty),
        "zwroty_numery": ", ".join(sorted({str(c.get("numer_zamowienia") or "?") for c in zwroty})[:12]),
    }


KOL_KURIERZY = ["Kto", "Kraj", "Typ", "Kurierów"]


def kontrola(K):
    niepro = [c for c in K.calls if (c.get("wynik") or "") == "nieproduktywne"] + K.nie_rozmowy
    z_ozn = [c for c in K.calls if c.get("oznaczenia")]
    return {
        "niepro": [{
            "NR ZAMÓWIENIA": c.get("numer_zamowienia", ""),
            "KTO": kto_disp(c),
            "ID WPISU": str(c.get("post_id") or "—"),
            "GODZINA": c.get("forum_godzina") or c.get("godzina", ""),
            "KRAJ": kraj(c),
            "STATUS": status(c),
            "TREŚĆ": (str(c.get("tresc") or "")[:90] or "—"),
        } for c in sorted(niepro, key=mom, reverse=True)],
        "z_ozn": [{
            "NR ZAMÓWIENIA": c.get("numer_zamowienia", ""),
            "DO ZROBIENIA": ", ".join(ETYK.get(o, o) for o in (c.get("oznaczenia") or [])),
            "STATUS": status(c),
            "ID WPISU": str(c.get("post_id") or "—"),
            "KRAJ": kraj(c),
        } for c in sorted(z_ozn, key=mom, reverse=True)],
    }


KOL_NIEPRO = ["NR ZAMÓWIENIA", "KTO", "ID WPISU", "GODZINA", "KRAJ", "STATUS", "TREŚĆ"]
KOL_Z_OZN = ["NR ZAMÓWIENIA", "DO ZROBIENIA", "STATUS", "ID WPISU", "KRAJ"]
