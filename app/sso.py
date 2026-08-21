"""
SSO z pulpitem — wklej do app/sso.py nowej apki (kafelka).

Apka NIE ma własnej bramy. Rozpoznaje zalogowaną osobę po podpisanym ciasteczku `session`,
które wystawił pulpit po PIN-ie. Pulpit podpisuje je kluczem PRYWATNYM (Ed25519 / EdDSA);
kafelek weryfikuje kluczem PUBLICZNYM. Dzięki temu kafelek potrafi rozpoznać osobę, ale
NIE potrafi podrobić żadnej sesji (nie ma klucza prywatnego). Sesja admina to OSOBNE
ciasteczko na innym sekrecie — kafelek nigdy go nie dostaje.

Wymagane env:
- PULPIT_PUBLIC_KEY : klucz PUBLICZNY pulpitu (PEM Ed25519; surowy albo base64). TYLKO publiczny!
                      Na produkcji OBOWIĄZKOWY.
- PULPIT_LOGIN_URL  : dokąd odsyłać przy braku sesji (domyślnie https://pulpit.aitossilniki.com/).
- DEV_OPERATOR      : (opcjonalnie, TYLKO poza prod) JSON, np. {"pid":"dev","label":"Operator","roles":["vibecoder"]}
                      — atrapa tożsamości, żeby uruchomić apkę lokalnie BEZ pulpitu.
"""
from __future__ import annotations

import base64
import json
import os
from typing import Optional

import jwt
from fastapi import HTTPException, Request

SESSION_COOKIE = "session"
SESSION_ALG = "EdDSA"  # MUSI być zgodny z pulpitem
PULPIT_LOGIN_URL = os.environ.get("PULPIT_LOGIN_URL", "https://pulpit.aitossilniki.com/")

# Fail-closed: traktuj jako PRODUKCJĘ wszystko poza jawnym dev/local/test (literówka w ENV nie może
# osłabić bramy). Stub tożsamości działa TYLKO poza produkcją — na prod twardo wyłączony, żeby
# nigdy nie był obejściem weryfikacji podpisu.
_IS_PROD = os.environ.get("ENV", "dev").strip().lower() not in {"dev", "local", "test"}
_DEV_OPERATOR = None if _IS_PROD else os.environ.get("DEV_OPERATOR")


def _load_public_key() -> Optional[str]:
    v = os.environ.get("PULPIT_PUBLIC_KEY")
    if not v:
        return None
    if "BEGIN" in v:
        return v
    try:
        return base64.b64decode(v).decode("ascii")
    except Exception:
        return v


_PUBLIC_KEY = _load_public_key()
# Na produkcji klucz publiczny jest OBOWIĄZKOWY — niezależnie od czegokolwiek (brak obejścia podpisu).
if _IS_PROD and not _PUBLIC_KEY:
    raise RuntimeError("Na prod kafelek WYMAGA PULPIT_PUBLIC_KEY (klucz publiczny pulpitu).")
if not _PUBLIC_KEY and not _DEV_OPERATOR:
    raise RuntimeError(
        "Brak PULPIT_PUBLIC_KEY (klucz publiczny pulpitu). Ustaw go z Secret Managera, "
        "albo na czas dev ustaw DEV_OPERATOR (atrapa tożsamości)."
    )


def read_session(request: Request) -> Optional[dict]:
    """Zwraca claims sesji ({'pid','label','roles',...}) jeśli podpis ważny, inaczej None."""
    if _DEV_OPERATOR:
        try:
            return json.loads(_DEV_OPERATOR)
        except Exception:
            return None
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        # Wymagamy exp i weryfikujemy je — kafelek to granica zaufania, nie akceptuje wiecznych tokenów.
        data = jwt.decode(
            token, _PUBLIC_KEY, algorithms=[SESSION_ALG],
            options={"require": ["exp"], "verify_exp": True},
        )
    except jwt.PyJWTError:
        return None
    if not isinstance(data, dict) or not data.get("pid"):
        return None
    return data


def read_operator(request: Request) -> Optional[dict]:
    """Kontrakt z pulpitem: zwraca {'pid','label','roles'} zalogowanej osoby albo None.

    UWAGA: roles/label to MIGAWKA z JWT, ważna do SESSION_MAX_AGE (do 8h). NIE odzwierciedla
    natychmiast odebrania roli przez admina pulpitu (pulpit u siebie odświeża role ze store przy
    każdym żądaniu — patrz current_person). Do KRYTYCZNYCH akcji weryfikuj rolę w wspólnym źródle
    prawdy (Firestore huba); roles z ciasteczka traktuj jako wskazówkę UI.
    """
    s = read_session(request)
    if not s:
        return None
    return {"pid": s.get("pid"), "label": s.get("label"), "roles": s.get("roles", [])}


def _redirect_to_pulpit() -> HTTPException:
    # 303 wymusza GET na logowaniu pulpitu — nie powtórzy POST-a ani jego treści na pulpit.
    return HTTPException(status_code=303, headers={"Location": PULPIT_LOGIN_URL})


def require_user(request: Request) -> dict:
    """Zależność FastAPI: wpuść tylko zalogowanego; inaczej redirect na pulpit."""
    session = read_session(request)
    if session is None:
        raise _redirect_to_pulpit()
    return session


def require_role(*allowed_roles: str):
    """Fabryka zależności: wpuść tylko osobę z jedną z podanych ról (np. 'vibecoder').

    Role pochodzą z migawki JWT (do 8h) — patrz uwaga w read_operator. Do akcji krytycznych
    potwierdzaj rolę w źródle prawdy, nie polegaj wyłącznie na ciasteczku.
    """
    def _dep(request: Request) -> dict:
        session = require_user(request)
        roles = set(session.get("roles", []))
        if not roles.intersection(allowed_roles):
            raise HTTPException(status_code=403, detail="Brak uprawnień.")
        return session
    return _dep


# Przykład użycia w trasach:
#
#   from fastapi import Depends, Request
#   from .sso import require_user, require_role, read_operator
#
#   @app.get("/")
#   async def home(request: Request):
#       op = read_operator(request)            # {'pid','label','roles'} albo None
#       ...
#
#   @app.post("/api/patch")
#   async def nowy_patch(user = Depends(require_role("vibecoder", "koordynator"))):
#       ...
