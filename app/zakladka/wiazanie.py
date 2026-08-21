# Odczyt dni, filtry i WIĄZANIE zleceń z rozmowami — pętle przeniesione 1:1 z legacy.
# Zmienne nazwane jak w legacy (bez wiodącego podkreślenia), zebrane w jednym obiekcie K.
from datetime import datetime, time, timedelta

from .narzedzia import (KON, TZ, dni_range, dt, grupowy, jest_telefoniczny, kraj,
                        mom, nr, teraz)


class Kontekst:
    """Worek na zmienne zakładki — odpowiednik lokalnych zmiennych bloku `with tab_telefony`."""


def zaladuj(magazyn, t_from, t_to, f_kraj, f_user):
    K = Kontekst()
    K.t_from, K.t_to = t_from, t_to
    dni = dni_range(t_from, t_to)
    dni_ext = dni_range(t_from - timedelta(days=14), t_to, extra=5)

    def pobierz(lista, sub):
        out = []
        for ds in lista:
            try:
                out.extend(magazyn.czytaj(ds, sub))      # rekordy z _dzien i _id
            except Exception:
                pass
        return out

    deleg = pobierz(dni, "delegacje")
    # Do DOPASOWANIA potrzebne są też zlecenia sprzed zakresu (30 dni wstecz).
    dni_hist = dni_range(t_from - timedelta(days=30), t_to, extra=5)
    deleg_ext = pobierz([d for d in dni_hist if d not in dni], "delegacje") + deleg
    calls = pobierz(dni, "calls")
    calls_ext = pobierz(dni_ext, "calls")
    obsada = pobierz(dni, "obsada")
    # (legacy pobiera też podkolekcję „nieocenione”, ale nigdzie jej nie używa)

    kraje_all = sorted({str(d.get("grupa") or "?") for d in deleg}
                       | {str(c.get("grupa") or "?") for c in calls}
                       | {str(o.get("grupa") or "?") for o in obsada})
    f_kraj = [k for k in (f_kraj or []) if k in kraje_all]
    if f_kraj:
        deleg = [d for d in deleg if str(d.get("grupa") or "?") in f_kraj]
        calls = [c for c in calls if str(c.get("grupa") or "?") in f_kraj]
        calls_ext = [c for c in calls_ext if str(c.get("grupa") or "?") in f_kraj]
        obsada = [o for o in obsada if str(o.get("grupa") or "?") in f_kraj]

    # filtr po użytkowniku — działa łącznie z filtrem kraju
    userzy = sorted({str(c.get("operator") or "") for c in calls if c.get("operator")}
                    | {str(d.get("zlecil") or "") for d in deleg if d.get("zlecil")}
                    | {str(o.get("operator") or "") for o in obsada if o.get("operator")})
    f_user = [u for u in (f_user or []) if u in userzy]
    if f_user:
        calls = [c for c in calls if str(c.get("operator") or "") in f_user]
        calls_ext = [c for c in calls_ext if str(c.get("operator") or "") in f_user]
        deleg = [d for d in deleg if str(d.get("zlecil") or "") in f_user
                 or str(d.get("do_kogo") or "") in f_user]
        obsada = [o for o in obsada if str(o.get("operator") or "") in f_user]

    # PEŁNY zbiór zostaje na potrzeby surowego logu — odsiewamy wyłącznie z LICZB.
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
        cbn.setdefault(nr(c), []).append(c)
    for d in deleg_ext:
        dbn.setdefault(nr(d), []).append(d)

    # Telefon operatora, PO KTÓRYM powstał wpis — nie może być liczony jako jego wykonanie.
    for c in calls_ext:
        c["_wpis_po"] = None
        if not grupowy(c):
            k = sorted([d for d in dbn.get(nr(c), []) if mom(d) >= mom(c)], key=mom)
            c["_wpis_po"] = k[0] if k else None

    # Numery wpisów, pod którymi padła odpowiedź — definicja MUSI być przed pętlą wiążącą.
    odp_pod_id = {str(c.get("zlecenie_post_id") or "").strip()
                  for c in calls_ext if str(c.get("zlecenie_post_id") or "").strip()}

    pon_id = {}
    for p in deleg_ext:
        if (p.get("typ") or "") == "ponaglenie":
            pon_id.setdefault(nr(p), set()).add(str(p.get("id_postu") or "").strip())

    MIN_ODSTEP = timedelta(minutes=2)
    nr_z = None
    for z in deleg_ext:
        nr_z = nr(z)
        # Podbicie z własnym wierszem wiąże WYŁĄCZNIE odpowiedź spod siebie.
        if (z.get("typ") or "") == "ponaglenie":
            moje = {str(z.get("id_postu") or "").strip()}
        else:
            wlasny = str(z.get("id_postu") or "").strip()
            # Odejmujemy TYLKO podbicia z odpowiedzią (mają własne wiersze).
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
                # telefon operatora z woreczka nie niesie numeru — wiążemy po czasie,
                # ale tylko gdy jest PÓŹNIEJSZY niż zlecenie i nie on je wywołał
                if c.get("_wpis_po") is z or not dt(c) or not dt(z):
                    continue
                if dt(c) < dt(z) + MIN_ODSTEP:
                    continue
            # TWARDY WARUNEK: rozmowa nie może być WCZEŚNIEJSZA niż zlecenie.
            if dt(c) and dt(z) and dt(c) < dt(z):
                continue
            po.append(c)
        po.sort(key=mom)
        # AKTUALNY STAN SPRAWY = NAJNOWSZA odpowiedź.
        z["_call"] = po[-1] if po else None
        z["_call_wcz"] = None
        z["_ile_rozmow"] = len(po)
    # Jak w legacy: `_nr_z` zostaje po pętli wiążącej i jest (niezmieniona) używana
    # w pętli wierszy zleceń — przenosimy to zachowanie bez poprawiania.
    K.nr_z_ostatni = nr_z

    # JEDEN WIERSZ NA ZLECENIE. Ponaglenia to nie nowe zlecenia — liczą się jako podbicia.
    dni_set = set(dni)
    potrzebne_id = {str(c.get("zlecenie_post_id") or "").strip()
                    for c in calls if str(c.get("zlecenie_post_id") or "").strip()}

    def aktywne_w_zakresie(z):
        if z.get("_dzien") in dni_set:
            return True
        if str(z.get("id_postu") or "").strip() in potrzebne_id:
            return True                       # należy do niego rozmowa z zakresu
        cc = z.get("_call")
        if cc and cc.get("_dzien") in dni_set:
            return True
        n = nr(z)
        # podbicie w zakresie WCIĄGA korzeń — to ruch wykonany tego dnia (także przez automat)
        return any(p.get("_dzien") in dni_set for p in deleg_ext
                   if (p.get("typ") or "") in ("ponaglenie", "raport") and nr(p) == n)

    id_po_tel = {str(c.get("zlec_po_tel") or "").strip()
                 for c in calls if str(c.get("zlec_po_tel") or "").strip()}

    # Numery zamówień, dla których w rejestrze JEST korzeń (typ=zlecenie).
    nr_z_korzeniem = {nr(d) for d in deleg_ext if (d.get("typ") or "zlecenie") == "zlecenie"}

    def tworzy_wiersz(d):
        typ_d = (d.get("typ") or "zlecenie")
        if typ_d == "zlecenie":
            return True
        if str(d.get("id_postu") or "").strip() in id_po_tel:
            return True
        # podbicie osierocone — brak korzenia w rejestrze
        return nr(d) not in nr_z_korzeniem

    zlec_only = [d for d in deleg_ext
                 if tworzy_wiersz(d) and jest_telefoniczny(d) and aktywne_w_zakresie(d)]
    # gdy sprawa ma kilka osieroconych podbić — zostawiamy NAJSTARSZE jako korzeń
    widziane_os = set()
    zlec_tmp = []
    for d in sorted(zlec_only, key=mom):
        nr_d = nr(d)
        sierota = ((d.get("typ") or "zlecenie") != "zlecenie"
                   and nr_d not in nr_z_korzeniem
                   and str(d.get("id_postu") or "").strip() not in id_po_tel)
        if sierota:
            if nr_d in widziane_os:
                continue
            widziane_os.add(nr_d)
        zlec_tmp.append(d)
    zlec_only = zlec_tmp

    # KORZEŃ MAX RAZ: podbicie NIE tworzy drugiego wiersza — wciąga korzeń do swojego dnia.
    pon_only = [d for d in deleg_ext if (d.get("typ") or "") == "ponaglenie"
                and str(d.get("id_postu") or "").strip() not in odp_pod_id]
    pon_bn = {}
    for p in pon_only:
        pon_bn.setdefault(nr(p), []).append(p)
    nr_licz = {}
    for z in sorted(zlec_only, key=mom):
        n = nr(z)
        nr_licz[n] = nr_licz.get(n, 0) + 1
        z["_proba_nr"] = nr_licz[n]
        pons = [p for p in pon_bn.get(n, []) if mom(p) >= mom(z)
                and (not z.get("_call") or mom(p) <= mom(z["_call"]))]
        z["_pon"] = len(pons)
        z["_pon_ostatni"] = mom(sorted(pons, key=mom)[-1]) if pons else ""

    pr = {}
    for c in sorted(calls_ext, key=mom):
        n = nr(c)
        pr[n] = pr.get(n, 0) + 1
        c["_proba"] = pr[n]
    for c in calls_ext:
        c["_prazem"] = pr.get(nr(c), 1)

    now = teraz()
    gr_koniec = datetime.combine(t_to, time(hour=KON), tzinfo=TZ)

    def niewyk_do(z, gran):
        cc = z.get("_call")
        if not cc:
            return True
        d = dt(cc)
        return bool(d and d > gran)

    # Anulowane zlecenia nie są „niewykonane” — telefon przestał być potrzebny.
    niewyk = [z for z in zlecenia if not z.get("anulowane") and niewyk_do(z, min(gr_koniec, now))]

    # języki z obsady (najświeższy wpis danej osoby w grupie)
    jez_map = {}
    for o in sorted(obsada, key=lambda x: (x.get("_dzien", ""), x.get("od_godziny", ""))):
        jez_map[(o.get("operator"), kraj(o))] = o.get("jezyki") or []

    K.dni, K.dni_ext, K.dni_set = dni, dni_ext, dni_set
    K.kraje_all, K.userzy, K.f_kraj, K.f_user = kraje_all, userzy, f_kraj, f_user
    K.deleg, K.deleg_ext, K.calls, K.calls_ext = deleg, deleg_ext, calls, calls_ext
    K.calls_pelne, K.nie_rozmowy, K.bez_rozmowy = calls_pelne, nie_rozmowy, bez_rozmowy
    K.obsada, K.zlecenia, K.cbn, K.dbn = obsada, zlecenia, cbn, dbn
    K.odp_pod_id, K.zlec_only, K.id_po_tel = odp_pod_id, zlec_only, id_po_tel
    K.now, K.gr_koniec, K.niewyk, K.jez_map = now, gr_koniec, niewyk, jez_map
    return K
