/* Bulle des graphiques de mission : au survol ou au focus d'une marque, ses valeurs (texte du serveur, via textContent). */
(() => {
  "use strict";
  function monter(zone) {
    if (zone.dataset.pret) return;
    zone.dataset.pret = "1";
    const bulle = zone.querySelector(".graphique-bulle");
    function montrer(marque) {
      bulle.textContent = marque.dataset.info; bulle.hidden = false;
      const z = zone.getBoundingClientRect(), m = marque.getBoundingClientRect(), w = bulle.offsetWidth, h = bulle.offsetHeight;
      let gauche = m.left - z.left + m.width / 2 - w / 2, haut = m.top - z.top - h - 8;
      if (marque.classList.contains("g-colonne")) haut = 8;
      if (haut < 0) haut = m.bottom - z.top + 8;
      bulle.style.left = Math.min(z.width - w - 4, Math.max(4, gauche)) + "px"; bulle.style.top = haut + "px";
    }
    zone.addEventListener("pointerover", e => { const m = e.target.closest("[data-info]"); if (m) montrer(m); });
    zone.addEventListener("pointerleave", () => { bulle.hidden = true; });
    zone.addEventListener("focusin", e => { const m = e.target.closest("[data-info]"); if (m) montrer(m); });
    zone.addEventListener("focusout", () => { bulle.hidden = true; });
  }
  function tout() { document.querySelectorAll("[data-graphique] .graphique-zone").forEach(monter); }
  document.addEventListener("DOMContentLoaded", tout);
  document.addEventListener("htmx:afterSettle", tout);
})();
