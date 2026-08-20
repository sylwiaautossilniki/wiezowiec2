## Apka: wiezowiec2 (Rejestr telefonów) — od pomysłu do kształtu

Zapis rozmowy kształtującej z właścicielką apki, 2026-08-20. Brief leży w repo
(fallback), bo rejestr patchy pulpitu był z sesji operatorki niedostępny.

- **Co robi (end-to-end):** czyta dzienne dane telefoniczne z Firestore
  (`ew_phone_log/{dzień}/{calls, delegacje, obsada}` — produkuje je Szturchacz, nie ta
  apka) → wiąże zlecenia z rozmowami po id wpisów forum (logika z legacy wariantu
  test_0808: `zlecenie_post_id` / `zlec_po_tel` / `post_id`, fallback po numerze) →
  pokazuje: obsadę dnia, tabelę zleceń telefonicznych z ciągiem ruchów sprawy
  i terminowością (próg 6 h roboczych, 9–17 pn–pt), podsumowanie osobowe ze
  skutecznością każdej osoby, dwa wykresy, porównanie telefonistki vs operatorzy
  dzwoniący, telefony zakończone kurierem, historię spraw, „zlecone — nikt nie
  zadzwonił", listę rozmów do oceny → użytkownik ocenia rozmowy (statusy + archiwum)
  i oceny wracają do statystyk.
- **Dostęp/legalność:** wyłącznie systemy własne zespołu (Firestore projektu, linki do
  wpisów forum F15) — bez zewnętrznych kont i regulaminów. Kafelek na pulpicie z SSO
  (wg `kafelek-sso`, bez własnej bramy hasła). Kafelek widzą **wszyscy operatorzy**;
  **oceniać może każdy operator** (decyzja właścicielki). Guziki trwałego kasowania
  danych z legacy **nie przechodzą** do apki.
- **Człowiek w pętli:** ocena rozmów to serce apki — automat (Szturchacz) zostawia
  `do_oceny`, człowiek nadaje status (`ocena_reczna=True`), status od razu zmienia
  skuteczność w podsumowaniach. Zasada legacy „nie kasujemy — oznaczamy" zostaje.
- **Wpięcie:** dane pisze Szturchacz; codzienna praca zespołu idzie dziś w „Wieżowcu
  TEST", więc apka czyta przegródkę z prefiksem `test_` — prefiks jako jawny konfig
  (env), przełączalny bez zmiany kodu. Apka dopisuje wyłącznie oceny do istniejących
  rekordów `calls`. Linki z tabel prowadzą do wpisów forum. Założenie: stara zakładka
  w Wieżowcu zostaje równolegle na czas przejścia.
- **Działa / zawodzi:** działa — dopracowana logika wiązania i statusów (brać wariant
  test_0808, nowszy logicznie niż plik „newest"). Zawodzi w legacy: podwójny słownik
  statusów (stare/nowe aliasy), filtrowanie wpisów regexem po treści (kruche), trzy
  niezależne ścieżki odczytu tych samych danych, martwa subkolekcja `nieocenione`.
- **Luki migracji:** Streamlit → FastAPI/Cloud Run (`cloud-run-build`), tabele
  i wykresy od nowa wg `motyw-wizualny`; bramka hasłem admina → SSO pulpitu;
  `TEST_MODE`/`col()` → konfig prefiksu; sekrety Firebase → Secret Manager (deploy po
  stronie koordynatora); kasowanie danych zostaje poza apką.
- **Nie wiadomo / ryzyka:** (1) u koordynatora: jak długo Szturchacz pisze do
  przegródki `test_` i kiedy ewentualne przejście na produkcyjną; (2) repo leży
  tymczasowo na koncie operatorki — czeka na transfer na konto zespołu (notatka
  w DO_KOORDYNATORA.md); (3) los starej zakładki po sprawdzeniu apki — do decyzji
  koordynatora z prowadzącą; (4) ocenianie przez wszystkich operatorów bez ról —
  przyjęte świadomie; gdyby psuło statystyki, zacieśnić do prowadzących.
