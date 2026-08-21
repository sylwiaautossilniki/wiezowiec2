# Trasy i montaż — CHUDE. Cała apka żyje pod PREFIKS_SCIEZKI (/telefonistki); goły „/” przekierowuje.
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import config, sesja
from .magazyn import PamieciowyMagazyn
from .sso import read_operator, require_user
from .zakladka import oceny as oceny_mod
from .zakladka import widok
from .zakladka.narzedzia import dni_range, link_tekst, teraz

P = config.PREFIKS_SCIEZKI
_KATALOG = Path(__file__).parent


def _zbuduj_magazyn():
    if config.STORE == "firestore":
        from .magazyn_firestore import FirestoreMagazyn
        return FirestoreMagazyn(config.KOLEKCJE_PREFIKS)
    if config.IS_PROD:
        raise RuntimeError("Na prod stan MUSI leżeć w bazie: STORE=firestore "
                           "(atrapa pamięciowa jest tylko dla DEV i testów).")
    from .dane_przykladowe import zasil_przyklady
    return zasil_przyklady(PamieciowyMagazyn())


def utworz_app(magazyn=None):
    """Fabryka apki — testy wstrzykują własny magazyn (np. jeden wspólny dla dwóch procesów)."""
    magazyn = magazyn if magazyn is not None else _zbuduj_magazyn()
    app = FastAPI(title="telefonistki — 📞 Rejestr telefonów",
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.magazyn = magazyn
    szablony = Jinja2Templates(directory=_KATALOG / "widok")
    szablony.env.filters["link_tekst"] = link_tekst
    router = APIRouter(prefix=P)

    def _dzis():
        return teraz().date().isoformat()

    def _sesja(request):
        sid = sesja.sid_z_zadania(request)
        nowa = sid is None
        if nowa:
            sid = sesja.nowy_sid()
        return sid, nowa, sesja.wczytaj(magazyn, sid, _dzis())

    def _dni_stanu(stan):
        dzis = teraz().date()
        try:
            a, b = date.fromisoformat(stan["od"]), date.fromisoformat(stan["do"])
        except Exception:
            a, b = dzis, dzis
        return dni_range(a, b)

    @app.get("/")
    def korzen():
        return RedirectResponse(P, status_code=302)

    @router.get("/zdrowie")
    def zdrowie():
        return {"app": "telefonistki", "status": "ok"}

    @router.get("", response_class=HTMLResponse)
    def zakladka(request: Request, _s: dict = Depends(require_user)):
        sid, nowa, stan = _sesja(request)
        ctx = widok.zbuduj_kontekst(magazyn, stan, _dzis())
        if stan.get("komunikat"):                 # komunikat jednorazowy — pokazany, znika
            stan["komunikat"] = None
            sesja.zapisz(magazyn, sid, stan)
        ctx.update({"P": P, "operator": read_operator(request) or {}})
        ctx.pop("_K", None)
        odp = szablony.TemplateResponse(request, "zakladka.html", ctx)
        if nowa:
            sesja.ustaw_ciasteczko(odp, sid)
        return odp

    @router.post("/akcja")
    async def akcja(request: Request, _s: dict = Depends(require_user)):
        form = await request.form()
        sid, nowa, stan = _sesja(request)
        # 1) stan widżetów — jak rerun Streamlita: wszystko, co użytkownik ustawił, zostaje
        stan["od"] = (form.get("od") or stan["od"])[:10]
        stan["do"] = (form.get("do") or stan["do"])[:10]
        stan["szukaj"] = (form.get("szukaj") or "").strip()
        stan["kraj"] = [str(x) for x in form.getlist("kraj")]
        stan["user"] = [str(x) for x in form.getlist("user")]
        stan["clr_ok"] = form.get("clr_ok") == "1"
        for k in form.keys():
            if k.startswith("oc_"):
                stan["oceny"][k[3:]] = form.get(k)
        # 2) akcja przycisku (albo sama zmiana widżetu → "stan")
        co = form.get("akcja") or "stan"
        dni = _dni_stanu(stan)
        if co == "hist_more":
            stan["hist_limit"] = int(stan.get("hist_limit") or 25) + 25
        elif co == "arch_all":
            do_oceny, _ = oceny_mod.kolejka(magazyn, dni, set(dni))
            oceny_mod.archiwizuj_wszystkie(magazyn, do_oceny)
        elif co.startswith("ocena:"):
            nr_oc = co[len("ocena:"):]
            do_oceny, _ = oceny_mod.kolejka(magazyn, dni, set(dni))
            lst = [c for c in do_oceny if str(c.get("numer_zamowienia") or "?") == nr_oc]
            try:
                _, ostrz = oceny_mod.zapisz_ocene(magazyn, lst, stan["oceny"].get(nr_oc))
                if ostrz:
                    stan["komunikat"] = {"typ": "warning", "tekst": ostrz, "gdzie": "ocena"}
            except Exception as e:      # jak w legacy: st.error(f"Błąd zapisu: {e}")
                stan["komunikat"] = {"typ": "error", "tekst": f"Błąd zapisu: {e}", "gdzie": "ocena"}
        elif co == "del_stare":
            _, stare = oceny_mod.kolejka(magazyn, dni, set(dni))
            oceny_mod.usun_stare(magazyn, stare)
        elif co == "clr":
            if stan["clr_ok"]:        # guzik w legacy jest nieaktywny bez zaznaczonej zgody
                _, bledy = oceny_mod.wyczysc(magazyn, dni)
                if bledy:
                    stan["komunikat"] = {"typ": "error", "tekst": " · ".join(bledy), "gdzie": "clr"}
        sesja.zapisz(magazyn, sid, stan)
        odp = RedirectResponse(P, status_code=303)
        if nowa:
            sesja.ustaw_ciasteczko(odp, sid)
        return odp

    @router.get("/csv")
    def csv_all(request: Request, _s: dict = Depends(require_user)):
        sid, _, stan = _sesja(request)
        tekst, od, do = widok.csv_tabela(magazyn, stan, _dzis())
        return Response(tekst, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition":
                                 f'attachment; filename="telefony_zlecenia_{od}_{do}.csv"'})

    @router.get("/csv-stare")
    def csv_stare(request: Request, _s: dict = Depends(require_user)):
        sid, _, stan = _sesja(request)
        tekst = widok.csv_stare(magazyn, stan, _dzis())
        return Response(tekst, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition":
                                 'attachment; filename="stare_zapisy_bez_oceny.csv"'})

    app.include_router(router)
    app.mount(P + "/static", StaticFiles(directory=_KATALOG / "static"), name="static")

    @app.middleware("http")
    async def naglowki(request: Request, call_next):
        odp = await call_next(request)
        odp.headers.setdefault("X-Content-Type-Options", "nosniff")
        odp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        odp.headers.setdefault("Referrer-Policy", "same-origin")
        odp.headers.setdefault("Content-Security-Policy",
                               "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data:; form-action 'self'; frame-ancestors 'self'")
        if not request.url.path.startswith(P + "/static"):
            odp.headers.setdefault("Cache-Control", "no-store")
        if config.IS_PROD:
            odp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return odp

    return app


app = utworz_app()
