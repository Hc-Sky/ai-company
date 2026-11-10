/* Cerveau SEO : réseau façon Obsidian (force-graph, MIT) et carte des vecteurs (t-SNE calculée par le serveur).
   Tout texte venu des données passe par textContent. */
(() => {
  "use strict";
  const SERIES = { clair: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"], sombre: ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"] };
  const sombre = () => matchMedia("(prefers-color-scheme: dark)").matches;
  const jeton = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const teinte = i => i == null ? jeton("--texte-pale") : (sombre() ? SERIES.sombre : SERIES.clair)[i];
  const el = (nom, classe, texte) => { const n = document.createElement(nom); if (classe) n.className = classe; if (texte != null) n.textContent = texte; return n; };
  const nombre = v => v == null ? "—" : Number(v).toLocaleString("fr-FR");
  const alpha = (hex, a) => { const h = hex.replace("#", ""); if (h.length !== 6) return hex; return `rgba(${parseInt(h.slice(0, 2), 16)},${parseInt(h.slice(2, 4), 16)},${parseInt(h.slice(4, 6), 16)},${a})`; };

  function legende(hote, entrees) {
    hote.replaceChildren();
    for (const e of entrees) { const s = el("span"); const i = el("i"); i.style.background = teinte(e.couleur); s.append(i, document.createTextNode(e.nom)); hote.append(s); }
  }

  async function fiche(panneau, route, fermer) {
    const f = await (await fetch("/cerveau/page.json?route=" + encodeURIComponent(route))).json();
    panneau.replaceChildren(); panneau.hidden = false;
    const p = f.page, bouton = el("button", "carte-bouton", "×"); bouton.type = "button"; bouton.setAttribute("aria-label", "Fermer"); bouton.onclick = () => { panneau.hidden = true; fermer && fermer(); };
    panneau.append(bouton, el("h3", null, p.titre || p.route), el("p", "meta", p.route + " · " + (p.statut === "vision" ? "vision long terme" : "à construire") + (f.gabarit ? " · " + f.gabarit : "")));
    if (p.h1) panneau.append(el("p", null, "H1 : " + p.h1));
    const ul = el("ul"); for (const m of f.mots_cles) ul.append(el("li", null, `${m.texte} — ${m.emplacement}${m.statut === "remplace" ? " (remplacé)" : ""} · ${nombre(m.volume)}`));
    if (f.mots_cles.length) panneau.append(el("p", "meta", "Mots-clés"), ul);
    panneau.append(el("p", "meta", `${f.liens_entrants} liens entrants · ${f.liens_sortants} sortants · ${f.enfants.length} sous-pages`));
    if (f.site_actuel.length) panneau.append(el("p", "meta", "Existe sur le site actuel : " + f.site_actuel.map(s => s.url).join(", ")));
  }

  /* Réseau façon Obsidian ------------------------------------------------------------------------------------------ */
  async function reseau(section) {
    if (section.dataset.pret) return; section.dataset.pret = "1";
    const donnees = await (await fetch("/cerveau/graphe.json")).json();
    const canevas = section.querySelector("[data-canevas]"), panneau = section.querySelector("[data-panneau]");
    const silos = Object.fromEntries(donnees.legende.map(l => [l.id, l]));
    legende(section.querySelector("[data-legende]"), [...donnees.legende, { nom: "Vision / sans silo", couleur: null }]);
    const couches = { contenu: true, parent: true, mot_cle: false, vision: true, alertes: false };
    const voisins = new Map(); for (const l of donnees.liens) for (const [a, b] of [[l.source, l.target], [l.target, l.source]]) { if (!voisins.has(a)) voisins.set(a, new Set()); voisins.get(a).add(b); }
    let survol = null, choisi = null;
    const actif = () => survol || choisi;
    const proche = n => !actif() || n.id === actif() || (voisins.get(actif()) || new Set()).has(n.id);
    const visible = n => (n.genre === "mot_cle" ? couches.mot_cle : true) && (couches.vision || n.statut !== "vision") && (!couches.alertes || (n.alertes && n.alertes.length));
    const extremite = x => typeof x === "object" ? x : { genre: "page" };
    const rayon = n => n.genre === "mot_cle" ? 2 : 3 + Math.sqrt(n.volume || 30) / 9 + (n.type === "pillar" ? 3 : 0);
    const g = new ForceGraph(canevas)
      .graphData({ nodes: donnees.noeuds.map(n => ({ ...n })), links: donnees.liens.map(l => ({ ...l })) })
      .nodeId("id").backgroundColor("rgba(0,0,0,0)").nodeRelSize(1).nodeVal(n => rayon(n) ** 2)
      // Le survol et la sélection changent le dessin sans toucher aux données : sans cela, le graphe cesse de redessiner
      // dès que la mise en page se fige, et le survol semble « s'arrêter » au bout de quelques secondes.
      .autoPauseRedraw(false)
      .nodeVisibility(visible)
      .linkVisibility(l => couches[l.genre] && visible(extremite(l.source)) && visible(extremite(l.target)))
      .linkColor(l => { const a = actif(); if (a && (l.source.id === a || l.target.id === a)) return jeton("--accent"); return alpha(jeton("--texte-pale").startsWith("#") ? jeton("--texte-pale") : "#a8a29e", a ? 0.08 : (l.genre === "parent" ? 0.45 : 0.18)); })
      .linkWidth(l => actif() && (l.source.id === actif() || l.target.id === actif()) ? 1.4 : (l.genre === "parent" ? 0.9 : 0.4))
      .nodeCanvasObject((n, ctx, echelle) => {
        const r = rayon(n), proche_ = proche(n), couleur = n.genre === "mot_cle" ? jeton("--texte-pale") : teinte(n.couleur);
        ctx.globalAlpha = proche_ ? 1 : 0.12;
        ctx.beginPath(); ctx.arc(n.x, n.y, r, 0, 2 * Math.PI); ctx.fillStyle = couleur; ctx.fill();
        if (n.alertes && n.alertes.length) { ctx.lineWidth = 1.5 / echelle; ctx.strokeStyle = jeton("--danger"); ctx.stroke(); }
        const montrer = n.id === actif() || (actif() && proche_) || (n.genre === "page" && (echelle > 2.6 || (n.type === "pillar" && echelle > 0.9) || n.type === "home"));
        if (montrer && n.genre !== "mot_cle" || (n.genre === "mot_cle" && actif() && proche_)) {
          ctx.font = `${(n.id === actif() ? 12 : 10) / echelle}px system-ui, sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "top";
          ctx.lineWidth = 3 / echelle; ctx.strokeStyle = jeton("--surface-douce"); ctx.strokeText(n.nom, n.x, n.y + r + 2 / echelle);
          ctx.fillStyle = jeton("--texte"); ctx.fillText(n.nom, n.x, n.y + r + 2 / echelle);
        }
        ctx.globalAlpha = 1;
      })
      .nodePointerAreaPaint((n, couleur, ctx) => { ctx.beginPath(); ctx.arc(n.x, n.y, rayon(n) + 2, 0, 2 * Math.PI); ctx.fillStyle = couleur; ctx.fill(); })
      .onRenderFramePost((ctx, echelle) => {
        // Le nom de chaque silo, au centre de sa grappe, tant qu'on regarde l'ensemble.
        if (echelle > 1.6 || actif()) return;
        const centres = {};
        for (const n of g.graphData().nodes) if (n.genre === "page" && n.silo && silos[n.silo] && n.statut !== "vision") { const c = centres[n.silo] ||= { x: 0, y: 0, k: 0 }; c.x += n.x; c.y += n.y; c.k++; }
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        for (const [id, c] of Object.entries(centres)) {
          ctx.font = `600 ${15 / echelle}px system-ui, sans-serif`; ctx.lineWidth = 4 / echelle; ctx.strokeStyle = jeton("--surface-douce");
          ctx.strokeText(silos[id].nom, c.x / c.k, c.y / c.k); ctx.fillStyle = teinte(silos[id].couleur); ctx.fillText(silos[id].nom, c.x / c.k, c.y / c.k);
        }
      })
      .onNodeHover(n => { survol = n ? n.id : null; canevas.style.cursor = n ? "pointer" : ""; })
      .onNodeClick(n => { choisi = n.id; g.centerAt(n.x, n.y, 400); if (n.genre === "page") fiche(panneau, n.id, () => { choisi = null; }); })
      .onBackgroundClick(() => { choisi = null; panneau.hidden = true; })
      .warmupTicks(300).cooldownTicks(120).onEngineStop(() => { if (!section.dataset.cadre) { section.dataset.cadre = "1"; g.zoomToFit(400, 40); } });
    g.d3Force("charge").strength(-55);
    g.d3Force("link").distance(l => l.genre === "parent" ? 22 : l.genre === "mot_cle" ? 12 : 70).strength(l => l.genre === "parent" ? 0.9 : l.genre === "mot_cle" ? 0.4 : 0.02);
    setTimeout(() => { if (!section.dataset.cadre) { section.dataset.cadre = "1"; g.zoomToFit(400, 40); } }, 2500);
    new ResizeObserver(() => g.width(canevas.clientWidth).height(canevas.clientHeight)).observe(canevas);
    section.querySelectorAll("[data-couche]").forEach(c => c.addEventListener("change", () => { couches[c.dataset.couche] = c.checked; g.nodeVisibility(g.nodeVisibility()); g.linkVisibility(g.linkVisibility()); }));
    section.querySelector("[data-recherche]").addEventListener("change", e => {
      const q = e.target.value.trim().toLowerCase(); if (!q) return;
      const n = g.graphData().nodes.find(x => x.genre === "page" && ((x.nom || "").toLowerCase().includes(q) || x.id.includes(q)));
      if (n) { choisi = n.id; g.centerAt(n.x, n.y, 600); g.zoom(3.5, 600); fiche(panneau, n.id, () => { choisi = null; }); }
    });
  }

  /* Carte des vecteurs --------------------------------------------------------------------------------------------- */
  async function carte(section) {
    if (section.dataset.pret) return; section.dataset.pret = "1";
    const attente = section.querySelector("[data-chargement]");
    const [d, graphe] = await Promise.all([fetch("/cerveau/vecteurs.json").then(r => r.json()), fetch("/cerveau/graphe.json").then(r => r.json())]);
    if (d.erreur) { attente.textContent = d.erreur; return; }
    attente.textContent = `${d.points.length} fiches placées selon leur sens (${d.projection}, modèle ${d.modele}) : deux fiches proches parlent de la même chose. Molette : zoom · glisser : déplacer · clic sur une page : sa fiche.`;
    const canvas = section.querySelector("[data-carte]"), bulle = section.querySelector("[data-bulle]"), panneau = section.querySelector("[data-panneau]"), ctx = canvas.getContext("2d");
    const silos = Object.fromEntries(graphe.legende.map(l => [l.id, l]));
    legende(section.querySelector("[data-legende]"), [...graphe.legende, { nom: "Vision, sans silo, autres fiches", couleur: null }]);
    const hors = new Set(d.hors_silo.map(h => "page:" + h.route));
    const genres = { page: true, mot_cle: false, page_concurrente: false, regle: false, gabarit: false };
    let seulementHors = false, survol = null;
    let vue = null;
    // Pages seules : leur propre projection ; dès qu'une autre couche s'affiche, la projection commune à toutes les fiches.
    const pagesSeules = () => Object.entries(genres).every(([g, v]) => g === "page" || !v);
    const coord = p => pagesSeules() && p.px != null ? { x: p.px, y: p.py } : { x: p.x, y: p.y };
    const visibles = () => d.points.filter(p => genres[p.genre] && (!seulementHors || hors.has(p.fiche)));
    const couleur = p => p.genre === "page" && p.statut === "a_construire" && silos[p.silo] ? teinte(silos[p.silo].couleur) : jeton("--texte-pale");
    function ajuster() {
      // Cadrage sur les points visibles, sans les 2 % les plus excentrés (un groupe isolé ne doit pas écraser les autres).
      const pts = visibles().map(coord), tri = v => v.slice().sort((a, b) => a - b), q = (v, f) => v[Math.min(v.length - 1, Math.max(0, Math.round(f * (v.length - 1))))];
      const xs = tri(pts.map(c => c.x)), ys = tri(pts.map(c => c.y)), x0 = q(xs, 0.02), x1 = q(xs, 0.98), y0 = q(ys, 0.02), y1 = q(ys, 0.98);
      const r = canvas.getBoundingClientRect(), m = 60, k = Math.min((r.width - 2 * m) / Math.max(x1 - x0, 1e-6), (r.height - 2 * m) / Math.max(y1 - y0, 1e-6));
      vue = { k, x: r.width / 2 - k * (x0 + x1) / 2, y: r.height / 2 - k * (y0 + y1) / 2 }; vue.depart = k;
    }
    const ecran = p => { const c = coord(p); return [vue.x + c.x * vue.k, vue.y + c.y * vue.k]; };
    // Les étiquettes ne se chevauchent pas : une étiquette qui toucherait une autre déjà posée n'est pas écrite.
    let poses = [];
    function etiquette(texte, x, y, police, couleur, priorite) {
      ctx.font = police; const l = ctx.measureText(texte).width, h = parseInt(police.match(/(\d+)px/)[1], 10), boite = [x - l / 2 - 2, y - 2, x + l / 2 + 2, y + h + 2];
      if (!priorite && poses.some(b => boite[0] < b[2] && boite[2] > b[0] && boite[1] < b[3] && boite[3] > b[1])) return;
      poses.push(boite); ctx.textAlign = "center"; ctx.textBaseline = "top"; ctx.lineWidth = 4; ctx.strokeStyle = jeton("--surface-douce"); ctx.strokeText(texte, x, y); ctx.fillStyle = couleur; ctx.fillText(texte, x, y);
    }
    function dessiner() {
      const r = canvas.getBoundingClientRect(), dpr = devicePixelRatio || 1;
      if (canvas.width !== Math.round(r.width * dpr)) { canvas.width = r.width * dpr; canvas.height = r.height * dpr; }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, r.width, r.height); poses = [];
      const pts = visibles(), proche = vue.k > 1.8 * vue.depart;
      // Halo de chaque silo : on voit d'un coup d'œil où vit chaque thème.
      for (const p of pts) if (p.genre === "page" && p.statut === "a_construire" && silos[p.silo]) {
        const [x, y] = ecran(p), g = ctx.createRadialGradient(x, y, 0, x, y, 34); g.addColorStop(0, alpha(couleur(p), 0.16)); g.addColorStop(1, alpha(couleur(p), 0));
        ctx.fillStyle = g; ctx.fillRect(x - 34, y - 34, 68, 68);
      }
      for (const p of pts) {
        const [x, y] = ecran(p), page = p.genre === "page", r0 = page ? (p.type === "pillar" ? 7 : 4.5) : 2.5;
        ctx.globalAlpha = survol && survol !== p ? 0.55 : 1;
        ctx.beginPath(); ctx.arc(x, y, r0, 0, 2 * Math.PI); ctx.fillStyle = couleur(p); ctx.fill();
        ctx.lineWidth = hors.has(p.fiche) ? 2.5 : 1; ctx.strokeStyle = hors.has(p.fiche) ? jeton("--texte") : jeton("--surface"); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      // Étiquettes, par ordre d'importance : la page survolée, les noms de silos (vue d'ensemble), puis les pages si l'on zoome.
      if (survol) { const [x, y] = ecran(survol); etiquette(survol.nom, x, y + 9, "600 13px system-ui, sans-serif", jeton("--texte"), true); }
      // Le nom du silo au centre de ses pages.
      const centres = {};
      for (const p of pts) if (p.genre === "page" && p.statut === "a_construire" && silos[p.silo]) { const c = centres[p.silo] ||= { x: 0, y: 0, k: 0 }, k = coord(p); c.x += k.x; c.y += k.y; c.k++; }
      if (!proche) for (const [id, c] of Object.entries(centres)) {
        const x = vue.x + c.x / c.k * vue.k, y = vue.y + c.y / c.k * vue.k; etiquette(silos[id].nom, x, y - 8, "700 15px system-ui, sans-serif", teinte(silos[id].couleur));
      }
      for (const p of pts) if (p.genre === "page" && (proche || (seulementHors && hors.has(p.fiche)))) { const [x, y] = ecran(p); etiquette(p.nom, x, y + 7, "11px system-ui, sans-serif", jeton("--texte")); }
    }
    ajuster(); dessiner();
    new ResizeObserver(() => { ajuster(); dessiner(); }).observe(canvas);
    const position = e => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    function plusProche(x, y) {
      let meilleur = null, dist = 100;
      for (const p of visibles()) { const [px, py] = ecran(p), dd = (px - x) ** 2 + (py - y) ** 2; if (dd < dist) { dist = dd; meilleur = p; } }
      return meilleur;
    }
    let glisse = null;
    canvas.addEventListener("pointerdown", e => { glisse = { ...vue, depart: position(e), bouge: false }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", e => {
      const [x, y] = position(e);
      if (glisse) { const dx = x - glisse.depart[0], dy = y - glisse.depart[1]; if (Math.abs(dx) + Math.abs(dy) > 3) glisse.bouge = true; vue.x = glisse.x + dx; vue.y = glisse.y + dy; dessiner(); return; }
      survol = plusProche(x, y); canvas.style.cursor = survol && survol.genre === "page" ? "pointer" : "grab"; dessiner();
      if (!survol) { bulle.hidden = true; return; }
      const etiquette = { page: "page", mot_cle: "mot-clé", page_concurrente: "page concurrente", regle: "règle", gabarit: "gabarit" }[survol.genre] || survol.genre;
      const h = d.hors_silo.find(h => "page:" + h.route === survol.fiche);
      bulle.replaceChildren(el("strong", null, survol.nom), el("span", null, etiquette + (survol.route ? " · " + survol.route : "")));
      if (h) bulle.append(el("span", "alerte", `Plus proche de « ${h.plus_proche_de} » que de « ${h.silo} »`));
      bulle.hidden = false; const r = canvas.getBoundingClientRect(); bulle.style.left = Math.min(r.width - 270, x + 14) + "px"; bulle.style.top = (y + 14) + "px";
    });
    canvas.addEventListener("pointerup", e => {
      const bouge = glisse && glisse.bouge; glisse = null; if (bouge) return;
      const [x, y] = position(e), p = plusProche(x, y); if (p && p.route) fiche(panneau, p.route);
    });
    canvas.addEventListener("pointerleave", () => { bulle.hidden = true; survol = null; dessiner(); });
    canvas.addEventListener("wheel", e => { e.preventDefault(); const [x, y] = position(e), f = Math.exp(-Math.max(-100, Math.min(100, e.deltaY)) * 0.003); vue.x = x - (x - vue.x) * f; vue.y = y - (y - vue.y) * f; vue.k *= f; dessiner(); }, { passive: false });
    section.querySelectorAll("[data-zoom]").forEach(b => b.addEventListener("click", () => {
      const f = Number(b.dataset.zoom); if (!f) { ajuster(); dessiner(); return; }
      const r = canvas.getBoundingClientRect(), x = r.width / 2, y = r.height / 2; vue.x = x - (x - vue.x) * f; vue.y = y - (y - vue.y) * f; vue.k *= f; dessiner();
    }));
    section.querySelectorAll("[data-genre]").forEach(c => c.addEventListener("change", () => { genres[c.dataset.genre] = c.checked; if (c.dataset.genre === "regle") genres.gabarit = c.checked; ajuster(); dessiner(); }));
    section.querySelector("[data-hors]").addEventListener("change", e => { seulementHors = e.target.checked; dessiner(); });
    const zone = section.querySelector("[data-hors-silo]");
    zone.append(el("h3", null, `Pages plus proches d'un autre silo que du leur : ${d.hors_silo.length}`),
      el("p", "aide", "Cerclées sur la carte. Mesure faite sur le sens de la page (titre et mots-clés, sans le nom du silo), comparé au centre de chaque silo. Un faible écart est un signal à juger avec le cocon, pas une erreur."));
    if (d.hors_silo.length) {
      const t = el("table", "cerveau-table"); const tete = el("tr"); for (const h of ["Page", "Son silo", "Plus proche de", "Écart"]) tete.append(el("th", null, h)); t.append(tete);
      for (const h of d.hors_silo) { const tr = el("tr"); for (const v of [h.titre + " (" + h.route + ")", h.silo, h.plus_proche_de, h.ecart]) tr.append(el("td", null, String(v))); t.append(tr); }
      zone.append(t);
    }
  }

  // Plein écran : la section entière (filtres, vue, légende) ; Échap ou le même bouton pour sortir.
  function pleinEcran(section) {
    const bouton = section.querySelector("[data-plein-ecran]");
    if (!bouton || bouton.dataset.pret) return; bouton.dataset.pret = "1";
    const maj = () => { const actif = document.fullscreenElement === section || section.classList.contains("plein-ecran");
      bouton.textContent = actif ? "↙" : "⛶"; bouton.setAttribute("aria-label", actif ? "Quitter le plein écran" : "Plein écran"); bouton.title = bouton.getAttribute("aria-label"); };
    bouton.addEventListener("click", () => {
      if (section.requestFullscreen && document.fullscreenEnabled) {
        if (document.fullscreenElement === section) document.exitFullscreen(); else section.requestFullscreen();
      } else { section.classList.toggle("plein-ecran"); document.body.classList.toggle("carte-plein-ecran", section.classList.contains("plein-ecran")); maj(); }
    });
    document.addEventListener("fullscreenchange", maj);
    section.addEventListener("keydown", e => { if (e.key === "Escape" && section.classList.contains("plein-ecran")) { section.classList.remove("plein-ecran"); document.body.classList.remove("carte-plein-ecran"); maj(); } });
  }

  function tout() {
    document.querySelectorAll("[data-cerveau-graphe], [data-cerveau-vecteurs]").forEach(pleinEcran);
    document.querySelectorAll("[data-cerveau-graphe]").forEach(s => reseau(s).catch(e => { s.querySelector("[data-canevas]").textContent = "Réseau indisponible : " + e.message; }));
    document.querySelectorAll("[data-cerveau-vecteurs]").forEach(s => carte(s).catch(e => { s.querySelector("[data-chargement]").textContent = "Carte indisponible : " + e.message; }));
    // Évaluation de Nina : la question visée par l'adresse (#q-A1, retour après un verdict) s'ouvre d'elle-même.
    const visee = (location.hash.startsWith("#q-") || location.hash.startsWith("#p-")) && document.getElementById(location.hash.slice(1));
    if (visee && visee.tagName === "DETAILS") { visee.open = true; visee.scrollIntoView({ block: "start" }); }
  }
  // Rédaction : longueur de chaque champ, comparée aux bornes du cahier des charges.
  function compter(c) {
    const champ = document.getElementById(c.dataset.compteurDe); if (!champ) return;
    const n = champ.value.trim().length, min = +c.dataset.min, max = +c.dataset.max;
    c.textContent = `${n} car. · ${min > 1 ? min + " à " : ""}${max}`; c.classList.toggle("hors-borne", n < min || n > max);
  }
  document.addEventListener("input", e => { if (e.target.id) document.querySelectorAll(`[data-compteur-de="${CSS.escape(e.target.id)}"]`).forEach(compter); });
  const compteurs = () => document.querySelectorAll("[data-compteur-de]").forEach(compter);
  document.addEventListener("DOMContentLoaded", compteurs);
  document.addEventListener("htmx:afterSettle", compteurs);
  document.addEventListener("DOMContentLoaded", tout);
  document.addEventListener("htmx:afterSettle", tout);
})();
