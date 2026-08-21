# „🕓 Historia spraw — pełny przebieg krok po kroku” — zbieranie kroków, czas trwania, karty HTML.
import html

from .narzedzia import FORUM_BASE, biz_min, dt, grupowy, kto, mom, nr, status


def karty(K):
    # Sprawa pojawia się w dniu, w którym ZACZĄŁ SIĘ jej wątek telefoniczny.
    # SPÓJNOŚĆ Z TABELĄ: historia buduje się z tych samych zdarzeń co tabela wyżej.
    nr_w_tabeli = {nr(z) for z in K.zlec_only} | {nr(c) for c in K.calls}
    hist = {}
    for z in K.deleg_ext:
        if nr(z) not in nr_w_tabeli:
            continue
        nrh = nr(z)
        if not nrh:
            continue
        bot = bool(z.get("bot"))
        pon = (z.get("typ") or "") == "ponaglenie"
        pid_h = str(z.get("id_postu") or "").strip()
        hist.setdefault(nrh, []).append({
            "t": mom(z), "dt": dt(z),
            "ico": ("🤖" if bot else ("🔁" if pon else "📨")),
            "txt": (("PONAGLENIE (automat)" if (bot and pon)
                     else ("DELEGACJA (automat)" if bot
                           else ("PODBICIE wpisu" if pon else "ZLECENIE telefonu")))
                    + f' · zlecił: {z.get("zlecil") or "?"}'
                    + (f' · do: {z.get("do_kogo")}' if z.get("do_kogo") else "")),
            "pid": pid_h, "link": z.get("link"),
            "typ": "deleg", "anul": bool(z.get("anulowane")),
        })
    for c in K.calls_ext:
        nrh = nr(c)
        if not nrh or nrh not in nr_w_tabeli:
            continue
        os_h = (c.get("osoba") or "").strip()
        kto_h = (f'{kto(c)} / {os_h}' if (grupowy(c) and os_h)
                 else (f'{kto(c)} (osoba nierozpoznana)' if grupowy(c) else kto(c)))
        hist.setdefault(nrh, []).append({
            "t": mom(c), "dt": dt(c),
            "ico": ("💬" if grupowy(c) else "📞"),
            "txt": (("ODPOWIEDŹ na forum — " if grupowy(c) else "TELEFON w sesji — ")
                    + kto_h + f' · {status(c)}'),
            "pid": str(c.get("post_id") or "").strip(), "link": c.get("link"),
            "typ": "tel",
        })

    # ── liczymy czas trwania i sortujemy ──
    out = []
    for nrh, kr in hist.items():
        kr.sort(key=lambda r: r["t"])
        # kotwica = PIERWSZY wpis telefoniczny sprawy; musi mieścić się w zakresie
        start = kr[0]["t"][:10] if kr else ""
        if start not in K.dni_set:
            continue
        dts = [r["dt"] for r in kr if r["dt"]]
        trwa = biz_min(dts[0], dts[-1]) if len(dts) > 1 else 0
        ile_tel = sum(1 for r in kr if r["typ"] == "tel")
        ile_zl = sum(1 for r in kr if r["typ"] == "deleg")
        czeka = (ile_tel == 0 and not any(r.get("anul") for r in kr))
        if czeka and dts:
            trwa = biz_min(dts[-1], K.now)
        out.append({"nr": nrh, "kroki": kr, "trwa": trwa,
                    "tel": ile_tel, "zl": ile_zl, "czeka": czeka})
    out.sort(key=lambda k: -k["trwa"])
    return out


def karty_html(karty_, limit):
    """Karty spraw jako HTML — te same style i kolory co w legacy (z escapingiem danych)."""
    e = html.escape
    out = []
    for k in karty_[:limit]:
        hh, mm = int(k["trwa"] // 60), int(k["trwa"] % 60)
        dni_r = int(k["trwa"] // 480)
        tr_txt = (f'{dni_r} dni rob.' if dni_r else
                  (f'{hh}h {mm}min' if hh else f'{mm} min'))
        kolor = ("var(--text-danger)" if k["trwa"] > 480 else
                 ("var(--text-warning)" if k["trwa"] > 360 else "var(--text-success)"))
        nag = (f'{k["zl"]} zlec. · {k["tel"]} tel. · '
               + (f'czeka {tr_txt}' if k["czeka"] else tr_txt))

        lin = []
        prev = None
        for r in k["kroki"]:
            delta = ""
            if prev and r["dt"] and prev["dt"]:
                bm = biz_min(prev["dt"], r["dt"])
                dr = int(bm // 480)
                delta = (f' <span style="color:#E5484D">+{dr} dni rob.</span>' if dr
                         else (f' <span style="color:#F5A524">+{int(bm//60)}h {int(bm%60)}min</span>'
                               if bm > 360 else
                               (f' <span style="color:#1D9E75">+{int(bm//60)}h {int(bm%60)}min</span>'
                                if bm >= 60 else f' <span style="color:#1D9E75">+{int(bm)}min</span>')))
            pid_r = str(r.get("pid") or "").strip()
            wp = ""
            if pid_r:
                u = r.get("link") or f"{FORUM_BASE}/Wpisy/detailWpis?id={pid_r}&do_odpid={pid_r}#odp-{pid_r}"
                wp = (f' <a href="{e(str(u))}" target="_blank" rel="noopener" '
                      f'style="color:#7F77DD;text-decoration:none">[{e(pid_r)}]</a>')
            lin.append(f'<span style="color:#888">{e(r["t"])}</span> {r["ico"]} '
                       f'{e(r["txt"])}{wp}{delta}')
            prev = r
        if k["czeka"]:
            lin.append('<span style="color:#888">⏳ nikt jeszcze nie zadzwonił</span>')

        out.append(
            '<div style="background:rgba(255,255,255,.03);border:0.5px solid rgba(255,255,255,.1);'
            'border-radius:10px;padding:10px 14px;margin-bottom:9px">'
            f'<div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:7px">'
            f'<span style="font-weight:600">{e(k["nr"])}</span>'
            f'<span style="font-size:11.5px;color:{kolor}">{e(nag)}</span></div>'
            f'<div style="font-size:12px;line-height:1.95">' + "<br>".join(lin) + '</div></div>')
    return out
