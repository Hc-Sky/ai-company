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
  /* Comparaison avant / après : deux cadres de la vraie page, mis à l'échelle, défilement calé, passages repérés. */
  function comparer() {
    const barre = document.querySelector("[data-comparer]"); if (!barre || barre.dataset.branche) return; barre.dataset.branche = "1";
    const seg = JSON.parse(barre.dataset.segments || "{}"), cadres = [...document.querySelectorAll("[data-cadre]")];
    let largeur = 1280, prets = 0, marques = { avant: [], apres: [] }, rang = -1, calage = false;
    const echelle = () => cadres.forEach(f => {
      const zone = f.parentElement, k = Math.min(1, zone.clientWidth / largeur);
      f.style.width = largeur + "px"; f.style.height = (zone.clientHeight / k) + "px"; f.style.transform = `scale(${k})`;
      f.style.left = Math.max(0, (zone.clientWidth - largeur * k) / 2) + "px";
    });
    // Repère « t » seulement là où sa phrase « c » apparaît (texte de la page aplati, espaces normalisés).
    const reperer = (doc, liste, classe) => {
      const trouves = [];
      if (!doc || !doc.body) return trouves;
      if (!doc.querySelector("style[data-lbt]")) {
        const style = doc.createElement("style"); style.dataset.lbt = "1";
        style.textContent = ".lbt-retire{background:#fde2e4;color:#8f1d2c;text-decoration:line-through;border-radius:3px;box-shadow:0 0 0 2px #fde2e4}.lbt-ajout{background:#d9f5e3;color:#0f5b2c;border-radius:3px;box-shadow:0 0 0 2px #d9f5e3}.lbt-repere{background:none;color:inherit;outline:2px dashed #1b9e5a;outline-offset:3px;border-radius:3px}";
        doc.head.append(style);
      }
      const norm = t => t.replace(/\s+/g, " ");
      for (const { c, t } of liste) {
        const noeuds = [], marcheur = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT);
        while (marcheur.nextNode()) { const n = marcheur.currentNode; if (!n.parentElement.closest("script,style,mark")) noeuds.push(n); }
        let plat = "", bornes = [];
        for (const n of noeuds) { bornes.push([plat.length, n]); plat += norm(n.nodeValue); }
        let depart = plat.indexOf(c);
        if (depart < 0) continue;
        const debut = depart + c.indexOf(t), fin = debut + t.length;
        const ou = pos => { let k = bornes.length - 1; while (k > 0 && bornes[k][0] > pos) k--; return [bornes[k][1], pos - bornes[k][0]]; };
        const [n1, o1] = ou(debut), [n2, o2] = ou(fin - 1);
        if (n1 !== n2 || norm(n1.nodeValue) !== n1.nodeValue) continue;  // passage à cheval sur deux éléments : on laisse
        const r = doc.createRange(); r.setStart(n1, o1); r.setEnd(n2, o2 + 1);
        const m = doc.createElement("mark"); m.className = classe; r.surroundContents(m); trouves.push(m);
      }
      return trouves.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
    };
    const pret = () => {
      if (++prets < cadres.length) return;
      const attente = document.querySelector("[data-attente]"); if (attente) attente.hidden = true;
      const [av, ap] = cadres.map(f => f.contentDocument);
      marques.avant = reperer(av, seg.retires || [], "lbt-retire"); marques.apres = reperer(ap, seg.ajoutes || [], "lbt-ajout").concat(reperer(ap, seg.reperes || [], "lbt-repere"))
        .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
      const compte = barre.querySelector("[data-compte]"); const n = (marques.avant.length || marques.apres.length);
      if (compte) compte.textContent = n ? `(${n})` : "";
      cadres.forEach(f => f.contentWindow.addEventListener("scroll", () => {   // défilement calé en proportion
        if (calage) return; calage = true;
        const src = f.contentWindow, autre = cadres.find(x => x !== f).contentWindow;
        const p = src.scrollY / Math.max(1, src.document.documentElement.scrollHeight - src.innerHeight);
        autre.scrollTo(0, p * (autre.document.documentElement.scrollHeight - autre.innerHeight));
        requestAnimationFrame(() => { calage = false; });
      }));
      if (n) aller(0);
    };
    const position = (m, win) => (m.getBoundingClientRect().top + win.scrollY) / Math.max(1, win.document.documentElement.scrollHeight);
    const aller = i => {
      const [wa, wb] = cadres.map(f => f.contentWindow);
      const guide = marques.avant.length ? marques.avant : marques.apres, wg = marques.avant.length ? wa : wb, wo = marques.avant.length ? wb : wa;
      const autres = marques.avant.length ? marques.apres : [];
      if (!guide.length) return;
      rang = (i + guide.length) % guide.length; calage = true;
      const m = guide[rang], p = position(m, wg);
      wg.scrollTo(0, m.getBoundingClientRect().top + wg.scrollY - wg.innerHeight / 3);
      // l'autre page : le repère le plus proche en proportion de la page, sinon la même proportion
      const proche = autres.reduce((best, x) => !best || Math.abs(position(x, wo) - p) < Math.abs(position(best, wo) - p) ? x : best, null);
      wo.scrollTo(0, proche && Math.abs(position(proche, wo) - p) < 0.08 ? proche.getBoundingClientRect().top + wo.scrollY - wo.innerHeight / 3
        : p * wo.document.documentElement.scrollHeight - wo.innerHeight / 3);
      setTimeout(() => { calage = false; }, 60);
    };
    cadres.forEach(f => { if (f.contentDocument && f.contentDocument.readyState === "complete" && f.contentDocument.body && f.contentDocument.body.childElementCount) pret(); else f.addEventListener("load", pret); });
    barre.querySelector("[data-suivant]").addEventListener("click", () => aller(rang + 1));
    barre.querySelectorAll("input[name=largeur]").forEach(r => r.addEventListener("change", () => { largeur = Number(r.value); echelle(); }));
    addEventListener("resize", echelle); echelle();
  }
  document.addEventListener("DOMContentLoaded", comparer);
  document.addEventListener("htmx:afterSettle", comparer);
  document.addEventListener("DOMContentLoaded", brancher);
  document.addEventListener("htmx:afterSettle", brancher);
})();
