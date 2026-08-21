// Zmiana widżetu = zapis stanu sesji i przeliczenie strony (jak rerun w Streamlicie).
// Bez inline-JS (CSP script-src 'self'); bez tego skryptu formularz dalej działa przyciskami.
(function () {
  function start() {
    var f = document.getElementById("zakladka");
    if (!f) { return; }
    var domyslny = document.getElementById("akcja-stan");
    function zapisz() {
      if (f.requestSubmit && domyslny) { f.requestSubmit(domyslny); }
      else if (domyslny) { domyslny.click(); }
      else { f.submit(); }
    }
    var pola = f.querySelectorAll("[data-auto]");
    for (var i = 0; i < pola.length; i++) {
      pola[i].addEventListener("change", zapisz);
    }
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); }
  else { start(); }
})();
