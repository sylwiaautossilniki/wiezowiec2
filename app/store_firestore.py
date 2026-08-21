# Magazyn Firestore — te same operacje co PamieciowyStore (app/store.py).
# Dane produkuje Szturchacz + autopilot starego Wieżowca; ta apka CZYTA dni
# i DOPISUJE wyłącznie oceny do istniejących rozmów („nie kasujemy — oznaczamy").
from google.cloud import firestore

from .store import EFEKTYWNE

KOLEKCJA_BAZOWA = "ew_phone_log"


class FirestoreStore:
    def __init__(self, prefiks=""):
        self._db = firestore.Client()
        self._root = f"{prefiks}{KOLEKCJA_BAZOWA}"

    def _sub(self, dzien, sub):
        return self._db.collection(self._root).document(dzien).collection(sub)

    def czytaj(self, dzien, sub):
        out = []
        for doc in self._sub(dzien, sub).stream():
            r = doc.to_dict() or {}
            r["_id"] = doc.id
            r["_dzien"] = dzien
            out.append(r)
        return out

    def czytaj_zakres(self, dni, sub):
        out = []
        for d in dni:
            out.extend(self.czytaj(d, sub))
        return out

    def _ref(self, dzien, call_id):
        ref = self._sub(dzien, "calls").document(call_id)
        if not ref.get().exists:
            raise KeyError(f"brak rozmowy {call_id} w dniu {dzien}")
        return ref

    def ocen_rozmowe(self, dzien, call_id, wynik):
        self._ref(dzien, call_id).update({
            "wynik": wynik,
            "efektywny": wynik in EFEKTYWNE,
            "ocena_reczna": True,
        })

    def archiwizuj(self, dzien, call_id):
        self._ref(dzien, call_id).update(
            {"wynik": "archiwum", "efektywny": False, "zarchiwizowane": True})
