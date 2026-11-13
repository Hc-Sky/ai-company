/* Aperçu de l'éditeur du site : montrer le bloc d'un champ (data-champ) et y afficher la saisie en direct.
   Le même code sert à deux endroits :
   - dans le portail, sur le document d'un cadre lisible (pages ordinaires, sans script) ;
   - dans le cadre isolé de l'accueil (origine opaque, script du site actif), où il reçoit les consignes par messages du
     portail seulement (origine et fenêtre vérifiées) et répond l'état (« ok », « absent », « structure »).
   Tout texte saisi passe par textContent ou par un échappement avant d'entrer dans la page. */
(() => {
  "use strict";
  const STYLE = "[data-lbt-actif]{outline:3px solid #713cf5;outline-offset:6px;border-radius:4px}.lbt-ici{background:#ede6ff;box-shadow:0 0 0 4px #ede6ff;border-radius:3px}";
  const esc = t => t.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const enLigne = t => esc(t).replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, '<a href="#">$1</a>').replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  // Markdown du formulaire → suite de blocs, dans l'ordre où la page les affiche (intertitres, paragraphes, éléments de liste).
  const blocs = md => {
    const liste = [];
    for (const brut of md.split(/\n\s*\n/)) {
      const lignes = brut.split("\n").map(l => l.trim()).filter(Boolean); let para = [];
      const vider = () => { if (para.length) liste.push({ k: "p", t: para.join(" ") }); para = []; };
      for (const l of lignes) {
        if (l.startsWith("## ")) { vider(); liste.push({ k: "h", t: l.slice(3) }); }
        else if (/^[-*] /.test(l)) { vider(); liste.push({ k: "li", t: l.slice(2) }); }
        else para.push(l);
      }
      vider();
    }
    return liste;
  };
  const elementsTexte = el => [...el.querySelectorAll("p, h3, h4, li")].filter(x => !x.closest(".m-plan, [data-emplacement]") && !x.querySelector("p, li"));
  const bloc = (doc, cle) => doc.querySelector(`[data-champ="${CSS.escape(cle)}"]`);

  function preparer(doc) {
    if (!doc || !doc.head || doc.querySelector("style[data-lbt-pont]")) return;
    const st = doc.createElement("style"); st.dataset.lbtPont = "1"; st.textContent = STYLE; doc.head.append(st);
    doc.querySelectorAll("details").forEach(x => { if (!x.closest("header, nav")) x.open = true; });
  }

  // Le sous-bloc sous le curseur : la question (questions fréquentes) ou le paragraphe (texte long).
  function sousBloc(doc, cle, avant) {
    const el = bloc(doc, cle); if (!el || avant == null) return null;
    if (cle === "faq") { const n = (avant.match(/^Q\s*:/gm) || []).length - 1, d = el.querySelectorAll("details")[Math.max(0, n)]; if (d) d.open = true; return d || null; }
    if (cle.startsWith("texte:")) { const i = blocs(avant + "x").length - 1; return elementsTexte(el)[Math.max(0, i)] || null; }
    return null;
  }

  function montrer(doc, win, cle, avant) {
    preparer(doc);
    doc.querySelectorAll("[data-lbt-actif]").forEach(x => x.removeAttribute("data-lbt-actif"));
    doc.querySelectorAll(".lbt-ici").forEach(x => x.classList.remove("lbt-ici"));
    const el = bloc(doc, cle); if (!el) return "absent";
    el.setAttribute("data-lbt-actif", "1");
    const sb = sousBloc(doc, cle, avant); if (sb) sb.classList.add("lbt-ici");
    const cible = sb || el;
    win.scrollTo({ top: cible.getBoundingClientRect().top + win.scrollY - win.innerHeight / 4, behavior: "smooth" });
    return "ok";
  }

  function rendre(doc, cle, v) {
    preparer(doc);
    const el = bloc(doc, cle); if (!el) return "absent";
    if (cle === "h1") {
      if (el.classList.contains("acc-seuil-h1")) { el.textContent = v; return "ok"; }  // accueil : le titre tel quel
      const m = v.trim().split(/\s+/), der = m.pop() || ""; el.innerHTML = (m.length ? esc(m.join(" ")) + " " : "") + "<i>" + esc(der) + "</i>"; return "ok";
    }
    if (cle === "chapo") { el.textContent = v; return "ok"; }
    if (cle === "faq") {
      const qr = [...v.matchAll(/^Q\s*:\s*(.+)\n\s*R\s*:\s*(.+)$/gm)], ds = el.querySelectorAll("details");
      qr.forEach((m, i) => { if (ds[i]) { ds[i].querySelector("summary").textContent = m[1]; ds[i].querySelector("p").textContent = m[2]; } });
      return qr.length === ds.length ? "ok" : "structure";
    }
    if (cle.startsWith("texte:")) {
      const b = blocs(v), els = elementsTexte(el);
      if (b.length !== els.length) return "structure";
      b.forEach((x, i) => { els[i].innerHTML = enLigne(x.t); });
      return "ok";
    }
    return "absent";
  }

  // Début de chaque bloc (intertitre, paragraphe, élément de liste) dans le texte du formulaire, pour y poser le curseur.
  const debutsBlocs = md => {
    const debuts = []; let pos = 0, dansPara = false;
    for (const ligne of md.split("\n")) {
      const t = ligne.trim(), ici = pos + ligne.indexOf(t);
      if (!t) dansPara = false;
      else if (t.startsWith("## ") || /^[-*] /.test(t)) { debuts.push(ici); dansPara = false; }
      else if (!dansPara) { debuts.push(ici); dansPara = true; }
      pos += ligne.length + 1;
    }
    return debuts;
  };
  // Un clic dans la page : quel champ, et quel paragraphe ou quelle question (indice), pour y mener l'éditeur.
  function cibleDuClic(doc, noeud) {
    const el = noeud && noeud.closest ? noeud.closest("[data-champ]") : null; if (!el) return null;
    const cle = el.getAttribute("data-champ");
    if (cle === "faq") { const d = noeud.closest("details"); return { cle, index: d ? [...el.querySelectorAll("details")].indexOf(d) : 0 }; }
    if (cle.startsWith("texte:")) {
      const els = elementsTexte(el), x = els.find(e => e === noeud || e.contains(noeud)) || els.find(e => noeud.contains && noeud.contains(e));
      return { cle, index: Math.max(0, els.indexOf(x)) };
    }
    return { cle, index: 0 };
  }
  function ecouterClics(doc, rappel) {
    if (!doc || doc.documentElement.dataset.lbtClics) return; doc.documentElement.dataset.lbtClics = "1";
    doc.addEventListener("click", e => {
      const c = cibleDuClic(doc, e.target); if (!c) return;
      e.preventDefault(); e.stopPropagation(); rappel(c);   // un lien du texte ne quitte pas l'aperçu : il mène au champ
    }, true);
    const st = doc.createElement("style"); st.textContent = "[data-champ]{cursor:text}[data-champ] :is(p,li,h3,h4,summary):hover{background:rgba(113,60,245,.08);border-radius:3px}";
    doc.head.append(st);
  }

  window.LBTPont = { preparer, montrer, rendre, debutsBlocs, ecouterClics };

  // Relais dans le cadre isolé de l'accueil : consignes du portail seulement, réponse à la même fenêtre.
  if (window.LBT_PARENT && window.parent !== window) {
    addEventListener("message", e => {
      if (e.origin !== window.LBT_PARENT || e.source !== window.parent) return;
      const d = e.data || {}; let etat = "absent";
      if (d.type === "montrer") etat = montrer(document, window, String(d.cle || ""), d.avant == null ? null : String(d.avant));
      else if (d.type === "rendre") etat = rendre(document, String(d.cle || ""), String(d.valeur || ""));
      window.parent.postMessage({ lbt: true, type: d.type, cle: d.cle, etat }, window.LBT_PARENT);
    });
    ecouterClics(document, c => window.parent.postMessage({ lbt: true, type: "clic", cle: c.cle, index: c.index }, window.LBT_PARENT));
    const pret = () => window.parent.postMessage({ lbt: true, type: "pret" }, window.LBT_PARENT);
    if (document.readyState === "complete") pret(); else addEventListener("load", pret);
  }
})();
