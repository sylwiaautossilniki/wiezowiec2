# Narzędzia zakładki — przeniesione wprost z legacy (sekcja „── narzędzia ──” i okolice).
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .. import config

TZ = ZoneInfo("Europe/Warsaw")
KON = 17          # koniec dnia pracy
PROG_H = 6        # termin = 6 godzin ROBOCZYCH od wpisu do odpowiedzi
FORUM_BASE = "https://f15.pmgtechnik.com"


def teraz():
    """Bieżący moment (Europe/Warsaw). Poza prod testy mogą go ustawić zmienną TELEFONISTKI_TERAZ."""
    t = os.environ.get("TELEFONISTKI_TERAZ")
    if t and not config.IS_PROD:
        return datetime.fromisoformat(t).replace(tzinfo=TZ)
    return datetime.now(TZ)


def dni_range(a, b, extra=0):
    o, c = [], a
    while c <= b + timedelta(days=extra) and len(o) < 150:
        o.append(c.strftime("%Y-%m-%d"))
        c += timedelta(days=1)
    return o


def mom(r):
    return f'{r.get("_dzien","")} {r.get("godzina","00:00")}'


def dt(r):
    try:
        return datetime.strptime(mom(r), "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except Exception:
        return None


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
# Kategorie, które NIE są rozmową — widoczne, ale poza liczbą telefonów i skutecznością.
NIE_ROZMOWA = ("zly_numer", "brak_telefonu", "bez_rozmowy", "archiwum")
SKUTECZNE = ("ustalono_termin", "ustalono_termin_na_termin", "konkret", "przelozenie", "zwrot")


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
    """Telefon z ocenioną treścią — tylko takie wchodzą do procentu skuteczności."""
    return (c.get("wynik") or "") in ("ustalono_termin", "ustalono_termin_na_termin",
                                       "nieodebral", "nieproduktywne", "zwrot",
                                       "konkret", "przelozenie", "brak_kontaktu",
                                       "kontakt_bez_konkretu")


def jakosc(lst):
    """(procent, ile_ocenionych) — telefony 'do oceny' nie zaniżają wyniku."""
    oc = [c for c in lst if oceniony(c)]
    if not oc:
        return 0, 0
    return round(100 * sum(1 for c in oc if z_ust(c)) / len(oc)), len(oc)


def kto(c):
    return c.get("operator") or "?"


def grupowy(c):
    return c.get("zrodlo") == "telefonista_zewn"


def kraj(r):
    return str(r.get("grupa") or "?")


def nr(r):
    return str(r.get("numer_zamowienia") or "").strip()


def osoba(c):
    """Konkretna osoba w grupie telefonistek — z nawiasu przy autorze wpisu."""
    if not grupowy(c):
        return kto(c)
    return (c.get("osoba") or "").strip() or "nie udało się określić"


def kto_disp(c):
    """Nazwa do PODSUMOWAŃ: operator → imię; telefonistka → grupa / osoba."""
    if not grupowy(c):
        return kto(c)
    os_ = (c.get("osoba") or "").strip()
    return f'{kto(c)} / {os_}' if os_ else f'{kto(c)} / (nie udało się określić)'


def biz_min(a, b):
    """Minuty ROBOCZE (9-17, pon-pt) między dwoma momentami."""
    if not a or not b or b <= a:
        return 0
    tot, cur = 0, a
    for _ in range(60):
        if cur >= b:
            break
        s = cur.replace(hour=9, minute=0, second=0, microsecond=0)
        e = cur.replace(hour=17, minute=0, second=0, microsecond=0)
        if cur.weekday() < 5:
            od, do = max(cur, s), min(b, e)
            if do > od:
                tot += (do - od).total_seconds() / 60
        cur = (cur + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return tot


def link_md(url, pid):
    """Link ZAWSZE pełny. Wyświetlany numer to KONKRETNY wpis (#odp-), nie identyfikator wątku."""
    p = str(pid or "").strip()
    if not p:
        return ""
    if url and str(url).startswith("http"):
        return str(url) if "#odp-" in str(url) else f"{url}#odp-{p}"
    return f"{FORUM_BASE}/Wpisy/detailWpis?id={p}&do_odpid={p}#odp-{p}"


_ODP_RE = re.compile(r"odp-(\d+)")


def link_tekst(url):
    """Tekst linku jak w LinkColumn(display_text=r'odp-(\\d+)') — numer wpisu albo cały adres."""
    m = _ODP_RE.search(url or "")
    return m.group(1) if m else (url or "")


KOL = ["NR ZAMÓWIENIA", "WPIS", "ZLECONO", "OD KOGO", "DO KOGO",
       "PODJĘTE", "CZY W TERMINIE", "STATUS", "UWAGI"]


def termin_txt(bm):
    if bm is None:
        return ""
    h, m = int(bm // 60), int(bm % 60)
    op = (f"+{h}h {m}min" if h else f"+{m}min")
    return (f"✅ {op}" if bm <= PROG_H * 60 else f"❌ {op}")


# pomocnicze — język rozmowy i wiarygodność telefonu operatora
GRUPA_JEZ = {"DE": "DE", "FR": "FR", "PL": "PL", "UK": "ENG", "UKPL": "ENG"}


def jez_calla(c):
    return (str(c.get("jezyk") or "").upper().strip()
            or GRUPA_JEZ.get(kraj(c).upper(), ""))


def telefon_wiarygodny(c, jez_map):
    lg = {str(j).upper() for j in jez_map.get((kto(c), kraj(c)), [])}
    js = jez_calla(c)
    return True if (not lg or not js) else (js in lg)


# Wpisy niebędące prośbą o telefon — zostają w bazie, ale nie tworzą wierszy.
NIE_TELEFON = re.compile(
    r"kana[łl] telefoniczny wyczerpany|przechodzimy na komunikacj[ęe] pisemn|"
    r"anulowanie delegacji|telefon nie jest ju[żz] potrzebny|"
    r"prosimy nie wykonywa[ćc] telefonu|pro[śs]ba o telefon[^\n]{0,20}nieaktualna",
    re.IGNORECASE)


def jest_telefoniczny(d):
    tr = str(d.get("tresc") or d.get("tresc_skrot") or "")
    return not (tr and NIE_TELEFON.search(tr))


KAT2 = {"ustalono_termin": "TERMIN", "konkret": "TERMIN",
        "ustalono_termin_na_termin": "TERMIN NA TERMIN", "przelozenie": "TERMIN NA TERMIN",
        "nieodebral": "NIEODEBRANE", "brak_kontaktu": "NIEODEBRANE"}

KAT = {"ustalono_termin": "KURIER", "konkret": "KURIER",
       "ustalono_termin_na_termin": "TERMIN NA TERMIN", "przelozenie": "TERMIN NA TERMIN",
       "nieodebral": "NIEODEBRANE", "brak_kontaktu": "NIEODEBRANE",
       "nieproduktywne": "NIEEFEKTYWNE", "kontakt_bez_konkretu": "NIEEFEKTYWNE",
       "zwrot": "NIEEFEKTYWNE"}          # zwrot pod nieefektywne — TYLKO w tej tabeli

ETYK = {"instrukcja_pakowania": "instrukcja pakowania", "wymaga_maila": "mail do klienta",
        "kontakt_ze_sprzedawca": "kontakt ze sprzedawcą", "anulowanie_odbioru": "anulowanie odbioru",
        "zmiana_kanalu": "inny kanał"}

# Panel ręcznej oceny — etykieta → zapisywana wartość (jak w legacy).
OPCJE = {
    "— wybierz status —": "__brak__",
    "USTALONO TERMIN": "ustalono_termin",
    "USTALONO TERMIN NA TERMIN": "ustalono_termin_na_termin",
    "NIEODEBRAŁ": "nieodebral",
    "NIEPRODUKTYWNE": "nieproduktywne",
    "ZWROT TOWARU (klient rezygnuje z wymiany)": "zwrot",
    "☎️✖ ZŁY NUMER (nie liczy się jako rozmowa)": "zly_numer",
    "— NIE ZADZWONIŁA (odpisała, ale telefonu nie było)": "brak_telefonu",
    "❌ to nie była rozmowa (zostaje w logu, poza statystyką)": "__usun__",
    "📦 zarchiwizuj — nie da się ocenić": "__arch__",
}
