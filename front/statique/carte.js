/* Carte interactive d'une mission : arborescence de gauche à droite, liens transversaux en pointillés.
   Les données viennent du serveur (validées, bornées) ; tout le texte passe par textContent, jamais par innerHTML. */
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const L = 236, H = 58, ECART_X = 70, ECART_Y = 12, ECART_SILO = 22;
  // Palette catégorielle validée (daltonisme, contraste) : clair puis sombre, dans un ordre fixe.
  const SERIES = { clair: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"], sombre: ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"] };
  const GENRES = { accueil: "Accueil", mere: "Page mère", fille: "Page fille", article: "Article", page: "Page", etape: "Étape", element: "Élément", groupe: "Regroupement" };
  const STATUTS = { existant: "existant", propose: "proposé", conditionnel: "conditionnel" };

  function el(nom, attrs = {}, parent) {
    const n = document.createElementNS(NS, nom);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.append(n);
    return n;
  }
  function html(nom, classe, texte) { const n = document.createElement(nom); if (classe) n.className = classe; if (texte != null) n.textContent = texte; return n; }

  // Coupe un titre en deux lignes au plus, sur la largeur de la boîte.
  function lignes(texte, max) {
    const mots = texte.split(" "), sortie = [];
    let ligne = "";
    for (const mot of mots) {
      const essai = ligne ? ligne + " " + mot : mot;
      if (essai.length <= max) { ligne = essai; continue; }
      if (ligne) sortie.push(ligne);
      ligne = mot.length > max ? mot.slice(0, max - 1) + "…" : mot;
      if (sortie.length === 2) break;
    }
    if (sortie.length < 2 && ligne) sortie.push(ligne);
    if (sortie.length === 2 && sortie.join(" ").length < texte.length) sortie[1] = sortie[1].replace(/.?$/, "…");
    return sortie.slice(0, 2);
  }

  // Au-delà de ce nombre de boîtes, la carte s'ouvre repliée : la racine et son premier niveau, le reste à déplier.
  const REPLIER_AU_DELA = 40;

  function structure(donnees) {
    const parId = new Map(donnees.noeuds.map(n => [n.id, { ...n, enfants: [] }]));
    const racines = [];
    for (const n of parId.values()) (n.parent && parId.has(n.parent) ? parId.get(n.parent).enfants : racines).push(n);
    const compter = n => (n.descendants = n.enfants.reduce((t, e) => t + 1 + compter(e), 0));
    const profondeur = (n, niveau) => { n.niveau = niveau; n.enfants.forEach(e => profondeur(e, niveau + 1)); };
    racines.forEach(r => { compter(r); profondeur(r, 0); });
    return { noeuds: parId, racines };
  }

  // Place les boîtes visibles ; une branche repliée compte comme une feuille, ses descendants sont masqués.
  function disposer({ noeuds, racines }, replies) {
    for (const n of noeuds.values()) n.visible = false;
    let y = 0, profondeur = 0;
    function placer(n, niveau) {
      n.visible = true; profondeur = Math.max(profondeur, niveau);
      n.x = niveau * (L + ECART_X);
      if (!n.enfants.length || replies.has(n.id)) { n.y = y; y += H + ECART_Y; return; }
      n.enfants.forEach((e, i) => {
        // Un peu d'air entre deux branches principales (les silos).
        if (i && niveau <= 1 && e.enfants.length && !replies.has(e.id)) y += ECART_SILO;
        placer(e, niveau + 1);
      });
      n.y = (n.enfants[0].y + n.enfants[n.enfants.length - 1].y) / 2;
    }
    racines.forEach((r, i) => { if (i) y += ECART_SILO * 2; placer(r, 0); });
    return { largeur: (profondeur + 1) * (L + ECART_X) - ECART_X, hauteur: Math.max(y - ECART_Y, H) };
  }

  function jetons() {
    const s = getComputedStyle(document.documentElement), v = nom => s.getPropertyValue(nom).trim();
    const sombre = matchMedia("(prefers-color-scheme: dark)").matches;
    return { surface: v("--surface") || "#fff", fond: v("--surface-douce") || "#f5f5f4", bordure: v("--bordure-forte") || "#d6d3d1", texte: v("--texte") || "#1c1917", doux: v("--texte-doux") || "#57534e", pale: v("--texte-pale") || "#a8a29e", accent: v("--accent") || "#713cf5", series: sombre ? SERIES.sombre : SERIES.clair };
  }

  function monter(figure) {
    if (figure.dataset.pret) return;
    let donnees;
    try { donnees = JSON.parse(figure.querySelector(".carte-donnees").textContent); } catch { return; }
    figure.dataset.pret = "1";
    const groupes = new Map(donnees.groupes.map((g, i) => [g.id, { ...g, rang: i }]));
    const arbre = structure(donnees), noeuds = arbre.noeuds;
    const replies = new Set(donnees.noeuds.length > REPLIER_AU_DELA ? [...noeuds.values()].filter(n => n.niveau >= 1 && n.enfants.length).map(n => n.id) : []);
    let { largeur, hauteur } = disposer(arbre, replies);

    const scene = html("div", "carte-scene");
    const outils = html("div", "carte-outils");
    const svg = el("svg", { role: "img", "aria-label": "Carte : " + donnees.titre + ". La même information est disponible en liste sous la carte.", tabindex: "0" });
    const calque = el("g", {}, svg), traitsArbre = el("g", { class: "carte-arbre" }, calque), traitsLiens = el("g", { class: "carte-liens" }, calque), boites = el("g", {}, calque);
    const bulle = html("div", "carte-bulle"); bulle.hidden = true;
    const legende = html("div", "carte-legende");
    scene.append(svg, outils, bulle);
    figure.querySelector(".carte-titre").after(scene, legende);

    // Au-delà de 8 liens transversaux, ils ne s'affichent qu'au survol ou à la demande : l'arbre reste lisible.
    let t = jetons(), camera = { k: 1, x: 0, y: 0 }, maillage = donnees.liens.length <= 8, survol = null, deplace = null, pan = null;
    const couleur = id => { const g = groupes.get(id); return g && g.rang < t.series.length ? t.series[g.rang] : t.pale; };
    const vers = new Map(), depuis = new Map();
    for (const l of donnees.liens) { (depuis.get(l.de) || depuis.set(l.de, []).get(l.de)).push(l); (vers.get(l.vers) || vers.set(l.vers, []).get(l.vers)).push(l); }

    function chemin(a, b) {
      const x1 = a.x + L, y1 = a.y + H / 2, x2 = b.x, y2 = b.y + H / 2, m = (x1 + x2) / 2;
      return `M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`;
    }
    function arc(a, b) {
      // Lien transversal : courbe par la droite des boîtes pour ne pas couper l'arbre.
      // Même colonne : la courbe reste dans l'espace entre deux colonnes.
      const x1 = a.x + L, y1 = a.y + H / 2, x2 = b.x + L, y2 = b.y + H / 2, bombe = Math.min(ECART_X * 0.8, 24 + Math.abs(y2 - y1) / 8);
      if (Math.abs(a.x - b.x) > 1) { const c = a.x < b.x ? [a, b] : [b, a]; return `M${c[0].x + L},${c[0].y + H / 2} C${c[0].x + L + 60},${c[0].y + H / 2 - 30} ${c[1].x - 60},${c[1].y + H / 2 - 30} ${c[1].x},${c[1].y + H / 2}`; }
      return `M${x1},${y1} C${x1 + bombe},${y1} ${x2 + bombe},${y2} ${x2},${y2}`;
    }

    const refs = new Map();
    function construire() {
      boites.replaceChildren(); refs.clear();
      for (const n of noeuds.values()) {
        const g = el("g", { class: "carte-noeud", tabindex: "0", role: "button", "aria-label": `${n.titre}, ${GENRES[n.genre]}, ${STATUTS[n.statut]}` + (n.detail ? ". " + n.detail : "") }, boites);
        g.dataset.id = n.id;
        const cadre = el("rect", { width: L, height: H, rx: 8, "stroke-dasharray": n.statut === "conditionnel" ? "4 3" : "none" }, g);
        const barre = el("rect", { x: 0, y: 0, width: 5, height: H, rx: 2 }, g);
        const meta = el("text", { x: 14, y: 17, "font-size": 10.5, "font-weight": 600, "letter-spacing": ".02em" }, g);
        meta.textContent = (GENRES[n.genre] + (n.statut !== "propose" ? " · " + STATUTS[n.statut] : "")).toUpperCase();
        const titres = lignes(n.titre, 30).map((ligne, i) => { const tx = el("text", { x: 14, y: 35 + i * 15, "font-size": 13, "font-weight": 600 }, g); tx.textContent = ligne; return tx; });
        let pli = null;
        if (n.enfants.length) {
          // Bouton de pli sur le bord droit : « + 12 » replié (pages cachées), « − » déplié.
          pli = el("g", { class: "carte-pli", transform: `translate(${L},${H / 2})` }, g);
          pli.dataset.pli = n.id;
          el("rect", { x: -11, y: -11, height: 22, rx: 11 }, pli);
          el("text", { x: 0, y: 4, "font-size": 11.5, "font-weight": 650, "text-anchor": "middle" }, pli);
          const titre = el("title", {}, pli); titre.textContent = "Déplier ou replier";
        }
        refs.set(n.id, { g, cadre, barre, meta, titres, pli });
      }
    }
    function voisin(n) {
      return survol === n.id || (depuis.get(survol) || []).some(l => l.vers === n.id) || (vers.get(survol) || []).some(l => l.de === n.id) || n.parent === survol || noeuds.get(survol)?.parent === n.id;
    }
    function dessiner() {
      t = jetons();
      traitsArbre.replaceChildren(); traitsLiens.replaceChildren();
      for (const n of noeuds.values()) if (n.visible && n.parent && noeuds.has(n.parent)) el("path", { d: chemin(noeuds.get(n.parent), n), fill: "none", stroke: t.bordure, "stroke-width": 1.5 }, traitsArbre);
      for (const l of donnees.liens) {
        if (!noeuds.get(l.de).visible || !noeuds.get(l.vers).visible) continue;
        const actif = survol && (l.de === survol || l.vers === survol);
        if (!maillage && !actif) continue;
        el("path", { d: arc(noeuds.get(l.de), noeuds.get(l.vers)), fill: "none", stroke: t.accent, "stroke-width": actif ? 2 : 1.5, "stroke-dasharray": "5 4", opacity: survol ? (actif ? 1 : 0.12) : 0.45 }, traitsLiens);
      }
      for (const n of noeuds.values()) {
        const r = refs.get(n.id), choisi = survol === n.id;
        r.g.style.display = n.visible ? "" : "none";
        if (r.pli) {
          const ferme = replies.has(n.id), texte = ferme ? "+" + n.descendants : "−", largeurPli = ferme ? 14 + texte.length * 7 : 22;
          const [fond, libelle] = r.pli.children;
          fond.setAttribute("x", -largeurPli / 2); fond.setAttribute("width", largeurPli);
          fond.setAttribute("fill", ferme ? t.accent : t.surface); fond.setAttribute("stroke", ferme ? t.accent : t.bordure);
          libelle.textContent = texte; libelle.setAttribute("fill", ferme ? "#fff" : t.doux);
          r.g.setAttribute("aria-expanded", String(!ferme));
        }
        r.g.setAttribute("transform", `translate(${n.x},${n.y})`);
        r.g.setAttribute("opacity", survol && !voisin(n) ? 0.35 : 1);
        r.cadre.setAttribute("fill", n.genre === "accueil" ? t.fond : t.surface);
        r.cadre.setAttribute("stroke", choisi ? t.accent : t.bordure); r.cadre.setAttribute("stroke-width", choisi ? 2 : 1);
        r.barre.setAttribute("fill", couleur(n.groupe)); r.meta.setAttribute("fill", t.doux);
        for (const tx of r.titres) tx.setAttribute("fill", t.texte);
      }
      appliquer();
    }

    function appliquer() { calque.setAttribute("transform", `translate(${camera.x},${camera.y}) scale(${camera.k})`); }
    const LISIBLE = 0.8;
    function ajuster(tout) {
      // La barre d'outils occupe le haut : la carte se cale dessous. Au départ, jamais en dessous d'une taille lisible.
      const r = svg.getBoundingClientRect(), marge = 24, haut = outils.offsetHeight + 20;
      const k = Math.min(1.2, Math.max(0.15, Math.min((r.width - marge * 2) / largeur, (r.height - haut - marge) / hauteur)));
      if (tout || k >= LISIBLE) {
        camera.k = k; camera.x = (r.width - largeur * k) / 2; camera.y = haut + (r.height - haut - marge - hauteur * k) / 2;
      } else {
        // Trop grande pour tenir lisible : on ouvre sur la racine, à gauche, centrée en hauteur.
        const racine = [...noeuds.values()].find(n => !n.parent) || noeuds.values().next().value;
        camera.k = LISIBLE; camera.x = largeur * LISIBLE <= r.width - marge * 2 ? (r.width - largeur * LISIBLE) / 2 : marge;
        camera.y = haut + (r.height - haut) / 2 - (racine.y + H / 2) * LISIBLE;
      }
      appliquer();
    }
    function zoomer(facteur, px, py) {
      const r = svg.getBoundingClientRect(); px ??= r.width / 2; py ??= r.height / 2;
      const k = Math.min(3, Math.max(0.15, camera.k * facteur)), f = k / camera.k;
      camera.x = px - (px - camera.x) * f; camera.y = py - (py - camera.y) * f; camera.k = k; appliquer();
    }

    function montrer(id, ancre) {
      const n = noeuds.get(id); if (!n) return;
      bulle.replaceChildren();
      bulle.append(html("strong", null, n.titre), html("span", "meta", [GENRES[n.genre], STATUTS[n.statut], groupes.get(n.groupe)?.nom].filter(Boolean).join(" · ")));
      if (n.url) bulle.append(html("code", "carte-url", n.url));
      if (n.detail) bulle.append(html("p", null, n.detail));
      const sortants = (depuis.get(id) || []).map(l => "→ " + noeuds.get(l.vers).titre + (l.ancre ? " « " + l.ancre + " »" : ""));
      const entrants = (vers.get(id) || []).map(l => "← " + noeuds.get(l.de).titre + (l.ancre ? " « " + l.ancre + " »" : ""));
      if (sortants.length || entrants.length) { const ul = html("ul"); for (const s of [...sortants, ...entrants].slice(0, 8)) ul.append(html("li", null, s)); bulle.append(ul); }
      if (n.sources?.length) bulle.append(html("span", "meta", "Sources : " + n.sources.join(", ")));  // le cerveau SEO n'en fournit pas
      bulle.hidden = false;
      // À droite de la boîte, sinon à gauche, sinon dessous : jamais sur la boîte elle-même.
      const s = scene.getBoundingClientRect(), a = ancre.getBoundingClientRect(), w = bulle.offsetWidth, h = bulle.offsetHeight;
      let gauche = a.right - s.left + 10, haut = a.top - s.top;
      if (gauche + w > s.width - 8) gauche = a.left - s.left - w - 10;
      if (gauche < 8) { gauche = Math.min(s.width - w - 8, Math.max(8, a.left - s.left)); haut = a.bottom - s.top + 8 + h > s.height ? a.top - s.top - h - 8 : a.bottom - s.top + 8; }
      bulle.style.left = gauche + "px"; bulle.style.top = Math.min(s.height - h - 8, Math.max(8, haut)) + "px";
    }
    function cacher() { bulle.hidden = true; }
    // Déplier ou replier une branche : la boîte touchée reste au même endroit à l'écran.
    function basculer(id) {
      const n = noeuds.get(id), avant = n.y;
      if (replies.has(id)) replies.delete(id); else replies.add(id);
      ({ largeur, hauteur } = disposer(arbre, replies));
      camera.y += (avant - n.y) * camera.k; cacher(); dessiner(); majDeplier();
    }
    function survoler(id, cible) { if (survol === id) return; survol = id; dessiner(); if (id && cible) montrer(id, refs.get(id)?.g || cible); else cacher(); }

    // Interactions : survol et focus montrent le détail ; glisser une boîte la déplace ; glisser le fond déplace la vue.
    const point = e => { const r = svg.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
    boites.addEventListener("pointerover", e => { const g = e.target.closest(".carte-noeud"); if (g && !deplace && !pan) survoler(g.dataset.id, g); });
    boites.addEventListener("pointerout", e => { const g = e.target.closest(".carte-noeud"); if (g && !g.contains(e.relatedTarget) && !deplace) survoler(null); });
    boites.addEventListener("focusin", e => { const g = e.target.closest(".carte-noeud"); if (g) survoler(g.dataset.id, g); });
    boites.addEventListener("focusout", () => { if (!scene.contains(document.activeElement)) survoler(null); });
    svg.addEventListener("pointerdown", e => {
      if (e.button !== 0) return;
      const g = e.target.closest(".carte-noeud"), p = point(e), pli = e.target.closest(".carte-pli");
      if (pli) { basculer(pli.dataset.pli); return; }
      if (g) { const n = noeuds.get(g.dataset.id); deplace = { n, px: p.x, py: p.y, x: n.x, y: n.y, bouge: false }; }
      else pan = { px: p.x, py: p.y, x: camera.x, y: camera.y };
      svg.setPointerCapture(e.pointerId); scene.classList.add("glisse");
    });
    svg.addEventListener("pointermove", e => {
      const p = point(e);
      if (deplace) {
        if (!deplace.bouge && Math.hypot(p.x - deplace.px, p.y - deplace.py) < 4) return;
        deplace.bouge = true; cacher();
        deplace.n.x = deplace.x + (p.x - deplace.px) / camera.k; deplace.n.y = deplace.y + (p.y - deplace.py) / camera.k; dessiner();
      } else if (pan) { camera.x = pan.x + p.x - pan.px; camera.y = pan.y + p.y - pan.py; appliquer(); }
    });
    const fin = () => { deplace = null; pan = null; scene.classList.remove("glisse"); };
    svg.addEventListener("pointerup", fin); svg.addEventListener("pointercancel", fin);
    svg.addEventListener("wheel", e => { e.preventDefault(); const p = point(e); zoomer(Math.exp(-Math.max(-100, Math.min(100, e.deltaY)) * 0.003), p.x, p.y); }, { passive: false });
    svg.addEventListener("keydown", e => {
      if (e.target !== svg) return;
      const pas = e.shiftKey ? 90 : 30, d = { ArrowLeft: [pas, 0], ArrowRight: [-pas, 0], ArrowUp: [0, pas], ArrowDown: [0, -pas] }[e.key];
      if (d) { e.preventDefault(); camera.x += d[0]; camera.y += d[1]; appliquer(); }
      else if (e.key === "+" || e.key === "=") zoomer(1.2); else if (e.key === "-") zoomer(0.8); else if (e.key === "0") ajuster(true);
    });
    boites.addEventListener("keydown", e => {
      const g = e.target.closest(".carte-noeud");
      if (g && (e.key === "Enter" || e.key === " ") && noeuds.get(g.dataset.id).enfants.length) { e.preventDefault(); basculer(g.dataset.id); }
    });
    scene.addEventListener("keydown", e => { if (e.key === "Escape") { if (figure.classList.contains("agrandie")) agrandir(); else { survoler(null); svg.focus(); } } });

    function bouton(texte, nom, action, classe) { const b = html("button", "carte-bouton" + (classe ? " " + classe : ""), texte); b.type = "button"; b.title = nom; b.setAttribute("aria-label", nom); b.onclick = action; outils.append(b); return b; }
    bouton("＋", "Agrandir", () => zoomer(1.25)); bouton("−", "Réduire", () => zoomer(0.8)); bouton("↺", "Voir toute la carte", () => ajuster(true));
    const avecBranches = [...noeuds.values()].filter(n => n.enfants.length);
    const deplier = avecBranches.length > 1 ? bouton("Tout déplier", "Déplier ou replier toutes les branches", () => {
      if (replies.size) replies.clear(); else avecBranches.filter(n => n.niveau >= 1).forEach(n => replies.add(n.id));
      ({ largeur, hauteur } = disposer(arbre, replies)); cacher(); dessiner(); majDeplier(); ajuster();
    }, "carte-bascule") : null;
    function majDeplier() { if (deplier) deplier.textContent = replies.size ? "Tout déplier" : "Tout replier"; }
    majDeplier();
    if (donnees.liens.length) {
      const b = bouton("Maillage", "Afficher ou masquer les liens transversaux", () => { maillage = !maillage; b.setAttribute("aria-pressed", String(maillage)); dessiner(); }, "carte-bascule");
      b.setAttribute("aria-pressed", String(maillage));
    }
    function agrandir() { figure.classList.toggle("agrandie"); document.body.classList.toggle("carte-plein-ecran", figure.classList.contains("agrandie")); requestAnimationFrame(() => ajuster()); }
    bouton("⛶", "Plein écran", agrandir);
    bouton("SVG", "Télécharger la carte en SVG", () => telecharger("svg"), "carte-bascule");
    bouton("PNG", "Télécharger la carte en image PNG", () => telecharger("png"), "carte-bascule");

    function exporter() {
      // Copie autonome à la taille réelle : fond, police et couleurs écrites en dur.
      const copie = svg.cloneNode(true), marge = 32, w = largeur + marge * 2 + 260, h = hauteur + marge * 2;
      copie.setAttribute("xmlns", NS); copie.setAttribute("width", w); copie.setAttribute("height", h); copie.setAttribute("viewBox", `0 0 ${w} ${h}`);
      copie.removeAttribute("tabindex"); copie.querySelector("g").setAttribute("transform", `translate(${marge},${marge})`);
      const fond = el("rect", { width: w, height: h, fill: t.surface }); copie.prepend(fond);
      copie.setAttribute("font-family", "system-ui, -apple-system, Segoe UI, sans-serif");
      copie.querySelectorAll("[opacity]").forEach(n => n.removeAttribute("opacity"));
      return { texte: new XMLSerializer().serializeToString(copie), w, h };
    }
    function enregistrer(blob, nom) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nom; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
    function telecharger(format) {
      const nom = (donnees.titre || "carte").toLowerCase().normalize("NFD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "carte";
      const survolAvant = survol; survol = null; dessiner();
      const { texte, w, h } = exporter(); survol = survolAvant; dessiner();
      if (format === "svg") return enregistrer(new Blob([texte], { type: "image/svg+xml" }), nom + ".svg");
      const image = new Image(), echelle = Math.min(2, 8000 / Math.max(w, h));
      image.onload = () => { const c = document.createElement("canvas"); c.width = w * echelle; c.height = h * echelle; const ctx = c.getContext("2d"); ctx.scale(echelle, echelle); ctx.drawImage(image, 0, 0); c.toBlob(b => b && enregistrer(b, nom + ".png"), "image/png"); };
      image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(texte);
    }

    // Légende : chaque silo est nommé (la couleur n'est jamais seule), puis les styles de trait.
    for (const g of donnees.groupes) { const s = html("span"); const i = html("i"); i.style.background = couleur(g.id); s.append(i, document.createTextNode(g.nom)); legende.append(s); }
    const conditionnel = donnees.noeuds.some(n => n.statut === "conditionnel");
    if (conditionnel) { const s = html("span", "legende-trait legende-conditionnel"); s.append(html("i"), document.createTextNode("Conditionnel")); legende.append(s); }
    if (donnees.liens.length) { const s = html("span", "legende-trait legende-lien"); s.append(html("i"), document.createTextNode("Lien de maillage")); legende.append(s); }
    legende.append(html("small", null, "+ : déplier une branche · molette : zoom · fond : déplacer · boîte : glisser · survol : détail · ↺ : tout voir"));

    // Repliée, la carte est faite pour tenir à l'écran : elle s'ouvre cadrée en entier.
    construire(); dessiner(); ajuster(replies.size > 0);
    new ResizeObserver(() => { if (!deplace) ajuster(); }).observe(scene);
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", dessiner);
  }

  function tout() { document.querySelectorAll("[data-carte]").forEach(monter); }
  document.addEventListener("DOMContentLoaded", tout);
  document.addEventListener("htmx:afterSettle", tout);
})();
