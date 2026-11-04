/* Cerveau SEO : graphe façon Obsidian (force-graph, MIT) et carte des vecteurs. Tout texte passe par textContent. */
(() => {
  "use strict";
  const SERIES = { clair: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"], sombre: ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"] };
  const sombre = () => matchMedia("(prefers-color-scheme: dark)").matches;
  const jeton = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const teinte = i => i == null ? jeton("--texte-pale") : (sombre() ? SERIES.sombre : SERIES.clair)[i];
  const el = (nom, classe, texte) => { const n = document.createElement(nom); if (classe) n.className = classe; if (texte != null) n.textContent = texte; return n; };
  const nombre = v => v == null ? "—" : Number(v).toLocaleString("fr-FR");

  function legende(hote, entrees) {
    hote.replaceChildren();
    for (const e of entrees) { const s = el("span"); const i = el("i"); i.style.background = teinte(e.couleur); s.append(i, document.createTextNode(e.nom)); hote.append(s); }
  }

  async function graphe(section) {
    if (section.dataset.pret) return; section.dataset.pret = "1";
    const donnees = await (await fetch("/cerveau/graphe.json")).json();
    const canevas = section.querySelector("[data-canevas]"), panneau = section.querySelector("[data-panneau]");
    legende(section.querySelector("[data-legende]"), [...donnees.legende, { nom: "Vision / sans silo", couleur: null }]);
    const couches = { contenu: true, parent: true, mot_cle: false, vision: true, alertes: false };
    let cible = null;
    const voisins = new Map();
    for (const l of donnees.liens) {
      for (const [a, b] of [[l.source, l.target], [l.target, l.source]]) { if (!voisins.has(a)) voisins.set(a, new Set()); voisins.get(a).add(b); }
    }
    const visible = n => (n.genre === "mot_cle" ? couches.mot_cle : true) && (couches.vision || n.statut !== "vision") && (!couches.alertes || (n.alertes && n.alertes.length));
    const g = new ForceGraph(canevas)
      .graphData({ nodes: donnees.noeuds.map(n => ({ ...n })), links: donnees.liens.map(l => ({ ...l })) })
      .nodeId("id").backgroundColor("rgba(0,0,0,0)")
      .nodeVal(n => n.genre === "mot_cle" ? 0.6 : 1 + Math.sqrt(n.volume || 50) / 12)
      .nodeColor(n => n.genre === "mot_cle" ? jeton("--texte-pale") : teinte(n.couleur))
      .nodeVisibility(visible)
      .linkVisibility(l => couches[l.genre] && visible(typeof l.source === "object" ? l.source : { genre: "page" }) && visible(typeof l.target === "object" ? l.target : { genre: "page" }))
      .linkColor(l => cible && (l.source.id === cible || l.target.id === cible) ? jeton("--accent") : (l.genre === "parent" ? jeton("--bordure-forte") : jeton("--bordure")))
      .linkWidth(l => cible && (l.source.id === cible || l.target.id === cible) ? 1.6 : 0.5)
      .linkLineDash(l => l.genre === "mot_cle" ? [2, 2] : null)
      .nodeLabel(n => {
        const b = el("div", "cerveau-infobulle"); b.append(el("strong", null, n.nom));
        if (n.genre === "page") b.append(el("span", null, n.id), el("span", null, (n.mot_cle ? n.mot_cle + " · " : "") + nombre(n.volume) + " recherches/mois"));
        else b.append(el("span", null, "mot-clé · " + nombre(n.volume) + " recherches/mois"));
        if (n.alertes && n.alertes.length) b.append(el("span", "alerte", "⚠ " + n.alertes.join(", ")));
        return b;
      })
      .nodeCanvasObjectMode(() => "after")
      .nodeCanvasObject((n, ctx, echelle) => {
        if (n.alertes && n.alertes.length) { ctx.beginPath(); ctx.arc(n.x, n.y, 5 + 2 / echelle, 0, 2 * Math.PI); ctx.strokeStyle = jeton("--danger"); ctx.lineWidth = 1.5 / echelle; ctx.stroke(); }
        if (n.genre === "page" && (echelle > 2.2 || n.id === cible || (n.type === "pillar" && echelle > 0.7))) {
          ctx.font = `${11 / echelle}px system-ui, sans-serif`; ctx.fillStyle = jeton("--texte"); ctx.textAlign = "center"; ctx.fillText(n.nom, n.x, n.y + 9 + 4 / echelle);
        }
      })
      .onNodeClick(async n => {
        cible = n.id; g.linkColor(g.linkColor()); g.centerAt(n.x, n.y, 400);
        if (n.genre !== "page") { panneau.hidden = true; return; }
        const fiche = await (await fetch("/cerveau/page.json?route=" + encodeURIComponent(n.id))).json();
        panneau.replaceChildren(); panneau.hidden = false;
        const p = fiche.page, fermer = el("button", "carte-bouton", "×"); fermer.type = "button"; fermer.setAttribute("aria-label", "Fermer"); fermer.onclick = () => { panneau.hidden = true; cible = null; };
        panneau.append(fermer, el("h3", null, p.titre || p.route), el("p", "meta", p.route + " · " + (p.statut === "vision" ? "vision long terme" : "à construire") + (fiche.gabarit ? " · " + fiche.gabarit : "")));
        if (p.h1) panneau.append(el("p", null, "H1 : " + p.h1));
        const ul = el("ul"); for (const m of fiche.mots_cles) ul.append(el("li", null, `${m.texte} — ${m.emplacement}${m.statut === "remplace" ? " (remplacé)" : ""} · ${nombre(m.volume)}`));
        if (fiche.mots_cles.length) panneau.append(el("p", "meta", "Mots-clés"), ul);
        panneau.append(el("p", "meta", `${fiche.liens_entrants} liens entrants · ${fiche.liens_sortants} sortants · ${fiche.enfants.length} sous-pages`));
        if (fiche.site_actuel.length) panneau.append(el("p", "meta", "Existe sur le site actuel : " + fiche.site_actuel.map(s => s.url).join(", ")));
      })
      .warmupTicks(300).cooldownTicks(120).onEngineStop(() => { if (!section.dataset.cadre) { section.dataset.cadre = "1"; g.zoomToFit(400, 30); } });
    // L'arbre des silos structure la carte ; les liens de contenu s'affichent mais tirent peu, sinon tout se ramasse en pelote.
    g.d3Force("charge").strength(-55);
    g.d3Force("link").distance(l => l.genre === "parent" ? 22 : l.genre === "mot_cle" ? 12 : 70).strength(l => l.genre === "parent" ? 0.9 : l.genre === "mot_cle" ? 0.4 : 0.02);
    setTimeout(() => { if (!section.dataset.cadre) { section.dataset.cadre = "1"; g.zoomToFit(400, 30); } }, 2500);
    new ResizeObserver(() => g.width(canevas.clientWidth).height(canevas.clientHeight)).observe(canevas);
    section.querySelectorAll("[data-couche]").forEach(c => c.addEventListener("change", () => { couches[c.dataset.couche] = c.checked; g.nodeVisibility(g.nodeVisibility()); g.linkVisibility(g.linkVisibility()); }));
    section.querySelector("[data-recherche]").addEventListener("change", e => {
      const q = e.target.value.trim().toLowerCase(); if (!q) return;
      const n = g.graphData().nodes.find(x => x.genre === "page" && ((x.nom || "").toLowerCase().includes(q) || x.id.includes(q)));
      if (n) { cible = n.id; g.centerAt(n.x, n.y, 600); g.zoom(4, 600); g.linkColor(g.linkColor()); }
    });
  }

  async function carte(section) {
    if (section.dataset.pret) return; section.dataset.pret = "1";
    const d = await (await fetch("/cerveau/vecteurs.json")).json();
    const attente = section.querySelector("[data-chargement]");
    if (d.erreur) { attente.textContent = d.erreur; return; }
    attente.textContent = `${d.points.length} fiches projetées en 2 dimensions (${d.variance_2d} % de la variance gardée : une vue d'ensemble, pas une mesure). Modèle : ${d.modele}.`;
    const canvas = section.querySelector("[data-carte]"), bulle = section.querySelector("[data-bulle]"), ctx = canvas.getContext("2d");
    const graphe = await (await fetch("/cerveau/graphe.json")).json();
    const couleurs = Object.fromEntries(graphe.legende.map(l => [l.id, l.couleur]));
    legende(section.querySelector("[data-legende]"), [...graphe.legende, { nom: "Mots-clés, règles, concurrents, vision", couleur: null }]);
    const xs = d.points.map(p => p.x), ys = d.points.map(p => p.y);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const hors = new Set(d.hors_silo.map(h => "page:" + h.route));
    let positions = [];
    function dessiner() {
      const r = canvas.getBoundingClientRect(), dpr = devicePixelRatio || 1;
      canvas.width = r.width * dpr; canvas.height = r.height * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, r.width, r.height);
      const m = 16; positions = d.points.map(p => ({ p, x: m + (p.x - x0) / (x1 - x0) * (r.width - 2 * m), y: m + (p.y - y0) / (y1 - y0) * (r.height - 2 * m) }));
      for (const q of positions.filter(q => q.p.genre !== "page")) { ctx.fillStyle = jeton("--bordure-forte"); ctx.fillRect(q.x - 1, q.y - 1, 2, 2); }
      for (const q of positions.filter(q => q.p.genre === "page")) {
        ctx.beginPath(); ctx.arc(q.x, q.y, 4, 0, 2 * Math.PI); ctx.fillStyle = teinte(q.p.statut === "vision" ? null : couleurs[q.p.silo]); ctx.fill();
        ctx.lineWidth = hors.has(q.p.fiche) ? 2 : 1; ctx.strokeStyle = hors.has(q.p.fiche) ? jeton("--danger") : jeton("--surface"); ctx.stroke();
      }
    }
    dessiner(); new ResizeObserver(dessiner).observe(canvas);
    canvas.addEventListener("pointermove", e => {
      const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      let meilleur = null, dist = 64;
      for (const q of positions) { const dd = (q.x - x) ** 2 + (q.y - y) ** 2; if (dd < dist) { dist = dd; meilleur = q; } }
      if (!meilleur) { bulle.hidden = true; return; }
      bulle.replaceChildren(el("strong", null, meilleur.p.nom), el("span", null, meilleur.p.genre.replace("_", " ") + (hors.has(meilleur.p.fiche) ? " · hors de son silo sémantique" : "")));
      bulle.hidden = false; bulle.style.left = Math.min(r.width - 260, x + 12) + "px"; bulle.style.top = (y + 12) + "px";
    });
    canvas.addEventListener("pointerleave", () => { bulle.hidden = true; });
    const zone = section.querySelector("[data-hors-silo]");
    zone.append(el("h3", null, `Pages plus proches d'un autre silo que du leur : ${d.hors_silo.length}`),
      el("p", "aide", "Vecteur de la page sans le nom de son silo (titre et mots-clés seulement), comparé au centre de chaque silo. Un écart faible est un signal, pas une erreur : à juger avec le cocon."));
    if (d.hors_silo.length) {
      const t = el("table", "cerveau-table"); const tete = el("tr"); for (const h of ["Page", "Son silo", "Plus proche de", "Écart"]) tete.append(el("th", null, h)); t.append(tete);
      for (const h of d.hors_silo) { const tr = el("tr"); for (const v of [h.titre + " (" + h.route + ")", h.silo, h.plus_proche_de, h.ecart]) tr.append(el("td", null, String(v))); t.append(tr); }
      zone.append(t);
    }
  }

  function tout() {
    document.querySelectorAll("[data-cerveau-graphe]").forEach(s => graphe(s).catch(e => { s.querySelector("[data-canevas]").textContent = "Graphe indisponible : " + e.message; }));
    document.querySelectorAll("[data-cerveau-vecteurs]").forEach(s => carte(s).catch(e => { s.querySelector("[data-chargement]").textContent = "Carte indisponible : " + e.message; }));
  }
  document.addEventListener("DOMContentLoaded", tout);
  document.addEventListener("htmx:afterSettle", tout);
})();
