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

  // Le sous-bloc numéro « index » (paragraphe ou question), quand l'éditeur le désigne directement.
  function sousBlocIndex(doc, cle, index) {
    const el = bloc(doc, cle); if (!el || index == null) return null;
    if (cle === "faq") { const d = el.querySelectorAll("details")[index]; if (d) d.open = true; return d || null; }
    if (cle.startsWith("texte:")) return elementsTexte(el)[index] || null;
    return null;
  }

  function montrer(doc, win, cle, avant, index) {
    preparer(doc);
    doc.querySelectorAll("[data-lbt-actif]").forEach(x => x.removeAttribute("data-lbt-actif"));
    doc.querySelectorAll(".lbt-ici").forEach(x => x.classList.remove("lbt-ici"));
    const el = bloc(doc, cle); if (!el) return "absent";
    el.setAttribute("data-lbt-actif", "1");
    const sb = index != null ? sousBlocIndex(doc, cle, index) : sousBloc(doc, cle, avant); if (sb) sb.classList.add("lbt-ici");
    const cible = sb || el;
    win.scrollTo({ top: cible.getBoundingClientRect().top + win.scrollY - win.innerHeight / 4, behavior: "smooth" });
    return "ok";
  }

  function rendre(doc, cle, v) {
    preparer(doc);
    const el = bloc(doc, cle); if (!el) return "absent";
    // Un bloc encore « à rédiger » prend l'allure d'un vrai texte dès qu'on écrit.
    [el, ...el.querySelectorAll("[data-a-rediger]")].forEach(x => { x.classList.remove("m-a-rediger", "acc-a-rediger"); x.removeAttribute("data-a-rediger"); });
    if (cle === "h1") {
      if (el.classList.contains("acc-seuil-h1")) { el.textContent = v; return "ok"; }  // accueil : le titre tel quel
      const m = v.trim().split(/\s+/), der = m.pop() || ""; el.innerHTML = (m.length ? esc(m.join(" ")) + " " : "") + "<i>" + esc(der) + "</i>"; return "ok";
    }
    if (cle === "chapo") { el.textContent = v; return "ok"; }
    if (cle === "faq") {
      const qr = [...v.matchAll(/^Q\s*:\s*(.+)\n\s*R\s*:\s*(.+)$/gm)];
      let ds = [...el.querySelectorAll("details")];
      if (!ds.length && qr.length) {  // page sans question : la première remplace la mention « à rédiger »
        el.querySelectorAll(":scope > *:not([data-emplacement])").forEach(x => x.remove());
        const d = doc.createElement("details"); d.open = true; d.append(doc.createElement("summary"), doc.createElement("p")); el.prepend(d); ds = [d];
      }
      if (qr.length !== ds.length && ds.length) {  // question ajoutée ou retirée : la liste est refaite sur le modèle de la première
        const modele = ds[0];
        ds.forEach((d, i) => { if (i >= qr.length) d.remove(); });
        for (let i = ds.length; i < qr.length; i++) { const d = modele.cloneNode(true); d.open = true; el.querySelector("details:last-of-type").after(d); }
        ds = [...el.querySelectorAll("details")];
      }
      qr.forEach((m, i) => { if (ds[i]) { ds[i].querySelector("summary").textContent = m[1]; ds[i].querySelector("p").textContent = m[2]; } });
      return "ok";
    }
    if (cle.startsWith("texte:")) {
      const b = blocs(v), els = elementsTexte(el);
      if (b.length === els.length) { b.forEach((x, i) => { els[i].innerHTML = enLigne(x.t); }); return "ok"; }
      // Paragraphe ou intertitre ajouté ou retiré : le texte est réaffiché simplement (la mise en page exacte, avec ses
      // parties numérotées, revient à l'enregistrement).
      const corps = doc.createElement("div"); corps.className = "m-texte acc-texte"; let liste = null;
      for (const x of b) {
        if (x.k === "li") { if (!liste) { liste = doc.createElement("ul"); corps.append(liste); } const li = doc.createElement("li"); li.innerHTML = enLigne(x.t); liste.append(li); continue; }
        liste = null;
        const n = doc.createElement(x.k === "h" ? "h3" : "p"); if (x.k === "h") n.className = "m-partie-titre"; n.innerHTML = enLigne(x.t); corps.append(n);
      }
      el.querySelectorAll(":scope > *:not([data-emplacement])").forEach(x => x.remove());
      el.prepend(corps);
      return "structure";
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
  // Un clic dans la page : un texte à modifier (champ et paragraphe ou question), un plateau, ou un lien vers une autre page.
  function cibleDuClic(doc, noeud) {
    if (!noeud || !noeud.closest) return null;
    const el = noeud.closest("[data-champ]");
    if (el) {
      const cle = el.getAttribute("data-champ");
      if (cle === "faq") { const d = noeud.closest("details"); return { cle, index: d ? [...el.querySelectorAll("details")].indexOf(d) : 0 }; }
      if (cle.startsWith("texte:")) {
        const els = elementsTexte(el), x = els.find(e => e === noeud || e.contains(noeud)) || els.find(e => noeud.contains && noeud.contains(e));
        return { cle, index: Math.max(0, els.indexOf(x)) };
      }
      return { cle, index: 0 };
    }
    const produit = noeud.closest("[data-produit]");
    if (produit) return { produit: produit.getAttribute("data-produit") };
    const lien = noeud.closest("a[href]");
    if (lien) return { aller: lien.href };
    return null;
  }
  function ecouterClics(doc, rappel) {
    if (!doc || doc.documentElement.dataset.lbtClics) return; doc.documentElement.dataset.lbtClics = "1";
    doc.addEventListener("click", e => {
      const c = cibleDuClic(doc, e.target); if (!c) return;
      e.preventDefault(); e.stopPropagation(); rappel(c);   // rien ne quitte l'aperçu : l'éditeur décide (modifier, ouvrir, naviguer)
    }, true);
    const st = doc.createElement("style");
    st.textContent = "[data-champ],[data-produit]{cursor:text}[data-champ] :is(p,li,h3,h4,summary):hover,[data-champ].acc-seuil-h1:hover,[data-produit]:hover{background:rgba(113,60,245,.08);border-radius:3px}[data-produit]{cursor:pointer}";
    doc.head.append(st);
  }
  // Un plateau modifié : toutes ses apparitions dans la page (cartes, fiche, galerie, collection).
  function rendreProduit(doc, id, v) {
    const prix = n => (Number.isFinite(n) ? n.toFixed(2).replace(".", ",") + " € TTC" : "");
    const resume = t => { const p = (t || "").split(". ")[0].replace(/\.$/, ""); return p ? p + "." : ""; };
    const sel = `[data-produit="${CSS.escape(id)}"][data-produit-champ], [data-produit="${CSS.escape(id)}"] [data-produit-champ]`;
    doc.querySelectorAll(sel).forEach(x => {
      const champ = x.getAttribute("data-produit-champ"), cible = x.querySelector("a") || x;
      if (champ === "nom" && v.nom != null) cible.textContent = v.nom;
      if (champ === "prix" && v.prix_ttc != null) x.textContent = prix(Number(String(v.prix_ttc).replace(",", ".")));
      if (champ === "composition" && v.composition != null) x.textContent = v.composition;
      if (champ === "resume" && v.composition != null) x.textContent = resume(v.composition);
    });
    return "ok";
  }
  function montrerProduit(doc, win, id) {
    preparer(doc);
    doc.querySelectorAll("[data-lbt-actif]").forEach(x => x.removeAttribute("data-lbt-actif"));
    const el = doc.querySelector(`[data-produit="${CSS.escape(id)}"]`); if (!el) return "absent";
    el.setAttribute("data-lbt-actif", "1");
    win.scrollTo({ top: el.getBoundingClientRect().top + win.scrollY - win.innerHeight / 4, behavior: "smooth" });
    return "ok";
  }

  window.LBTPont = { preparer, montrer, rendre, debutsBlocs, ecouterClics, rendreProduit, montrerProduit };

  // Relais dans le cadre isolé de l'accueil : consignes du portail seulement, réponse à la même fenêtre.
  if (window.LBT_PARENT && window.parent !== window) {
    addEventListener("message", e => {
      if (e.origin !== window.LBT_PARENT || e.source !== window.parent) return;
      const d = e.data || {}; let etat = "absent";
      if (d.type === "ping") { if (document.readyState === "complete") pret(); return; }  // l'éditeur a démarré après notre « prêt » : on le redonne
      if (d.type === "montrer") etat = montrer(document, window, String(d.cle || ""), d.avant == null ? null : String(d.avant), Number.isInteger(d.index) ? d.index : null);
      else if (d.type === "rendre") etat = rendre(document, String(d.cle || ""), String(d.valeur || ""));
      else if (d.type === "produit") etat = rendreProduit(document, String(d.id || ""), d.valeurs || {});
      else if (d.type === "montrerProduit") etat = montrerProduit(document, window, String(d.id || ""));
      window.parent.postMessage({ lbt: true, type: d.type, cle: d.cle, etat }, window.LBT_PARENT);
    });
    ecouterClics(document, c => window.parent.postMessage({ lbt: true, type: "clic", cle: c.cle, index: c.index, produit: c.produit, aller: c.aller }, window.LBT_PARENT));
    const pret = () => window.parent.postMessage({ lbt: true, type: "pret" }, window.LBT_PARENT);
    if (document.readyState === "complete") pret(); else addEventListener("load", pret);
  }
})();
