# Silnik rejestru telefonów — wierny port bloku tab_telefony z żywego legacy
# (kanoniczny app.py Wieżowca TEST). Czysta logika: wchodzą listy rekordów
# (jak z ew_phone_log/{dzień}/{calls,delegacje,obsada}), wychodzą gotowe tabele.
# Decyzja właścicielki (2026-08-20): „ma być tak jak w obecnej zakładce".
# Jedyne świadome odstępstwo: łańcuch ruchów (PODJĘTE) budowany dla numeru
# WŁASNEGO wiersza — legacy przez pomyłkę używało zmiennej z poprzedniej pętli.
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Warsaw")
KONIEC_DNIA = 17          # koniec dnia pracy
PROG_H = 6                # termin = 6 godzin ROBOCZYCH od wpisu do odpowiedzi
FORUM_BASE = "https://f15.pmgtechnik.com"

# Jednolity słownik + tolerancja starych oznaczeń (dane sprzed zmiany).
STAT = {
    "ustalono_termin": "USTALONO TERMIN",
    "ustalono_termin_na_termin": "USTALONO TERMIN NA TERMIN",
    "nieodebral": "NIEODEBRAŁ",
    "nieproduktywne": "NIEPRODUKTYWNE",
    "konkret": "USTALONO TERMIN", "przelozenie": "USTALONO TERMIN NA TERMIN",
    "brak_kontaktu": "NIEODEBRAŁ", "kontakt_bez_konkretu": "NIEPRODUKTYWNE",
    "do_oceny": "⏳ DO OCENY",
    "bez_rozmowy": "— WPIS BEZ ROZMOWY",
    "archiwum": "📦 ZARCHIWIZOWANE (bez oceny)",
    "zwrot": "ZWROT TOWARU",
    "zly_numer": "☎️✖ ZŁY NUMER (nie rozmowa)",
    "brak_telefonu": "— NIE ZADZWONIŁA (nie rozmowa)",
}
NIE_ROZMOWA = ("zly_numer", "brak_telefonu", "bez_rozmowy", "archiwum")
SKUTECZNE = ("ustalono_termin", "ustalono_termin_na_termin", "konkret", "przelozenie", "zwrot")
OCENIONE = ("ustalono_termin", "ustalono_termin_na_termin", "nieodebral", "nieproduktywne",
            "zwrot", "konkret", "przelozenie", "brak_kontaktu", "kontakt_bez_konkretu")

KAT2 = {"ustalono_termin": "TERMIN", "konkret": "TERMIN",
        "ustalono_termin_na_termin": "TERMIN NA TERMIN", "przelozenie": "TERMIN NA TERMIN",
        "nieodebral": "NIEODEBRANE", "brak_kontaktu": "NIEODEBRANE"}
# zwrot pod NIEEFEKTYWNE — TYLKO w podsumowaniu osobowym (do skuteczności wchodzi)
KAT = {"ustalono_termin": "KURIER", "konkret": "KURIER",
       "ustalono_termin_na_termin": "TERMIN NA TERMIN", "przelozenie": "TERMIN NA TERMIN",
       "nieodebral": "NIEODEBRANE", "brak_kontaktu": "NIEODEBRANE",
       "nieproduktywne": "NIEEFEKTYWNE", "kontakt_bez_konkretu": "NIEEFEKTYWNE",
       "zwrot": "NIEEFEKTYWNE"}
GRUPA_JEZ = {"DE": "DE", "FR": "FR", "PL": "PL", "UK": "ENG", "UKPL": "ENG"}

# Wpisy niebędące prośbą o telefon — zostają w bazie, nie tworzą wierszy.
NIE_TELEFON = re.compile(
    r"kana[łl] telefoniczny wyczerpany|przechodzimy na komunikacj[ęe] pisemn|"
    r"anulowanie delegacji|telefon nie jest ju[żz] potrzebny|"
    r"prosimy nie wykonywa[ćc] telefonu|pro[śs]ba o telefon[^\n]{0,20}nieaktualna",
    re.IGNORECASE)


def moment(r):
    return f'{r.get("_dzien", "")} {r.get("godzina", "00:00")}'


