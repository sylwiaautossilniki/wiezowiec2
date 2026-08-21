# MAGAZYN — jedyna droga apki do danych. Interfejs wspólny dla Firestore (prod) i atrapy (DEV/testy):
#   czytaj(dzien, sub)                 → lista rekordów z dopiętymi _id i _dzien (świeże kopie)
#   aktualizuj(dzien, sub, id, pola)   → dopisanie pól do istniejącego rekordu (KeyError, gdy brak)
#   usun(dzien, sub, id)               → skasowanie rekordu (tylko guziki 🗑️ z legacy)
#   sesja_czytaj(sid) / sesja_zapisz(sid, dane) → STAN SESJI użytkownika (daty, filtry, wybory)
# Stan sesji leży W BAZIE, nie w pamięci procesu — instancje Cloud Run nic nie trzymają między żądaniami.
import copy


class PamieciowyMagazyn:
    """Atrapa o tym samym interfejsie — WYŁĄCZNIE DEV i testy (w prod apka odmawia startu)."""

    def __init__(self):
        self._log = {}     # (dzien, sub) -> {id: rekord}
        self._sesje = {}   # sid -> dane

    # ── zasilanie (tylko atrapa) ──
    def zasil(self, dzien, sub, rekordy):
        kosz = self._log.setdefault((dzien, sub), {})
        for i, r in enumerate(rekordy):
            r = dict(r)
            id_ = str(r.pop("_id", None) or f"{sub}-{dzien}-{len(kosz) + i + 1}")
            kosz[id_] = r

    # ── rejestr telefonów ──
    def czytaj(self, dzien, sub):
        out = []
        for id_, r in self._log.get((dzien, sub), {}).items():
            x = copy.deepcopy(r)
            x["_id"] = id_
            x["_dzien"] = dzien
            out.append(x)
        return out

    def aktualizuj(self, dzien, sub, id_, pola):
        kosz = self._log.get((dzien, sub), {})
        if id_ not in kosz:
            raise KeyError(f"brak {sub}/{id_} w dniu {dzien}")
        kosz[id_].update(copy.deepcopy(pola))

    def usun(self, dzien, sub, id_):
        kosz = self._log.get((dzien, sub), {})
        if id_ not in kosz:
            raise KeyError(f"brak {sub}/{id_} w dniu {dzien}")
        del kosz[id_]

    # ── stan sesji ──
    def sesja_czytaj(self, sid):
        d = self._sesje.get(sid)
        return copy.deepcopy(d) if d is not None else None

    def sesja_zapisz(self, sid, dane):
        self._sesje[sid] = copy.deepcopy(dane)
