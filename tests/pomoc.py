# Wspólne klocki testów: apka na wstrzykniętej atrapie magazynu, dane przykładowe o stałej dacie.
import re
from datetime import date

from fastapi.testclient import TestClient

from app.dane_przykladowe import zasil_przyklady
from app.magazyn import PamieciowyMagazyn
from app.main import utworz_app

DZIS = date(2026, 8, 21)        # zgodne z TELEFONISTKI_TERAZ w conftest.py
P = "/telefonistki"


def magazyn_z_danymi(duzo=True):
    return zasil_przyklady(PamieciowyMagazyn(), dzis=DZIS, duzo=duzo)


def klient(magazyn=None):
    return TestClient(utworz_app(magazyn if magazyn is not None else PamieciowyMagazyn()),
                      follow_redirects=False)


def ustaw(klient_, **pola):
    """Zapisuje stan widżetów jak zmiana pól na stronie (POST /akcja) — zwraca odpowiedź GET."""
    dane = {"akcja": "stan"}
    dane.update(pola)
    odp = klient_.post(P + "/akcja", data=dane)
    assert odp.status_code == 303, odp.text
    odp = klient_.get(P)
    assert odp.status_code == 200
    return odp


def tekst_strony(html):
    """Widoczny tekst strony; nagłówki tabel zamienione na znaczniki ⟦KOL:a|b⟧ (do porównań 1:1)."""
    h = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    h = re.sub(r"<thead><tr>(.*?)</tr></thead>",
               lambda m: " ⟦KOL:" + "|".join(re.findall(r"<th>(.*?)</th>", m.group(1))) + "⟧ ", h)
    h = re.sub(r"<[^>]+>", " ", h)
    import html as htmlmod
    h = htmlmod.unescape(h)
    return re.sub(r"\s+", " ", h)
