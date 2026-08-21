# Tabela „☎️ Zlecenia telefoniczne” + „👤 Kto zlecił telefony” + „📋 Telefony do zleceń z tego dnia”
# — wiersze budowane dokładnie jak w legacy (łącznie z kolejnością i treścią komórek).
import csv
import io
from datetime import timedelta

from .narzedzia import (KAT2, KOL, biz_min, dt, grupowy, jez_calla, kraj, kto, kto_disp,
                        link_md, mom, nr, osoba, status, telefon_wiarygodny, termin_txt)


def zbuduj(K, szukaj_nr):
    deleg_ext, cbn, zlec_only = K.deleg_ext, K.cbn, K.zlec_only

    # Raporty operatorów NIE są zleceniami — nie tworzą wierszy, ale są krokami ciągu.
    rap_bn = {}
    for d in deleg_ext:
        if (d.get("typ") or "") == "raport":
            rap_bn.setdefault(nr(d), []).append(d)

    def ciag_ruchow(n, od=None):
        """PEŁNY CIĄG ruchów telefonicznych sprawy w JEDNEJ komórce."""
        kroki = []
        for c2 in cbn.get(n, []):
            if od and dt(c2) and dt(od) and dt(c2) < dt(od):
                continue
            kroki.append({
                "dt": dt(c2), "t": mom(c2),
                "txt": ((f'💬 FORUM — {kto(c2)} / {osoba(c2)}' if grupowy(c2)
                         else f'📞 SESJA — {kto(c2)}')
                        + f' · {mom(c2)[11:]} ({status(c2)})'),
                "kur": bool(c2.get("kurier_ustalony")),
            })
        for d2 in rap_bn.get(n, []):
            if od and dt(d2) and dt(od) and dt(d2) < dt(od):
                continue
            kroki.append({"dt": dt(d2), "t": mom(d2),
                          "txt": f'📋 raport → {d2.get("do_kogo") or "operatorzy"}', "kur": False})
        for p2 in deleg_ext:
            if nr(p2) != n:
                continue
            if (p2.get("typ") or "") != "ponaglenie":
                continue
            if od and dt(p2) and dt(od) and dt(p2) < dt(od):
                continue
            kroki.append({"dt": dt(p2), "t": mom(p2),
                          "txt": (f'🤖 podbicie — chatoszturek · {mom(p2)[11:]}'
                                  if p2.get("bot")
                                  else f'🔁 podbicie — {p2.get("zlecil") or "?"} · {mom(p2)[11:]}'),
                          "kur": False})
        kroki.sort(key=lambda r: r["t"])
        if not kroki:
            return ""
        txt = " → ".join(k["txt"] for k in kroki)
        if any(k["kur"] for k in kroki):
            txt += " → 💎 kurier zamówiony"
        return txt

    calls_op = [c for c in K.calls if not grupowy(c)]
    r_all = []

    # ── telefony operatorów; te zakończone zleceniem dołączamy do wiersza zlecenia ──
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
            kand = sorted([d for d in K.dbn.get(nr(c), [])
                           if dt(d) and t_c and dt(d) >= t_c - timedelta(minutes=15)], key=mom)
            po_wpis = kand[0] if kand else None
        if po_wpis:
            tel_przed_zlec[str(po_wpis.get("id_postu") or "").strip()] = c
            continue
        r_all.append({
            "NR ZAMÓWIENIA": c.get("numer_zamowienia", ""),
            "WPIS": link_md(c.get("link"), c.get("post_id")),
            "ZLECONO": mom(c),
            "OD KOGO": f'{kto_disp(c)} ({kraj(c)})',
            "DO KOGO": (("Telefoniści — kolejna próba"
                         if (c.get("wynik") or "") in ("nieodebral", "brak_kontaktu", "zly_numer")
                         else "raport do operatorów")
                        if c.get("post_id") else "— telefon bez wpisu"),
            "PODJĘTE": (ciag_ruchow(nr(c), c)
                        or (f'📞 SESJA — {kto_disp(c)} · {mom(c)[11:]}')),
            "CZY W TERMINIE": "— (telefon w sesji, bez oczekiwania)",
            "STATUS": status(c),
            "UWAGI": ((f'wykryte {c.get("wykryte_dnia")} · '
                       if (c.get("wykryte_dnia") and c.get("wykryte_dnia") != c.get("_dzien")) else "")
                      + (("telefon operatora → zlecenie kolejnej próby"
                          if (c.get("wynik") or "") in ("nieodebral", "brak_kontaktu", "zly_numer")
                          else "telefon operatora → raport z ustaleń")
                         if c.get("post_id") else "telefon operatora")
                      + ("" if telefon_wiarygodny(c, K.jez_map)
                         else f' · ⚠️ język {jez_calla(c) or "?"} poza przypisanymi')),
        })

    # RAPORT bez zlecenia = własny wiersz.
    nr_ze_zlec = {nr(z) for z in zlec_only}
    rap_solo = []
    for nr_r, lst_r in rap_bn.items():
        if nr_r in nr_ze_zlec:
            continue
        lst_r = sorted(lst_r, key=mom)
        rap_solo.append(lst_r[-1])
    for rr in rap_solo:
        nr_rr = nr(rr)
        cc_rr = None
        for c3 in sorted(cbn.get(nr_rr, []), key=mom):
            if not grupowy(c3):
                cc_rr = c3
        r_all.append({
            "NR ZAMÓWIENIA": nr_rr,
            "WPIS": link_md(rr.get("link"), rr.get("id_postu")),
            "ZLECONO": mom(rr),
            "OD KOGO": f'{rr.get("zlecil", "")} ({kraj(rr)})',
            "DO KOGO": rr.get("do_kogo") or "raport do operatorów",
            "PODJĘTE": (ciag_ruchow(nr_rr) or f'📋 raport · {mom(rr)[11:]}'),
            "CZY W TERMINIE": "— (telefon w sesji, bez oczekiwania)",
            "STATUS": status(cc_rr),
            "UWAGI": "telefon operatora → raport z ustaleń",
        })

    # ── zlecenia na forum + podjęcia ──
    nr_z = K.nr_z_ostatni          # jak w legacy: zmienna z poprzedniej pętli (nie poprawiamy)
    for z in sorted(zlec_only, key=mom, reverse=True):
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
                f'💬 FORUM — {kto(cc)} / {osoba(cc)} · {mom(cc)[11:]}' if grupowy(cc)
                else f'📞 SESJA — {kto(cc)} z woreczka · {mom(cc)[11:]}')
            if cc.get("_dzien") not in K.dni_set:
                uw += f' · odpowiedź z {cc.get("_dzien")}'
        elif z.get("anulowane"):
            podj = "🚫 ANULOWANE"
        else:
            tel_pocz = tel_przed_zlec.get(str(z.get("id_postu") or "").strip())
            podj = ((f'📞 SESJA — {kto_disp(tel_pocz)} · {mom(tel_pocz)[11:]} '
                     f'({status(tel_pocz)}) → ⏳ czeka') if tel_pocz
                    else "⏳ czeka na aktualizację")
            if t0 and biz_min(t0, K.now) > 960:
                uw += " · ⚠️ przeterminowane (>2 dni robocze)"
        r_all.append({
            "NR ZAMÓWIENIA": z.get("numer_zamowienia", ""),
            "WPIS": link_md(link_ost or z.get("link"), pid_ost or z.get("id_postu")),
            "ZLECONO": mom(z),
            "OD KOGO": f'{z.get("zlecil", "")} ({kraj(z)})',
            "DO KOGO": z.get("do_kogo", ""),
            "PODJĘTE": podj,
            "CZY W TERMINIE": (termin_txt(bm_ost) if bm_ost is not None else "⏳ czeka"),
            "STATUS": status(cc),
            "UWAGI": uw.replace("zlecenie · ", "").strip(" ·") or "—",
        })

    info = None
    if szukaj_nr:
        r_all = [r for r in r_all if szukaj_nr in str(r.get("NR ZAMÓWIENIA") or "")]
        info = (f"🔍 Filtr: numer zawierający „{szukaj_nr}\" — {len(r_all)} wpisów. "
                f"Wyczyść pole, żeby wrócić do pełnej listy.")
    wiersze = sorted(r_all, key=lambda r: r["ZLECONO"], reverse=True)

    # 👤 Kto zlecił telefony — tylko gdy tabela niepusta (jak w legacy)
    kto_zlecil = []
    if r_all:
        byz = {}
        for z in zlec_only:
            a = byz.setdefault((z.get("zlecil") or "?", kraj(z)),
                               {"Operator": z.get("zlecil") or "?", "Grupa": kraj(z),
                                "Zlecił": 0, "Podjęte": 0, "Czeka": 0})
            a["Zlecił"] += 1
            a["Podjęte" if z.get("_call") else "Czeka"] += 1
        kto_zlecil = sorted(byz.values(), key=lambda x: -x["Zlecił"])

    return {"wiersze": wiersze, "info": info, "jest_tabela": bool(r_all),
            "kto_zlecil": kto_zlecil, "do_zlec": telefony_do_zlecen(K)}


