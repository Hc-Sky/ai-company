/* Back-office du site : recherche instantanée dans les listes, compteurs de caractères, aperçu Google, alerte de modifications
   non enregistrées. Tout texte passe par textContent ; sans ce script, les pages restent complètes et utilisables. */
(() => {
  "use strict";
  function brancher() {
    const filtre = document.querySelector("[data-filtre]");
    if (filtre && !filtre.dataset.branche) {
      filtre.dataset.branche = "1";
      filtre.addEventListener("input", () => {
        const q = filtre.value.trim().toLowerCase();
        let visibles = 0;
        document.querySelectorAll("[data-cherche]").forEach(l => { const ok = !q || l.dataset.cherche.includes(q); l.hidden = !ok; if (ok) visibles++; });
        document.querySelectorAll("[data-groupe]").forEach(g => { g.hidden = !g.querySelector("[data-cherche]:not([hidden])"); });
        const vide = document.querySelector("[data-vide]"); if (vide) vide.hidden = visibles > 0;
      });
    }
    document.querySelectorAll("[data-compteur]").forEach(champ => {
      if (champ.dataset.branche) return; champ.dataset.branche = "1";
      const max = Number(champ.dataset.compteur), info = document.createElement("span");
      info.className = "sb-compteur"; champ.insertAdjacentElement("afterend", info);
      const maj = () => { const n = champ.value.length; info.textContent = `${n} / ${max}`; info.classList.toggle("sb-trop", n > max); };
      champ.addEventListener("input", maj); maj();
    });
    document.querySelectorAll("[data-mots]").forEach(champ => {
      if (champ.dataset.branche) return; champ.dataset.branche = "1";
      const info = document.createElement("span"); info.className = "sb-compteur"; champ.insertAdjacentElement("afterend", info);
      const maj = () => { const n = (champ.value.match(/\S+/g) || []).length; info.textContent = `${n} mots`; };
      champ.addEventListener("input", maj); maj();
    });
    document.querySelectorAll("[data-apercu]").forEach(champ => {
      if (champ.dataset.brancheApercu) return; champ.dataset.brancheApercu = "1";
      const cible = document.querySelector(`[data-apercu-cible="${champ.dataset.apercu}"]`);
      if (cible) champ.addEventListener("input", () => { cible.textContent = champ.value; });
    });
    const titre = document.querySelector("[data-adresse]"), apercu = document.querySelector("[data-adresse-apercu]");
    if (titre && apercu && !titre.dataset.branche) {
      titre.dataset.branche = "1";
      const form = titre.form, parent = form.querySelector("select[name=parent]");
      const maj = () => {
        const slug = titre.value.replace(/[’'‘`]/g, " ").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 70);
        const article = form.querySelector("input[name=genre]:checked")?.value === "article";
        apercu.textContent = slug ? (article ? `/guides/${slug}/` : `${parent ? parent.value : "/"}${slug}/`) : "—";
      };
      form.addEventListener("input", maj); form.addEventListener("change", maj); maj();
    }
    const form = document.querySelector("[data-garde-modifs]");
    if (form && !form.dataset.branche) {
      form.dataset.branche = "1"; let modifie = false;
      const note = form.querySelector("[data-modifs]");
      form.addEventListener("input", () => { modifie = true; if (note) note.hidden = false; });
      form.addEventListener("submit", () => { modifie = false; });
      window.addEventListener("beforeunload", e => { if (modifie) { e.preventDefault(); e.returnValue = ""; } });
    }
  }
  document.addEventListener("DOMContentLoaded", brancher);
  document.addEventListener("htmx:afterSettle", brancher);
})();
