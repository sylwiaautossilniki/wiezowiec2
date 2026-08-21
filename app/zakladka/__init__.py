# Zakładka „📞 Rejestr telefonów” — przeniesiona 1:1 z legacy Wieżowca (app.py, linie 4313–5613).
# Pliki w tym pakiecie to transliteracja tamtego kodu, pocięta na mniejsze części:
#   narzedzia    — słowniki statusów i pomocnicze funkcje (_STAT, _status, _biz_min…)
#   wiazanie     — odczyt dni, filtry, wiązanie zleceń z rozmowami (pętle z legacy)
#   tabela       — wiersze tabeli „☎️ Zlecenia telefoniczne”, kto zlecił, telefony do zleceń
#   podsumowania — podsumowanie osobowe, wykresy, vs, kurierzy, kontrola
#   historia     — „🕓 Historia spraw”
#   oceny        — rozmowy bez oceny, ręczna ocena, archiwum, kasowanie
#   surowy       — „🔎 Surowy log zdarzeń”
#   widok        — składa kontekst dla szablonu (kolejność sekcji jak w legacy)
# Zasada: NIE ulepszamy i nie zmieniamy nazw — co w legacy jest niewygodne, zostaje niewygodne.
