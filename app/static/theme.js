// Motyw (ciemny/jasny): nakładany PRZED malowaniem strony (script w <head>), żeby nie mrugało.
// Skąd bierzemy wybór (w tej kolejności):
// 1. ?motyw=... w adresie (pulpit dokleja przy wejściu przez kafelek — działa na KAŻDEJ domenie),
// 2. ciasteczko `motyw` ze wspólnej domeny .aitossilniki.com (pulpit zapisuje je przy przełączeniu
//    w /ustawienia — przeżywa przekierowania SSO i wejścia bezpośrednie),
// 3. localStorage tej apki (ostatni zapamiętany wybór).
// Wybór z 1/2 zapisujemy do localStorage — apka pamięta go też offline/bezpośrednio.
(function () {
  try {
    var m = new URLSearchParams(window.location.search).get("motyw");
    if (m !== "light" && m !== "dark") {
      var c = document.cookie.match(/(?:^|;\s*)motyw=(light|dark)/);
      m = c ? c[1] : null;
    }
    if (m === "light" || m === "dark") localStorage.setItem("motyw", m);
    if (localStorage.getItem("motyw") === "light") {
      document.documentElement.setAttribute("data-theme", "light");
    }
  } catch (e) { /* prywatny tryb bez localStorage — zostaje ciemny */ }
})();
