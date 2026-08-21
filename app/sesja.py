# STAN SESJI użytkownika (odpowiednik st.session_state z legacy): wybrane dni, szukaj, filtry,
# limit „Pokaż więcej”, wybory statusów w panelu ocen, zgoda na czyszczenie, jednorazowy komunikat.
# Identyfikator sesji siedzi w ciasteczku; sam stan — W BAZIE (magazyn), nie w pamięci procesu.
import re
import secrets

from . import config

COOKIE = "tel_sesja"
_SID_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def domyslny_stan(dzis):
    """Nowa sesja = to, co widzi użytkownik po otwarciu zakładki w legacy: dziś, bez filtrów."""
    return {"od": dzis, "do": dzis, "szukaj": "", "kraj": [], "user": [],
            "hist_limit": 25, "oceny": {}, "clr_ok": False, "komunikat": None}


def sid_z_zadania(request):
    v = request.cookies.get(COOKIE)
    return v if v and _SID_RE.match(v) else None


def nowy_sid():
    return secrets.token_urlsafe(24)


def wczytaj(magazyn, sid, dzis):
    stan = domyslny_stan(dzis)
    zapisany = magazyn.sesja_czytaj(sid) if sid else None
    if zapisany:
        for k in stan:
            if k in zapisany:
                stan[k] = zapisany[k]
    stan["kraj"] = [str(x) for x in (stan.get("kraj") or [])]
    stan["user"] = [str(x) for x in (stan.get("user") or [])]
    stan["oceny"] = dict(stan.get("oceny") or {})
    return stan


def zapisz(magazyn, sid, stan):
    magazyn.sesja_zapisz(sid, dict(stan))


def ustaw_ciasteczko(response, sid):
    response.set_cookie(COOKIE, sid, max_age=30 * 86400, httponly=True, samesite="lax",
                        secure=config.IS_PROD, path=config.PREFIKS_SCIEZKI)
