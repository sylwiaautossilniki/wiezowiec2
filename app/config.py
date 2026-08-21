# Konfiguracja apki — wyłącznie z env (Cloud Run / .env), bez wartości wpisanych na sztywno.
import os

ENV = os.environ.get("ENV", "dev").strip().lower()
IS_PROD = ENV not in {"dev", "local", "test"}

# Zespół pracuje dziś w „Wieżowcu TEST" → przegródka test_ (BRIEF: jawny konfig,
# przełączalny bez zmiany kodu; pusta wartość = kolekcje produkcyjne).
KOLEKCJE_PREFIKS = os.environ.get("KOLEKCJE_PREFIKS", "test_")

# Magazyn: firestore (prod) albo pamiec (DEV/testy — PamieciowyStore z przykładami).
STORE = os.environ.get("STORE", "firestore" if IS_PROD else "pamiec").strip().lower()