def dt(r):
    try:
        return datetime.strptime(moment(r), "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except Exception:
        return None


def biz_min(a, b):
    """Minuty ROBOCZE (9-17, pon-pt) między dwoma momentami."""
    if not a or not b or b <= a:
        return 0
    tot, cur = 0, a
    for _ in range(60):
        if cur >= b:
            break
        s = cur.replace(hour=9, minute=0, second=0, microsecond=0)
        e = cur.replace(hour=KONIEC_DNIA, minute=0, second=0, microsecond=0)
        if cur.weekday() < 5:
            od, do = max(cur, s), min(b, e)
            if do > od:
                tot += (do - od).total_seconds() / 60
        cur = (cur + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return tot


def kto(c):
    return c.get("operator") or "?"


def grupowy(c):
    return c.get("zrodlo") == "telefonista_zewn"


def kraj(r):
    return str(r.get("grupa") or "?")


def osoba(c):
    if not grupowy(c):
        return kto(c)
    return (c.get("osoba") or "").strip() or "nie udało się określić"


def kto_disp(c):
    if not grupowy(c):
        return kto(c)
    os_ = (c.get("osoba") or "").strip()
    return f'{kto(c)} / {os_}' if os_ else f'{kto(c)} / (nie udało się określić)'


def status(c):
    if not c:
        return ""
    w = c.get("wynik") or ""
    s = STAT.get(w, w)
    if c.get("ocena_reczna"):
        s += " ✍️"
    elif c.get("ocena_zrodlo") == "auto":
        s += " 🤖"
    return (s + " (kurier)") if (c.get("kurier_ustalony") and s == "USTALONO TERMIN") else s


def z_ust(c):
    return (c.get("wynik") or "") in SKUTECZNE


def oceniony(c):
    return (c.get("wynik") or "") in OCENIONE


def jakosc(lst):
    """(procent, ile_ocenionych) — telefony 'do oceny' nie zaniżają wyniku."""
    oc = [c for c in lst if oceniony(c)]
    if not oc:
        return 0, 0
    return round(100 * sum(1 for c in oc if z_ust(c)) / len(oc)), len(oc)


def link_md(url, pid):
    p = str(pid or "").strip()
    if not p:
        return ""
    if url and str(url).startswith("http"):
        return str(url) if "#odp-" in str(url) else f"{url}#odp-{p}"
    return f"{FORUM_BASE}/Wpisy/detailWpis?id={p}&do_odpid={p}#odp-{p}"


def termin_txt(bm):
    if bm is None:
        return ""
    h, m = int(bm // 60), int(bm % 60)
    op = (f"+{h}h {m}min" if h else f"+{m}min")
    return (f"✅ {op}" if bm <= PROG_H * 60 else f"❌ {op}")


def jest_telefoniczny(d):
    tr = str(d.get("tresc") or d.get("tresc_skrot") or "")
    return not (tr and NIE_TELEFON.search(tr))


def przelicz(dni, calls_zrodlo, deleg_zrodlo, obsada_zrodlo, *, teraz=None, szukaj_nr=""):
    """Przelicza rejestr jak żywa zakładka.

    dni — lista 'YYYY-MM-DD' wybranego zakresu; calls_zrodlo/deleg_zrodlo mogą
    zawierać też rekordy SPOZA zakresu (okna historyczne: delegacje -30 dni,
    rozmowy -14/+5 — jak w legacy); rekordy niosą "_dzien" i "_id".
    """
    teraz = teraz or datetime.now(TZ)
    dni_set = set(dni)

    # jak w legacy: _deleg i _deleg_ext dzielą OBIEKTY, _calls i _calls_ext to osobne kopie
    deleg_ext = [dict(d) for d in deleg_zrodlo]
    deleg = [d for d in deleg_ext if d.get("_dzien") in dni_set]
    calls_ext = [dict(c) for c in calls_zrodlo]
    calls = [dict(c) for c in calls_zrodlo if c.get("_dzien") in dni_set]
    obsada = [dict(o) for o in obsada_zrodlo if o.get("_dzien") in dni_set]

    # ── odsiew z LICZB (nie z widoku) ──
    calls_pelne = list(calls)
    nie_rozmowy = [c for c in calls if (c.get("wynik") or "") in ("zly_numer", "brak_telefonu")]
    calls = [c for c in calls if (c.get("wynik") or "") not in ("zly_numer", "brak_telefonu")]
    calls_ext = [c for c in calls_ext if (c.get("wynik") or "") not in ("zly_numer", "brak_telefonu")]
    bez_rozmowy = [c for c in calls if (c.get("wynik") or "") == "bez_rozmowy"]
    calls = [c for c in calls if (c.get("wynik") or "") != "bez_rozmowy"]
    calls_ext = [c for c in calls_ext if (c.get("wynik") or "") != "bez_rozmowy"]
    zlecenia = [d for d in deleg if (d.get("typ") or "zlecenie") == "zlecenie"]

    cbn, dbn = {}, {}
    for c in calls_ext:
        cbn.setdefault(str(c.get("numer_zamowienia") or "").strip(), []).append(c)
    for d in deleg_ext:
        dbn.setdefault(str(d.get("numer_zamowienia") or "").strip(), []).append(d)

    # Telefon operatora, PO KTÓRYM powstał wpis — wywołał go, więc nie może go wykonywać.
    for c in calls_ext:
        c["_wpis_po"] = None
        if not grupowy(c):
            k = sorted([d for d in dbn.get(str(c.get("numer_zamowienia") or "").strip(), [])
                        if moment(d) >= moment(c)], key=moment)
            c["_wpis_po"] = k[0] if k else None

    # Zlecenie domyka WYŁĄCZNIE odpowiedź napisana pod naszym wpisem (albo podbiciem).
    odp_pod_id = {str(c.get("zlecenie_post_id") or "").strip()
                  for c in calls_ext if str(c.get("zlecenie_post_id") or "").strip()}
    pon_id = {}
    for p in deleg_ext:
        if (p.get("typ") or "") == "ponaglenie":
            pon_id.setdefault(str(p.get("numer_zamowienia") or "").strip(), set()).add(
                str(p.get("id_postu") or "").strip())

    MIN_ODSTEP = timedelta(minutes=2)
    for z in deleg_ext:
        nr_z = str(z.get("numer_zamowienia") or "").strip()
        if (z.get("typ") or "") == "ponaglenie":
            moje = {str(z.get("id_postu") or "").strip()}
        else:
            wlasny = str(z.get("id_postu") or "").strip()
            moje = ({wlasny} | pon_id.get(nr_z, set())) - (odp_pod_id - {wlasny})
        moje.discard("")
        po = []
        for c in cbn.get(nr_z, []):
            pid_c = str(c.get("zlecenie_post_id") or "").strip()
            if pid_c:
                if pid_c not in moje:
                    continue                  # wisi pod innym wpisem — nie nasza sprawa
            elif grupowy(c):
                continue                      # telefonistka BEZ powiązania: nie zgadujemy
            else:
                # telefon operatora z woreczka — po czasie, ale nie ten, który wpis wywołał
                if c.get("_wpis_po") is z or not dt(c) or not dt(z):
                    continue
                if dt(c) < dt(z) + MIN_ODSTEP:
                    continue
            if dt(c) and dt(z) and dt(c) < dt(z):
                continue                      # rozmowa nie może być wcześniejsza niż zlecenie
            po.append(c)
        po.sort(key=moment)
        z["_call"] = po[-1] if po else None   # AKTUALNY STAN SPRAWY = najnowsza odpowiedź
        z["_call_wcz"] = None
        z["_ile_rozmow"] = len(po)

    potrzebne_id = {str(c.get("zlecenie_post_id") or "").strip()
                    for c in calls if str(c.get("zlecenie_post_id") or "").strip()}

    def aktywne_w_zakresie(z):
        if z.get("_dzien") in dni_set:
            return True
        if str(z.get("id_postu") or "").strip() in potrzebne_id:
            return True
        cc = z.get("_call")
        if cc and cc.get("_dzien") in dni_set:
            return True
        nr = str(z.get("numer_zamowienia") or "").strip()
        return any(p.get("_dzien") in dni_set for p in deleg_ext
                   if (p.get("typ") or "") in ("ponaglenie", "raport")
                   and str(p.get("numer_zamowienia") or "").strip() == nr)

    id_po_tel = {str(c.get("zlec_po_tel") or "").strip()
                 for c in calls if str(c.get("zlec_po_tel") or "").strip()}
    nr_z_korzeniem = {str(d.get("numer_zamowienia") or "").strip() for d in deleg_ext
                      if (d.get("typ") or "zlecenie") == "zlecenie"}

    def tworzy_wiersz(d):
        typ_d = (d.get("typ") or "zlecenie")
        if typ_d == "zlecenie":
            return True
        if str(d.get("id_postu") or "").strip() in id_po_tel:
            return True
        # podbicie osierocone — brak korzenia w rejestrze
        return str(d.get("numer_zamowienia") or "").strip() not in nr_z_korzeniem

    zlec_only = [d for d in deleg_ext
                 if tworzy_wiersz(d) and jest_telefoniczny(d) and aktywne_w_zakresie(d)]
    # kilka osieroconych podbić jednej sprawy → zostaje NAJSTARSZE jako korzeń
    widziane_os, zlec_tmp = set(), []
    for d in sorted(zlec_only, key=moment):
        nr_d = str(d.get("numer_zamowienia") or "").strip()
        sierota = ((d.get("typ") or "zlecenie") != "zlecenie"
                   and nr_d not in nr_z_korzeniem
                   and str(d.get("id_postu") or "").strip() not in id_po_tel)
        if sierota:
            if nr_d in widziane_os:
                continue
            widziane_os.add(nr_d)
        zlec_tmp.append(d)
    zlec_only = zlec_tmp

    # KORZEŃ MAX RAZ: podbicie nie tworzy drugiego wiersza — wciąga korzeń do swojego dnia.
    pon_only = [d for d in deleg_ext if (d.get("typ") or "") == "ponaglenie"
                and str(d.get("id_postu") or "").strip() not in odp_pod_id]
    pon_bn = {}
    for p in pon_only:
        pon_bn.setdefault(str(p.get("numer_zamowienia") or "").strip(), []).append(p)
    nr_licz = {}
    for z in sorted(zlec_only, key=moment):
        nr = str(z.get("numer_zamowienia") or "").strip()
        nr_licz[nr] = nr_licz.get(nr, 0) + 1
        z["_proba_nr"] = nr_licz[nr]
        pons = [p for p in pon_bn.get(nr, []) if moment(p) >= moment(z)
                and (not z.get("_call") or moment(p) <= moment(z["_call"]))]
        z["_pon"] = len(pons)
        z["_pon_ostatni"] = moment(sorted(pons, key=moment)[-1]) if pons else ""

    pr = {}
    for c in sorted(calls_ext, key=moment):
        n = str(c.get("numer_zamowienia") or "").strip()
        pr[n] = pr.get(n, 0) + 1
        c["_proba"] = pr[n]
    for c in calls_ext:
        c["_prazem"] = pr.get(str(c.get("numer_zamowienia") or "").strip(), 1)

    gr_koniec = datetime.strptime(dni[-1], "%Y-%m-%d").replace(
        hour=KONIEC_DNIA, tzinfo=TZ)

    def niewyk_do(z, gran):
        cc = z.get("_call")
        if not cc:
            return True
        d = dt(cc)
        return bool(d and d > gran)

    # Anulowane nie są „niewykonane" — telefon przestał być potrzebny.
    niewyk = [z for z in zlecenia if not z.get("anulowane")
              and niewyk_do(z, min(gr_koniec, teraz))]

    jez_map = {}
    for o in sorted(obsada, key=lambda x: (x.get("_dzien", ""), x.get("od_godziny", ""))):
        jez_map[(o.get("operator"), kraj(o))] = o.get("jezyki") or []

    # ── wiersze głównej tabeli ──
    rap_bn = {}
    for d in deleg_ext:
        if (d.get("typ") or "") == "raport":
            rap_bn.setdefault(str(d.get("numer_zamowienia") or "").strip(), []).append(d)

    def ciag_ruchow(nr, od=None):
        kroki = []
        for c2 in cbn.get(nr, []):
            if od and dt(c2) and dt(od) and dt(c2) < dt(od):
                continue
            kroki.append({
                "t": moment(c2),
                "txt": ((f'💬 FORUM — {kto(c2)} / {osoba(c2)}' if grupowy(c2)
                         else f'📞 SESJA — {kto(c2)}')
                        + f' · {moment(c2)[11:]} ({status(c2)})'),
                "kur": bool(c2.get("kurier_ustalony")),
            })
        for d2 in rap_bn.get(nr, []):
            if od and dt(d2) and dt(od) and dt(d2) < dt(od):
                continue
            kroki.append({"t": moment(d2),
                          "txt": f'📋 raport → {d2.get("do_kogo") or "operatorzy"}', "kur": False})
        for p2 in deleg_ext:
            if str(p2.get("numer_zamowienia") or "").strip() != nr:
                continue
            if (p2.get("typ") or "") != "ponaglenie":
                continue
            if od and dt(p2) and dt(od) and dt(p2) < dt(od):
                continue
            kroki.append({"t": moment(p2),
                          "txt": (f'🤖 podbicie — chatoszturek · {moment(p2)[11:]}'
                                  if p2.get("bot")
                                  else f'🔁 podbicie — {p2.get("zlecil") or "?"} · {moment(p2)[11:]}'),
                          "kur": False})
        kroki.sort(key=lambda r: r["t"])
        if not kroki:
            return ""
        txt = " → ".join(k["txt"] for k in kroki)
        if any(k["kur"] for k in kroki):
            txt += " → 💎 kurier zamówiony"
        return txt

    def jez_calla(c):
        return (str(c.get("jezyk") or "").upper().strip()
                or GRUPA_JEZ.get(kraj(c).upper(), ""))

    def telefon_wiarygodny(c):
        lg = {str(j).upper() for j in jez_map.get((kto(c), kraj(c)), [])}
        js = jez_calla(c)
        return True if (not lg or not js) else (js in lg)

    calls_op = [c for c in calls if not grupowy(c)]
    podejrzane = [c for c in calls_op if not telefon_wiarygodny(c)]
    r_all = []

    # telefony operatorów; te zakończone zleceniem dołączamy do wiersza zlecenia
    tel_przed_zlec = {}
    zlec_po_id = {str(d.get("id_postu") or "").strip(): d
                  for d in deleg_ext if str(d.get("id_postu") or "").strip()}
    for c in calls_op:
        po_wpis = None
        pid_z = str(c.get("zlec_po_tel") or "").strip()
        pid_c = str(c.get("post_id") or "").strip()
        if pid_z and pid_z in zlec_po_id:
            po_wpis = zlec_po_id[pid_z]
        elif pid_c and pid_c in zlec_po_id:
            po_wpis = zlec_po_id[pid_c]
        else:
            t_c = dt(c)
            kand = sorted([d for d in dbn.get(str(c.get("numer_zamowienia") or "").strip(), [])
                           if dt(d) and t_c and dt(d) >= t_c - timedelta(minutes=15)], key=moment)
            po_wpis = kand[0] if kand else None
        if po_wpis:
            tel_przed_zlec[str(po_wpis.get("id_postu") or "").strip()] = c
            continue
        r_all.append({
            "NR ZAMÓWIENIA": c.get("numer_zamowienia", ""),
            "WPIS": link_md(c.get("link"), c.get("post_id")),
            "ZLECONO": moment(c),
            "OD KOGO": f'{kto_disp(c)} ({kraj(c)})',
            "DO KOGO": (("Telefoniści — kolejna próba"
                         if (c.get("wynik") or "") in ("nieodebral", "brak_kontaktu", "zly_numer")
                         else "raport do operatorów")
                        if c.get("post_id") else "— telefon bez wpisu"),
            "PODJĘTE": (ciag_ruchow(str(c.get("numer_zamowienia") or "").strip(), c)
                        or (f'📞 SESJA — {kto_disp(c)} · {moment(c)[11:]}')),
            "CZY W TERMINIE": "— (telefon w sesji, bez oczekiwania)",
            "STATUS": status(c),
            "UWAGI": ((f'wykryte {c.get("wykryte_dnia")} · '
                       if (c.get("wykryte_dnia") and c.get("wykryte_dnia") != c.get("_dzien")) else "")
                      + (("telefon operatora → zlecenie kolejnej próby"
                          if (c.get("wynik") or "") in ("nieodebral", "brak_kontaktu", "zly_numer")
                          else "telefon operatora → raport z ustaleń")
                         if c.get("post_id") else "telefon operatora")
                      + ("" if telefon_wiarygodny(c)
                         else f' · ⚠️ język {jez_calla(c) or "?"} poza przypisanymi')),
        })

    # RAPORT bez zlecenia = własny wiersz
    nr_ze_zlec = {str(z.get("numer_zamowienia") or "").strip() for z in zlec_only}
    rap_solo = []
    for nr_r, lst_r in rap_bn.items():
        if nr_r in nr_ze_zlec:
            continue
        rap_solo.append(sorted(lst_r, key=moment)[-1])
    for rr in rap_solo:
        nr_rr = str(rr.get("numer_zamowienia") or "").strip()
        cc_rr = None
        for c3 in sorted(cbn.get(nr_rr, []), key=moment):
            if not grupowy(c3):
                cc_rr = c3
        r_all.append({
            "NR ZAMÓWIENIA": nr_rr,
            "WPIS": link_md(rr.get("link"), rr.get("id_postu")),
            "ZLECONO": moment(rr),
            "OD KOGO": f'{rr.get("zlecil", "")} ({kraj(rr)})',
            "DO KOGO": rr.get("do_kogo") or "raport do operatorów",
            "PODJĘTE": (ciag_ruchow(nr_rr) or f'📋 raport · {moment(rr)[11:]}'),
            "CZY W TERMINIE": "— (telefon w sesji, bez oczekiwania)",
            "STATUS": status(cc_rr),
            "UWAGI": "telefon operatora → raport z ustaleń",
        })

    # zlecenia na forum + podjęcia
    for z in sorted(zlec_only, key=moment, reverse=True):
        nr_z = str(z.get("numer_zamowienia") or "").strip()
        cc = z.get("_call")
        t0, t1 = dt(z), (dt(cc) if cc else None)
        bm_ost, pid_ost, link_ost = None, None, None
        uw = ("↳ podbicie" if z.get("typ") == "ponaglenie" else "zlecenie") \
             + (" · wpis ręczny" if z.get("recznie") else "")
        n_wp = 1 + int(z.get("_pon", 0) or 0)
        if n_wp > 1:
            uw += f" · wpisów w sprawie: {n_wp}"
        if not cc and not z.get("anulowane"):
            uw += " · brak telefonu — tylko wpisy"
        if cc:
            pid_odp = str(cc.get("zlecenie_post_id") or "").strip()
            t0_real = t0
            if pid_odp and pid_odp != str(z.get("id_postu") or "").strip():
                pid_ost = pid_odp
                for p2 in deleg_ext:
                    if str(p2.get("id_postu") or "").strip() == pid_odp:
                        t0_real = dt(p2) or t0
                        link_ost = p2.get("link")
                        break
            if t0_real and t1:
                bm_ost = biz_min(t0_real, t1)
                if bm_ost > 2 * 480:
                    uw += " · po terminie"
            tel_pocz = tel_przed_zlec.get(str(z.get("id_postu") or "").strip())
            od_kroku = tel_pocz or z
            podj = ciag_ruchow(nr_z, od_kroku) or (
                f'💬 FORUM — {kto(cc)} / {osoba(cc)} · {moment(cc)[11:]}' if grupowy(cc)
                else f'📞 SESJA — {kto(cc)} z woreczka · {moment(cc)[11:]}')
            if cc.get("_dzien") not in dni_set:
                uw += f' · odpowiedź z {cc.get("_dzien")}'
        elif z.get("anulowane"):
            podj = "🚫 ANULOWANE"
        else:
            tel_pocz = tel_przed_zlec.get(str(z.get("id_postu") or "").strip())
            podj = ((f'📞 SESJA — {kto_disp(tel_pocz)} · {moment(tel_pocz)[11:]} '
                     f'({status(tel_pocz)}) → ⏳ czeka') if tel_pocz
                    else "⏳ czeka na aktualizację")
            if t0 and biz_min(t0, teraz) > 960:
                uw += " · ⚠️ przeterminowane (>2 dni robocze)"
        r_all.append({
            "NR ZAMÓWIENIA": z.get("numer_zamowienia", ""),
            "WPIS": link_md(link_ost or z.get("link"), pid_ost or z.get("id_postu")),
            "ZLECONO": moment(z),
            "OD KOGO": f'{z.get("zlecil", "")} ({kraj(z)})',
            "DO KOGO": z.get("do_kogo", ""),
            "PODJĘTE": podj,
            "CZY W TERMINIE": (termin_txt(bm_ost) if bm_ost is not None else "⏳ czeka"),
            "STATUS": status(cc),
            "UWAGI": uw.replace("zlecenie · ", "").strip(" ·") or "—",
        })

    if szukaj_nr:
        r_all = [r for r in r_all if szukaj_nr in str(r.get("NR ZAMÓWIENIA") or "")]
    r_all = sorted(r_all, key=lambda r: r["ZLECONO"], reverse=True)

    byz = {}
    for z in zlec_only:
        a = byz.setdefault((z.get("zlecil") or "?", kraj(z)),
                           {"Operator": z.get("zlecil") or "?", "Grupa": kraj(z),
                            "Zlecił": 0, "Podjęte": 0, "Czeka": 0})
        a["Zlecił"] += 1
        a["Podjęte" if z.get("_call") else "Czeka"] += 1
    kto_zlecil = sorted(byz.values(), key=lambda x: -x["Zlecił"])

    # ── telefony do zleceń z tego dnia (kotwicą jest ZLECENIE, nie data rozmowy) ──
    id_zlec = {str(z.get("id_postu") or "").strip() for z in zlec_only
               if str(z.get("id_postu") or "").strip()}
    nr_zlec = {str(z.get("numer_zamowienia") or "").strip() for z in zlec_only}
    do_zlec = {}
    for c4 in calls_ext:
        nr4 = str(c4.get("numer_zamowienia") or "").strip()
        pid_odp4 = str(c4.get("zlecenie_post_id") or "").strip()
        pid_tel4 = str(c4.get("zlec_po_tel") or "").strip()
        pid_rap4 = str(c4.get("post_id") or "").strip()
        nalezy = (pid_odp4 in id_zlec or pid_tel4 in id_zlec or pid_rap4 in id_zlec)
        if not nalezy and not (pid_odp4 or pid_tel4 or pid_rap4):
            nalezy = nr4 in nr_zlec        # starsze rozmowy bez numerów — po numerze        # starsze rozmowy bez numerów — po numerze
        if not nalezy:
            continue
        kto4 = kto_disp(c4)
        a4 = do_zlec.setdefault(kto4, {"KTO": kto4, "ŁĄCZNIE": 0, "TERMIN": 0,
                                       "TERMIN NA TERMIN": 0, "NIEODEBRANE": 0, "INNE": 0})
        a4["ŁĄCZNIE"] += 1
        a4[KAT2.get(c4.get("wynik") or "", "INNE")] += 1
    telefony_do_zlecen = sorted(do_zlec.values(), key=lambda r: -r["ŁĄCZNIE"])

    # ── podsumowanie osobowe ──
    role_dni = {}
    for o in obsada:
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

    osoby_agg = {}
    for c in calls:
        nk = kto_disp(c)
        a = osoby_agg.setdefault(nk, {"Kto": nk, "_grup": grupowy(c), "_kraje": set(),
                                      "TERMIN NA TERMIN": 0, "KURIER": 0, "NIEODEBRANE": 0,
                                      "NIEEFEKTYWNE": 0, "_tel": 0, "_skut": 0})
        a["_kraje"].add(kraj(c))
        a["_tel"] += 1
        kat = KAT.get(c.get("wynik") or "")
        if kat:
            a[kat] += 1
        if z_ust(c):
            a["_skut"] += 1
    zlec_os = {}
    for z in zlec_only:
        nk = str(z.get("zlecil") or "?").strip()
        zlec_os[nk] = zlec_os.get(nk, 0) + 1
    for nk in zlec_os:
        osoby_agg.setdefault(nk, {"Kto": nk, "_grup": False, "_kraje": set(),
                                  "TERMIN NA TERMIN": 0, "KURIER": 0, "NIEODEBRANE": 0,
                                  "NIEEFEKTYWNE": 0, "_tel": 0, "_skut": 0})

    osoby = []
    for nk, a in osoby_agg.items():
        osoby.append({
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
    osoby.sort(key=lambda r: (-r["TELEFONY"], -r["ZLECIŁ"]))

    nw_kraj = {}
    for z in niewyk:
        nw_kraj[kraj(z)] = nw_kraj.get(kraj(z), 0) + 1

    # ── „Telefonistki vs operatorzy dzwoniący" — per kraj, zawsze OBA wiersze ──
    kraje_vs = sorted({kraj(c) for c in calls} | {kraj(z) for z in zlecenia}) or ["?"]
    vs_kraje = []
    for kr in kraje_vs:
        cl_k = [c for c in calls if kraj(c) == kr]
        if not cl_k:
            continue                      # kraj bez żadnej rozmowy — pomijany
        tel_g = [c for c in cl_k if grupowy(c)]
        ope_g = [c for c in cl_k if not grupowy(c)]
        for nazwa, grp, pierwszy in (("Telefonistki", tel_g, True),
                                     ("Operatorzy dzwoniący", ope_g, False)):
            proc, n_oc = jakosc(grp)
            if not n_oc:
                jak = "⏳ czeka"
            elif n_oc == len(grp):
                jak = f"{proc}%"
            else:
                jak = f"{proc}% (ocenione {n_oc} z {len(grp)})"
            vs_kraje.append({
                "Kraj": kr if pierwszy else "",
                "Grupa": nazwa,
                "Rozmowy": len(grp),
                "Z ustaleniami": sum(1 for c in grp if z_ust(c)),
                "Udział w kraju": f"{round(100 * len(grp) / len(cl_k))}%",
                "Jakość": jak,
            })

    # ── „Telefony zakończone kurierem" — PO STATUSIE, dedup per numer (najpóźniejsza) ──
    kur_by_nr, zwr_by_nr = {}, {}
    for c in calls:
        nr_c = str(c.get("numer_zamowienia") or "").strip()
        if not nr_c:
            continue
        w_c = c.get("wynik") or ""
        if w_c in ("ustalono_termin", "konkret"):
            kosz = kur_by_nr
        elif w_c == "zwrot":
            kosz = zwr_by_nr
        else:
            continue
        if nr_c not in kosz or moment(c) > moment(kosz[nr_c]):
            kosz[nr_c] = c
    diamenty = list(kur_by_nr.values())
    kur_osoby = {}
    for c in diamenty:
        klucz = (kto_disp(c), kraj(c))
        a = kur_osoby.setdefault(klucz, {
            "Kto": klucz[0], "Kraj": klucz[1],
            "Typ": "telefonistka" if grupowy(c) else "operator", "Kurierów": 0})
        a["Kurierów"] += 1
    kur_kraj = {}
    for c in diamenty:
        kur_kraj[kraj(c)] = kur_kraj.get(kraj(c), 0) + 1
    kurierzy = {
        "razem": len(diamenty),
        "telefonistki": sum(1 for c in diamenty if grupowy(c)),
        "operatorzy": sum(1 for c in diamenty if not grupowy(c)),
        "procent": (f"{round(100 * len(diamenty) / len(calls))}%" if calls else "—"),
        "osoby": sorted(kur_osoby.values(), key=lambda r: -r["Kurierów"]),
        "per_kraj": sorted(kur_kraj.items()),
        "zwroty": sorted(zwr_by_nr.keys()),
    }

    # ── historia spraw — pełny przebieg krok po kroku, zatory na górze ──
    nr_hist = ({str(z.get("numer_zamowienia") or "").strip() for z in zlec_only}
               | {str(c.get("numer_zamowienia") or "").strip() for c in calls}) - {""}
    kroki_nr = {}
    for d in deleg_ext:
        nr_d = str(d.get("numer_zamowienia") or "").strip()
        if nr_d not in nr_hist:
            continue
        typ_d, bot = (d.get("typ") or "zlecenie"), bool(d.get("bot"))
        if bot and typ_d == "ponaglenie":
            ik, tx = "🤖", "PONAGLENIE (automat)"
        elif bot:
            ik, tx = "🤖", "DELEGACJA (automat)"
        elif typ_d == "ponaglenie":
            ik, tx = "🔁", "PODBICIE wpisu"
        else:
            ik, tx = "📨", "ZLECENIE telefonu"
        if d.get("zlecil"):
            tx += f' · zlecił: {d.get("zlecil")}'
        if d.get("do_kogo"):
            tx += f' · do: {d.get("do_kogo")}'
        kroki_nr.setdefault(nr_d, []).append({
            "t": moment(d), "ik": ik, "tx": tx, "tel": False,
            "pid": str(d.get("id_postu") or "").strip(), "link": d.get("link"),
            "anulowane": bool(d.get("anulowane")),
        })
    for c in calls_ext:
        nr_c = str(c.get("numer_zamowienia") or "").strip()
        if nr_c not in nr_hist:
            continue
        if grupowy(c):
            os_ = (c.get("osoba") or "").strip()
            tx = (f'ODPOWIEDŹ na forum — {kto(c)} / {os_}' if os_
                  else f'ODPOWIEDŹ na forum — {kto(c)} (osoba nierozpoznana)')
            ik = "💬"
        else:
            ik, tx = "📞", f'TELEFON w sesji — {kto(c)}'
        tx += f' · {status(c)}'
        kroki_nr.setdefault(nr_c, []).append({
            "t": moment(c), "ik": ik, "tx": tx, "tel": True,
            "pid": str(c.get("post_id") or c.get("zlecenie_post_id") or "").strip(),
            "link": c.get("link"), "anulowane": False,
        })
    historia = []
    for nr_h, kroki in kroki_nr.items():
        kroki.sort(key=lambda k: k["t"])
        if kroki[0]["t"][:10] not in dni_set:
            continue                      # kotwicą karty jest dzień PIERWSZEGO kroku
        dts = [datetime.strptime(k["t"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
               for k in kroki]
        poprz = None
        for k, d_k in zip(kroki, dts):
            k["delta_min"] = int(biz_min(poprz, d_k)) if poprz else None
            k["link"] = link_md(k["link"], k["pid"]) if k["pid"] else ""
            poprz = d_k
        n_tel = sum(1 for k in kroki if k["tel"])
        czeka = n_tel == 0 and not any(k["anulowane"] for k in kroki)
        trwa = int(biz_min(dts[0], teraz) if czeka else biz_min(dts[0], dts[-1]))
        historia.append({"nr": nr_h, "zlecen": len(kroki) - n_tel, "telefonow": n_tel,
                         "trwa_min": trwa, "czeka": czeka, "kroki": kroki})
    historia.sort(key=lambda h: -h["trwa_min"])

    return {
        "vs_kraje": vs_kraje,
        "kurierzy": kurierzy,
        "historia": historia,
        "wiersze": r_all,
        "kto_zlecil": kto_zlecil,
        "telefony_do_zlecen": telefony_do_zlecen,
        "osoby": osoby,
        "niewykonane_kraj": nw_kraj,
        "nie_rozmowy": nie_rozmowy,
        "bez_rozmowy": bez_rozmowy,
        "podejrzane": podejrzane,
        "obsada": obsada,
        "calls_pelne": calls_pelne,
    }
