# Konfiguracja apki — wyłącznie z env (Cloud Run / .env), bez wartości wpisanych na sztywno.
import os

ENV = os.environ.get("ENV", "dev").strip().lower()
# Fail-closed: wszystko poza jawnym dev/local/test traktujemy jak produkcję.
IS_PROD = ENV not in {"dev", "local", "test"}

# Zespół pracuje dziś w „Wieżowcu TEST” → przegródka test_ (pusta wartość = kolekcje produkcyjne).
KOLEKCJE_PREFIKS = os.environ.get("KOLEKCJE_PREFIKS", "test_")

# Magazyn: firestore (prod) albo pamiec (DEV/testy — atrapa z przykładami). W prod TYLKO firestore.
STORE = os.environ.get("STORE", "firestore" if IS_PROD else "pamiec").strip().lower()

# Apka działa pod tą ścieżką, nie w katalogu głównym (decyzja zalążka telefonistki2).
PREFIKS_SCIEZKI = "/telefonistki"
