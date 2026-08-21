# Wyciąga z legacy app.py (zakładka „📞 Rejestr telefonów”) listę ETYKIET widocznych dla człowieka
# — nagłówki, podpisy, etykiety pól, rozwinięć, przycisków, metryk, opcje statusów i KOLUMNY tabel —
# w kolejności pojawiania się w kodzie. Wynik leży w tests/legacy/etykiety.json (zamrożony obraz
# legacy), a test 1:1 porównuje z nim wyrenderowaną stronę apki.
#
# Odświeżenie obrazu (gdy legacy się zmieni):
#   LEGACY_APP_PY=~/wiezowiec-test/app.py .venv/bin/python tests/legacy_etykiety.py
import ast
import json
import os
import re
import sys
from pathlib import Path

WIDGETY_TEKST = {"subheader": "naglowek", "markdown": "naglowek", "caption": "podpis",
                 "info": "komunikat", "warning": "komunikat", "expander": "rozwiniecie",
                 "button": "przycisk", "download_button": "przycisk", "date_input": "pole",
                 "text_input": "pole", "multiselect": "pole", "checkbox": "pole",
                 "metric": "metryka"}
_SMIECI = re.compile(r'^[\s#*·—/()"„”:]+|[\s*·—/()"„”:]+$')


def oczysc(t):
    """Tekst bez markdownu i brzegowej interpunkcji (to, co widzi człowiek); '' gdy to sama interpunkcja."""
    t = t.replace("**", "")
    t = _SMIECI.sub("", t).strip()
    if not re.search(r"[^\W_]", t) and not any(ord(ch) > 0x2100 for ch in t):
        return ""          # np. „>” albo „—” — resztki składni, nie etykiety (emoji zostają)
    return t


def _tekst(node):
    """Literalne kawałki tekstu z węzła: stała, f-string (tylko stałe części), konkatenacja."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        return [v.value for v in node.values
                if isinstance(v, ast.Constant) and isinstance(v.value, str)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _tekst(node.left) + _tekst(node.right)
    return []


def _klucze(node):
    if isinstance(node, ast.Dict):
        return [k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    return []


def _kolumny_wyswietlane(klucze):
    """Słownik jest WIERSZEM tabeli, gdy wszystkie klucze są etykietami (bez _ i nie małymi literami)."""
    kl = [k for k in klucze if not k.startswith("_")]
    if not kl or len(kl) != len(klucze) - sum(1 for k in klucze if k.startswith("_")):
        return []
    if any(k == k.lower() for k in kl):
        return []
    return kl


def _kolumny_dataframe(call, listy, ramki):
    """Kolumny tabeli z wywołania pd.DataFrame(...) lub st.dataframe(nazwa_ramki)."""
    for kw in call.keywords:
        if kw.arg == "columns" and isinstance(kw.value, (ast.List, ast.Tuple)):
            return [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
        if kw.arg == "columns" and isinstance(kw.value, ast.Name):
            return listy.get(kw.value.id, [])
    if not call.args:
        return []
    a = call.args[0]
    if isinstance(a, ast.Name):
        return ramki.get(a.id, [])
    if isinstance(a, ast.ListComp):
        return _kolumny_wyswietlane(_klucze(a.elt))
    if isinstance(a, ast.List) and a.elts:
        return _kolumny_wyswietlane(_klucze(a.elts[0]))
    if isinstance(a, ast.Call):
        return _kolumny_dataframe(a, listy, ramki)
    return []


def wyciagnij(sciezka):
    drzewo = ast.parse(Path(sciezka).read_text(encoding="utf-8"))
    blok = None
    for n in ast.walk(drzewo):
        if isinstance(n, ast.With) and any(
                isinstance(i.context_expr, ast.Name) and i.context_expr.id == "tab_telefony"
                for i in n.items):
            blok = n
            break
    assert blok is not None, "brak bloku `with tab_telefony:`"

    listy, slowniki, ramki = {}, {}, {}
    for n in ast.walk(blok):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            cel, v = n.targets[0].id, n.value
            if isinstance(v, ast.List) and v.elts and all(isinstance(e, ast.Constant) for e in v.elts):
                listy[cel] = [e.value for e in v.elts]
            elif isinstance(v, ast.Dict):
                slowniki[cel] = _klucze(v)
            elif (isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute)
                  and v.func.attr == "DataFrame"):
                ramki[cel] = _kolumny_dataframe(v, listy, ramki)

    out = []
    for n in ast.walk(blok):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if not isinstance(f, ast.Attribute):
            continue
        if isinstance(f.value, ast.Name) and f.value.id == "st":
            nazwa = f.attr
            if nazwa in WIDGETY_TEKST and n.args:
                for t in _tekst(n.args[0]):
                    t = oczysc(t)
                    if t and not t.startswith("<"):
                        out.append({"lineno": n.lineno, "typ": WIDGETY_TEKST[nazwa], "tekst": t})
            elif nazwa == "dataframe":
                kol = _kolumny_dataframe(n, listy, ramki)
                if kol:
                    out.append({"lineno": n.lineno, "typ": "kolumny", "tekst": kol})
            elif nazwa == "selectbox" and len(n.args) > 1:
                a1 = n.args[1]
                if (isinstance(a1, ast.Call) and isinstance(a1.func, ast.Name) and a1.func.id == "list"
                        and a1.args and isinstance(a1.args[0], ast.Call)
                        and isinstance(a1.args[0].func, ast.Attribute)
                        and isinstance(a1.args[0].func.value, ast.Name)):
                    out.append({"lineno": n.lineno, "typ": "opcje",
                                "tekst": slowniki.get(a1.args[0].func.value.id, [])})
        elif f.attr == "metric" and n.args:            # _d1.metric("…", wartość)
            for t in _tekst(n.args[0]):
                out.append({"lineno": n.lineno, "typ": "metryka", "tekst": oczysc(t)})
        elif (f.attr == "append" and n.args and isinstance(n.args[0], ast.Dict)
              and isinstance(f.value, ast.Name) and f.value.id.startswith("_rows")):
            kl = _kolumny_wyswietlane(_klucze(n.args[0]))    # _rows_vs / _rows_os .append({...})
            if kl:
                out.append({"lineno": n.lineno, "typ": "kolumny", "tekst": kl})
        elif f.attr == "setdefault" and len(n.args) == 2 and isinstance(n.args[1], ast.Dict):
            klucze = _klucze(n.args[1])
            if not any(k.startswith("_") for k in klucze):   # _byz / _do_zlec / _rows_d (nie _osoby)
                kl = _kolumny_wyswietlane(klucze)
                if kl:
                    out.append({"lineno": n.lineno, "typ": "kolumny", "tekst": kl})
    out.sort(key=lambda r: r["lineno"])
    # te same kolumny kilka razy pod rząd (np. trzy append do _r_all) → jedna pozycja
    zw = []
    for r in out:
        if zw and r["typ"] == "kolumny" and zw[-1]["typ"] == "kolumny" and zw[-1]["tekst"] == r["tekst"]:
            continue
        zw.append(r)
    return zw


if __name__ == "__main__":
    src = os.environ.get("LEGACY_APP_PY") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if not src:
        sys.exit("podaj LEGACY_APP_PY=… (ścieżka do app.py legacy)")
    dane = wyciagnij(os.path.expanduser(src))
    cel = Path(__file__).parent / "legacy" / "etykiety.json"
    cel.parent.mkdir(parents=True, exist_ok=True)
    cel.write_text(json.dumps(dane, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"zapisano {len(dane)} etykiet → {cel}")
