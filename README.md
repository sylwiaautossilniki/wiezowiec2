# wiezowiec2 — telefonistki (📞 Rejestr telefonów)

Apka-kafelek ekosystemu Pulpit (Cloud Run): zakładka **„📞 Rejestr telefonów”** ze starego Wieżowca
przeniesiona **jeden do jednego** — ten sam układ, te same sekcje, kolumny, przyciski i sposób działania.
Nic nie ulepszamy i nie zmieniamy nazw; poprawki przychodzą osobnymi projektami.

- Działa **pod ścieżką `/telefonistki`** (goły `/` tam przekierowuje). Statyki, CSV i zapisy też pod nią.
- Logowanie przychodzi z pulpitu (SSO — `app/sso.py`, skill `kafelek-sso`); apka nie ma własnej bramy.
- Dane: Firestore `{KOLEKCJE_PREFIKS}ew_phone_log/{dzień}/{calls|delegacje|obsada}` (pisze Szturchacz
  i autopilot starego Wieżowca). Apka czyta, dopisuje oceny, a dwa guziki 🗑️ kasują — tak jak legacy.
- **Stan sesji** (wybrane dni, szukaj, filtry, „Pokaż więcej”, wybory statusów) leży **w bazie**
  (`{KOLEKCJE_PREFIKS}telefonistki_sesje/{sid}`, identyfikator w ciasteczku `tel_sesja`) — nie w pamięci
  procesu. Instancje Cloud Run nie trzymają nic między żądaniami; na prod `STORE=pamiec` = odmowa startu.

## Struktura

```
app/
  main.py            trasy (chude): GET /telefonistki, POST /telefonistki/akcja, CSV, zdrowie, „/” → redirect
  config.py          env: ENV, KOLEKCJE_PREFIKS, STORE, PREFIKS_SCIEZKI
  sso.py             SSO pulpitu (kopia z kafelek-sso)
  sesja.py           ciasteczko sesji + stan domyślny (jak świeża zakładka: dziś, bez filtrów)
  magazyn.py         interfejs magazynu + atrapa pamięciowa (DEV/testy)
  magazyn_firestore.py   ten sam interfejs na Firestore (prod)
  dane_przykladowe.py    sprawy TESTOWE do podglądu lokalnego i testów
  zakladka/          transliteracja zakładki z legacy (narzedzia, wiazanie, tabela, podsumowania,
                     historia, oceny, surowy, widok) — komentarze i nazwy jak w app.py Wieżowca
  widok/             Jinja2: baza.html + zakladka.html (jedna strona, sekcje w kolejności legacy)
  static/            theme.css/theme.js (motyw pulpitu), app.css, zakladka.js (zmiana pola = zapis stanu)
tests/
  legacy_etykiety.py     wyciąga etykiety/kolumny z app.py legacy → tests/legacy/etykiety.json
  test_1do1_legacy.py    strona ma te same etykiety, kolumny i kolejność co legacy
  test_sciezka_i_sesja.py  /telefonistki + stan sesji współdzielony przez bazę (2 procesy, restart)
  test_zapisy.py         oceny/archiwum/kasowanie jak w legacy
  test_sso_brama.py      strażnik bramy SSO + odmowa startu prod bez bazy
```

## Lokalnie

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
ENV=dev STORE=pamiec DEV_OPERATOR='{"pid":"dev","label":"Ja","roles":["vibecoder"]}' \
  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8322
# → http://127.0.0.1:8322/telefonistki
.venv/bin/python -m pytest -q
# porównanie z żywym legacy (odświeżenie obrazu etykiet):
LEGACY_APP_PY=~/wiezowiec-test/app.py .venv/bin/python tests/legacy_etykiety.py
```

## Cloud Run

Dockerfile ze skilla `cloud-run-build` (non-root, `$PORT`), `.gcloudignore` + `.dockerignore` wykluczają
`.env`/`.venv`. Wymagane env na prod: `ENV=prod`, `STORE=firestore`, `KOLEKCJE_PREFIKS=test_` (albo pusty
dla produkcyjnych kolekcji), `PULPIT_PUBLIC_KEY` (Secret Manager). Zdrowie: `/telefonistki/zdrowie`.

## Świadome „niewygodne jak w legacy” (nie poprawiamy tu)

- Kolumna PODJĘTE w wierszach zleceń liczy ciąg ruchów ze zmiennej z poprzedniej pętli (`_nr_z`) — jak
  w legacy; poprawka osobnym projektem.
- Rozwinięcie „🧹 Rozmowy bez oceny spoza wybranych dni” jest w legacy gałęzią martwą (licznik zawsze 0)
  — przeniesione, ale niewidoczne; test 1:1 ma je na liście wyjątków.
- Komunikaty sukcesu po zapisie (Streamlit robił `st.success` + `st.rerun()`, więc znikały natychmiast)
  nie są pokazywane; ostrzeżenie „Najpierw wybierz status.” i błędy — tak.
