# Do koordynatora

- **2026-08-20** — Repo apki telefonistek założone tymczasowo pod kontem operatorki
  (`sylwiaautossilniki/wiezowiec2`), bo konto zespołu jest kontem typu User i sesja
  operatorki nie może w nim tworzyć repozytoriów. **Prośba: przenieś repo na konto
  zespołu** (Settings → Danger Zone → Transfer ownership) albo daj znać, jeśli wolisz
  inny układ. Stary adres będzie przekierowywał, więc nic się nie zgubi.

  Wpis leży tutaj (a nie kartą w rejestrze pulpitu), bo rejestr decyzji był z tej
  sesji niedostępny — blokada uprawnień lokalnych sesji, nie brak tokenu.

- **2026-08-20** — Znalezisko w ŻYWYM legacy Wieżowca (kanoniczny `app.py`, zakładka
  „📞 Rejestr telefonów", pętla wierszy zleceń): kolumna PODJĘTE buduje łańcuch ruchów
  dla numeru sprawy ze ZMIENNEJ POPRZEDNIEJ PĘTLI (`_nr_z` nieprzypisane w pętli
  wierszy) — w praktyce zwykle wyświetla się awaryjny jednolinijkowiec zamiast pełnego
  ciągu, a bywa że ciąg CUDZEJ sprawy. W nowej apce (wiezowiec2) policzone poprawnie.
  Decyzja, czy łatać starego Wieżowca, po Twojej stronie — łatka to jedna linia
  (`_nr_z = str(_z.get("numer_zamowienia") or "").strip()` na początku pętli
  `for _z in sorted(_zlec_only, ...)`).