def telefony_do_zlecen(K):
    """📋 Telefony do zleceń z tego dnia — kotwicą jest ZLECENIE, nie data rozmowy."""
    id_zlec = {str(z.get("id_postu") or "").strip() for z in K.zlec_only
               if str(z.get("id_postu") or "").strip()}
    nr_zlec = {nr(z) for z in K.zlec_only}
    do_zlec = {}
    for c4 in K.calls_ext:
        nr4 = nr(c4)
        pid_odp4 = str(c4.get("zlecenie_post_id") or "").strip()   # odpowiedź POD wpisem
        pid_tel4 = str(c4.get("zlec_po_tel") or "").strip()        # wpis POWSTAŁY po telefonie
        pid_rap4 = str(c4.get("post_id") or "").strip()            # raport z telefonu
        nalezy = (pid_odp4 in id_zlec or pid_tel4 in id_zlec or pid_rap4 in id_zlec)
        if not nalezy and not (pid_odp4 or pid_tel4 or pid_rap4):
            nalezy = nr4 in nr_zlec
        if not nalezy:
            continue
        kto4 = kto_disp(c4)
        a4 = do_zlec.setdefault(kto4, {"KTO": kto4, "ŁĄCZNIE": 0, "TERMIN": 0,
                                       "TERMIN NA TERMIN": 0, "NIEODEBRANE": 0, "INNE": 0})
        a4["ŁĄCZNIE"] += 1
        a4[KAT2.get(c4.get("wynik") or "", "INNE")] += 1
    return sorted(do_zlec.values(), key=lambda r: -r["ŁĄCZNIE"])


def csv_tekst(wiersze, kolumny):
    """CSV jak pandas.to_csv(index=False): nagłówek + wiersze, bez indeksu."""
    buf = io.StringIO()
    pisarz = csv.DictWriter(buf, fieldnames=kolumny, extrasaction="ignore", lineterminator="\n")
    pisarz.writeheader()
    for r in wiersze:
        pisarz.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in kolumny})
    return buf.getvalue()
