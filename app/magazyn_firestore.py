# Magazyn Firestore — ten sam interfejs co PamieciowyMagazyn (app/magazyn.py).
# Rejestr: {prefiks}ew_phone_log/{dzień}/{calls|delegacje|obsada} — produkują go Szturchacz
# i autopilot starego Wieżowca; ta apka czyta, dopisuje oceny i (guziki 🗑️) kasuje jak legacy.
# Stan sesji: {prefiks}telefonistki_sesje/{sid} — osobna kolekcja, pole `wygasa` pod politykę TTL.
from datetime import datetime, timedelta, timezone

KOLEKCJA_BAZOWA = "ew_phone_log"
KOLEKCJA_SESJI = "telefonistki_sesje"
SESJA_DNI = 30


class FirestoreMagazyn:
    def __init__(self, prefiks=""):
        from google.cloud import firestore
        self._fs = firestore
        self._db = firestore.Client()
        self._root = f"{prefiks}{KOLEKCJA_BAZOWA}"
        self._sesje = f"{prefiks}{KOLEKCJA_SESJI}"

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

    def aktualizuj(self, dzien, sub, id_, pola):
        ref = self._sub(dzien, sub).document(id_)
        if not ref.get().exists:
            raise KeyError(f"brak {sub}/{id_} w dniu {dzien}")
        ref.update(dict(pola))

    def usun(self, dzien, sub, id_):
        self._sub(dzien, sub).document(id_).delete()

    def sesja_czytaj(self, sid):
        doc = self._db.collection(self._sesje).document(sid).get()
        return doc.to_dict() if doc.exists else None

    def sesja_zapisz(self, sid, dane):
        dane = dict(dane)
        dane["aktualizacja"] = self._fs.SERVER_TIMESTAMP
        dane["wygasa"] = datetime.now(timezone.utc) + timedelta(days=SESJA_DNI)
        self._db.collection(self._sesje).document(sid).set(dane)
