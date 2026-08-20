# Magazyn rejestru telefonów. Zapis = WYŁĄCZNIE oceny istniejących rozmów
# (semantyka 1:1 z żywej zakładki: „nie kasujemy — oznaczamy").
# Kasowanie danych świadomie NIE istnieje w tej apce (decyzja właścicielki).
EFEKTYWNE = ("ustalono_termin", "ustalono_termin_na_termin", "zwrot")


class PamieciowyStore:
    """Magazyn w pamięci — DEV i testy. Wersja Firestore za tym samym interfejsem."""

    def __init__(self):
        self._dane = {}  # {(dzien, sub): [rekordy]}

    def zasil(self, dzien, sub, rekordy):
        self._dane.setdefault((dzien, sub), []).extend(dict(r) for r in rekordy)

    def czytaj(self, dzien, sub):
        out = []
        for r in self._dane.get((dzien, sub), []):
            x = dict(r)
            x["_dzien"] = dzien
            out.append(x)
        return out

    def czytaj_zakres(self, dni, sub):
        out = []
        for d in dni:
            out.extend(self.czytaj(d, sub))
        return out

    def _znajdz(self, dzien, call_id):
        for r in self._dane.get((dzien, "calls"), []):
            if r.get("_id") == call_id:
                return r
        raise KeyError(f"brak rozmowy {call_id} w dniu {dzien}")

    def ocen_rozmowe(self, dzien, call_id, wynik):
        r = self._znajdz(dzien, call_id)
        r.update({
            "wynik": wynik,
            "efektywny": wynik in EFEKTYWNE,
            "ocena_reczna": True,
        })

    def archiwizuj(self, dzien, call_id):
        r = self._znajdz(dzien, call_id)
        r.update({"wynik": "archiwum", "efektywny": False, "zarchiwizowane": True})
