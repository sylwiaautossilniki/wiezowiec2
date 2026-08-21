# „🔎 Surowy log zdarzeń (diagnostyka)” — wszystkie zdarzenia z zaznaczonych dni.
from .narzedzia import kraj, kto_disp, mom

KOL_SUROWY = ["MOMENT", "TYP", "NR", "KTO", "DO KOGO", "WYNIK", "ŹRÓDŁO", "GRUPA", "ID POSTU", "WYKRYTE"]


def log(K):
    raw = []
    spoza = []     # jak w legacy: zbierane nigdzie — podpis o „rozmowach spoza zakresu” nie zapala się
    for z in K.deleg:
        raw.append({"MOMENT": mom(z), "TYP": (z.get("typ") or "zlecenie").upper(),
                    "NR": z.get("numer_zamowienia", ""), "KTO": z.get("zlecil", ""),
                    "DO KOGO": z.get("do_kogo", ""), "WYNIK": "", "ŹRÓDŁO": "",
                    "GRUPA": kraj(z), "ID POSTU": z.get("id_postu", ""), "WYKRYTE": "—"})
    for c in K.calls_pelne:
        raw.append({"MOMENT": mom(c), "TYP": ("TELEFON" if (c.get("wynik") or "") != "bez_rozmowy"
                                              else "WPIS BEZ ROZMOWY"),
                    "NR": c.get("numer_zamowienia", ""),
                    "KTO": kto_disp(c), "DO KOGO": "", "WYNIK": c.get("wynik", ""),
                    "ŹRÓDŁO": c.get("zrodlo", ""), "GRUPA": kraj(c),
                    "ID POSTU": str(c.get("zlecenie_post_id") or ""),
                    "WYKRYTE": (c.get("wykryte_dnia") or "—")})
    wiersze = sorted(raw, key=lambda r: r["MOMENT"], reverse=True)
    podpis = (f"Zdarzeń: {len(raw)} · zleceń/ponagleń: {len(K.deleg)} · telefonów: {len(K.calls)}"
              + (f" · wpisów bez rozmowy: {len(K.bez_rozmowy)}" if K.bez_rozmowy else "")
              + (f" · rozmów spoza zakresu (użytych przy zleceniach): {len(spoza)}" if spoza else "")
              + f" · obsada: {len(K.obsada)}")
    return {"wiersze": wiersze, "podpis": podpis}
