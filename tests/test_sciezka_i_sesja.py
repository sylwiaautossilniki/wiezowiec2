# UMOWA (koniec_gdy, pkt 2 i 4): apka żyje pod /telefonistki (goły „/” przekierowuje), a STAN SESJI
# (daty, filtry, szukaj, „Pokaż więcej”) leży w bazie — dwa procesy współdzielą go, restart nic nie gubi.
from app.magazyn import PamieciowyMagazyn
from tests.pomoc import P, klient, magazyn_z_danymi, ustaw


def test_korzen_przekierowuje_pod_telefonistki():
    k = klient()
    odp = k.get("/")
    assert odp.status_code in (301, 302, 303, 307, 308)
    assert odp.headers["location"] == P


def test_wszystko_pod_prefiksem_nic_poza_nim():
    k = klient(magazyn_z_danymi())
    assert k.get(P).status_code == 200
    assert k.get(P + "/static/app.css").status_code == 200
    assert k.get(P + "/csv").status_code == 200
    assert k.get(P + "/zdrowie").json()["status"] == "ok"
    assert k.get("/static/app.css").status_code == 404
    assert k.get("/csv").status_code == 404
    html = k.get(P).text
    assert f'action="{P}/akcja"' in html and f'href="{P}/static/' in html


def test_dwa_procesy_wspoldziela_stan_sesji_przez_baze():
    """Jedna baza (magazyn), dwie niezależne instancje apki = dwie instancje Cloud Run."""
    baza = magazyn_z_danymi()
    a, b = klient(baza), klient(baza)
    odp = ustaw(a, od="2026-08-19", do="2026-08-20", szukaj="3772", kraj=["DE"])
    sid = a.cookies.get("tel_sesja")
    assert sid, "apka nie wystawiła ciasteczka sesji"
    # ta sama przeglądarka (to samo ciasteczko) trafia na DRUGĄ instancję
    b.cookies.set("tel_sesja", sid)
    html = b.get(P).text
    assert 'name="od" value="2026-08-19"' in html and 'name="do" value="2026-08-20"' in html
    assert 'name="szukaj" value="3772"' in html
    assert '<option value="DE" selected>' in html
    # „Pokaż więcej” zapisane na instancji B widać na A
    b.post(P + "/akcja", data={"akcja": "hist_more", "od": "2026-08-19", "do": "2026-08-21"})
    assert baza.sesja_czytaj(sid)["hist_limit"] == 50
    assert 'value="2026-08-21"' in a.get(P).text


def test_restart_procesu_nie_gubi_stanu():
    baza = magazyn_z_danymi()
    stary = klient(baza)
    ustaw(stary, od="2026-08-19", do="2026-08-21", szukaj="377252")
    sid = stary.cookies.get("tel_sesja")
    nowy = klient(baza)                     # „po restarcie”: nowy proces, ta sama baza
    nowy.cookies.set("tel_sesja", sid)
    assert 'name="szukaj" value="377252"' in nowy.get(P).text


def test_nowa_sesja_zaczyna_jak_legacy_dzis_bez_filtrow():
    html = klient(magazyn_z_danymi()).get(P).text
    assert 'name="od" value="2026-08-21"' in html and 'name="do" value="2026-08-21"' in html
    assert 'name="szukaj" value=""' in html and "selected" not in html.split("Użytkownik / grupa telefonistek")[1].split("</select>")[0]


def test_stan_nie_siedzi_w_pamieci_procesu():
    """Proces bez bazy nic nie pamięta: ten sam identyfikator sesji na innej (pustej) bazie = stan domyślny."""
    a = klient(magazyn_z_danymi())
    ustaw(a, od="2026-08-19", do="2026-08-19")
    sid = a.cookies.get("tel_sesja")
    inna_baza = klient(PamieciowyMagazyn())
    inna_baza.cookies.set("tel_sesja", sid)
    assert 'name="od" value="2026-08-21"' in inna_baza.get(P).text
