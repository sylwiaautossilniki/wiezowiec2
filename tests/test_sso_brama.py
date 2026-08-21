# Strażnik BRAMY (skutek poza maszyną: dostęp do danych zespołu).
# Apka bez ważnej sesji pulpitu odsyła na logowanie; podrobionego podpisu nie wpuszcza.
import base64
import importlib
import sys

import jwt as pyjwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient


def _para_kluczy():
    prywatny = Ed25519PrivateKey.generate()
    pem_priv = prywatny.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption())
    pem_pub = prywatny.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return pem_priv, pem_pub


def _zbuduj_apke(monkeypatch, **env):
    monkeypatch.setenv("STORE", "pamiec")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    for mod in ("app.main", "app.sso", "app.config"):
        sys.modules.pop(mod, None)
    main = importlib.import_module("app.main")
    return TestClient(main.app, follow_redirects=False)


@pytest.fixture(autouse=True)
def _czysto(monkeypatch):
    for k in ("DEV_OPERATOR", "PULPIT_PUBLIC_KEY", "ENV"):
        monkeypatch.delenv(k, raising=False)
    yield
    for mod in ("app.main", "app.sso", "app.config"):
        sys.modules.pop(mod, None)


def test_dev_atrapa_wpuszcza(monkeypatch):
    klient = _zbuduj_apke(
        monkeypatch, ENV="dev",
        DEV_OPERATOR='{"pid":"dev","label":"Test","roles":["vibecoder"]}')
    assert klient.get("/").status_code == 200


def test_prod_bez_sesji_odsyla_na_pulpit(monkeypatch):
    _, pem_pub = _para_kluczy()
    klient = _zbuduj_apke(
        monkeypatch, ENV="prod",
        PULPIT_PUBLIC_KEY=base64.b64encode(pem_pub).decode())
    for sciezka in ("/", "/ocena", "/historia", "/csv"):
        odp = klient.get(sciezka)
        assert odp.status_code == 303, sciezka
        assert odp.headers["location"].startswith("https://pulpit.aitossilniki.com"), sciezka


def test_prod_wazna_sesja_wpuszcza(monkeypatch):
    pem_priv, pem_pub = _para_kluczy()
    klient = _zbuduj_apke(
        monkeypatch, ENV="prod",
        PULPIT_PUBLIC_KEY=base64.b64encode(pem_pub).decode())
    token = pyjwt.encode(
        {"pid": "op1", "label": "Operator", "roles": ["user"], "exp": 4102444800},
        pem_priv, algorithm="EdDSA")
    odp = klient.get("/", cookies={"session": token})
    assert odp.status_code == 200


def test_prod_podrobiony_podpis_odrzucony(monkeypatch):
    _, pem_pub = _para_kluczy()               # klucz pulpitu
    obcy_priv, _ = _para_kluczy()             # klucz napastnika
    klient = _zbuduj_apke(
        monkeypatch, ENV="prod",
        PULPIT_PUBLIC_KEY=base64.b64encode(pem_pub).decode())
    falszywka = pyjwt.encode(
        {"pid": "admin", "label": "Fałszywy", "roles": ["koordynator"],
         "exp": 4102444800}, obcy_priv, algorithm="EdDSA")
    odp = klient.get("/", cookies={"session": falszywka})
    assert odp.status_code == 303
    assert odp.headers["location"].startswith("https://pulpit.aitossilniki.com")


def test_prod_zapis_oceny_bez_sesji_zablokowany(monkeypatch):
    _, pem_pub = _para_kluczy()
    klient = _zbuduj_apke(
        monkeypatch, ENV="prod",
        PULPIT_PUBLIC_KEY=base64.b64encode(pem_pub).decode())
    odp = klient.post("/ocena/zapisz", data={
        "od": "2026-08-20", "do": "2026-08-20", "nr": "377254",
        "wynik": "ustalono_termin"})
    assert odp.status_code == 303
    assert odp.headers["location"].startswith("https://pulpit.aitossilniki.com")
