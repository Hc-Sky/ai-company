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
      form.addEventListener("input", e => { if ((e.target.name || "").startsWith("_")) return; modifie = true; if (note) note.hidden = false; });
      form.addEventListener("submit", () => { modifie = false; });
      window.addEventListener("beforeunload", e => { if (modifie) { e.preventDefault(); e.returnValue = ""; } });
    }
  }
  /* Comparaison avant / après : la liste des changements pilote les deux cadres de la vraie page (à l'échelle, défilement
     calé) ; chaque changement est repéré à sa place, retrait barré à gauche, ajout surligné ou place encadrée à droite. */
  function comparer() {
    const barre = document.querySelector("[data-comparer]"); if (!barre || barre.dataset.branche) return; barre.dataset.branche = "1";
    const liste = JSON.parse(barre.dataset.changements || "[]"), cadres = [...document.querySelectorAll("[data-cadre]")];
    let largeur = 1280, prets = 0, calage = false;
    const marques = { avant: {}, apres: {} };
    const echelle = () => cadres.forEach(f => {
      const zone = f.parentElement, k = Math.min(1, zone.clientWidth / largeur);
      f.style.width = largeur + "px"; f.style.height = (zone.clientHeight / k) + "px"; f.style.transform = `scale(${k})`;
      f.style.left = Math.max(0, (zone.clientWidth - largeur * k) / 2) + "px";
    });
    const STYLE = ".lbt-retire{background:#fde2e4;color:#8f1d2c;text-decoration:line-through;border-radius:3px;box-shadow:0 0 0 2px #fde2e4}.lbt-ajout{background:#d9f5e3;color:#0f5b2c;border-radius:3px;box-shadow:0 0 0 2px #d9f5e3}.lbt-repere{background:none;color:inherit;outline:2px dashed #1b9e5a;outline-offset:3px;border-radius:3px}.lbt-flash{animation:lbt-flash 1.4s ease-out 2}@keyframes lbt-flash{0%{box-shadow:0 0 0 8px rgba(113,60,245,.55)}100%{box-shadow:0 0 0 2px rgba(113,60,245,0)}}";
    const marquer = (doc, cible, classe) => {
      if (!doc || !doc.body || !cible) return null;
      if (!doc.querySelector("style[data-lbt]")) { const st = doc.createElement("style"); st.dataset.lbt = "1"; st.textContent = STYLE; doc.head.append(st); }
      const norm = t => t.replace(/\s+/g, " "), noeuds = [], marcheur = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT);
      while (marcheur.nextNode()) { const n = marcheur.currentNode; if (!n.parentElement.closest("script,style,mark,header,nav")) noeuds.push(n); }
      let plat = ""; const bornes = [];
      for (const n of noeuds) { bornes.push([plat.length, n]); plat += norm(n.nodeValue); }
      const depart = plat.indexOf(cible.c); if (depart < 0) return null;
      const debut = depart + cible.c.indexOf(cible.t), fin = debut + cible.t.length;
      const ou = pos => { let k = bornes.length - 1; while (k > 0 && bornes[k][0] > pos) k--; return [bornes[k][1], pos - bornes[k][0]]; };
      const [n1, o1] = ou(debut), [n2, o2] = ou(fin - 1);
      if (n1 !== n2 || norm(n1.nodeValue) !== n1.nodeValue) return null;
      const r = doc.createRange(); r.setStart(n1, o1); r.setEnd(n2, o2 + 1);
      const m = doc.createElement("mark"); m.className = classe; r.surroundContents(m); return m;
    };
    const centrer = (win, m) => win.scrollTo({ top: m.getBoundingClientRect().top + win.scrollY - win.innerHeight / 3, behavior: "smooth" });
    const aller = id => {
      const [wa, wb] = cadres.map(f => f.contentWindow), ma = marques.avant[id], mb = marques.apres[id];
      calage = true;
      if (ma) centrer(wa, ma); if (mb) centrer(wb, mb);
      [ma, mb].forEach(m => { if (m) { m.classList.remove("lbt-flash"); void m.offsetWidth; m.classList.add("lbt-flash"); } });
      document.querySelectorAll("[data-changement]").forEach(li => li.classList.toggle("actif", li.dataset.changement === String(id)));
      setTimeout(() => { calage = false; }, 900);
    };
    const pret = () => {
      if (++prets < cadres.length) return;
      const attente = document.querySelector("[data-attente]"); if (attente) attente.hidden = true;
      const [av, ap] = cadres.map(f => f.contentDocument);
      [av, ap].forEach(d => d && d.querySelectorAll("details").forEach(x => { if (!x.closest("header, nav")) x.open = true; }));
      for (const c of liste) {
        if (c.google) continue;
        marques.avant[c.id] = marquer(av, c.retire || c.repere, c.retire ? "lbt-retire" : "lbt-repere");
        marques.apres[c.id] = marquer(ap, c.ajout || c.repere, c.ajout ? "lbt-ajout" : "lbt-repere");
        if (!marques.avant[c.id] && !marques.apres[c.id]) {
          const li = document.querySelector(`[data-changement="${c.id}"]`);
          li.querySelector("[data-introuvable]").hidden = false; li.querySelector("[data-aller]").disabled = true;
        }
      }
      cadres.forEach(f => f.contentWindow.addEventListener("scroll", () => {   // défilement calé en proportion
        if (calage) return; calage = true;
        const src = f.contentWindow, autre = cadres.find(x => x !== f).contentWindow;
        const p = src.scrollY / Math.max(1, src.document.documentElement.scrollHeight - src.innerHeight);
        autre.scrollTo(0, p * (autre.document.documentElement.scrollHeight - autre.innerHeight));
        requestAnimationFrame(() => { calage = false; });
      }));
      const premier = liste.find(c => !c.google && (marques.avant[c.id] || marques.apres[c.id])); if (premier) aller(premier.id);
    };
    cadres.forEach(f => { if (f.contentDocument && f.contentDocument.readyState === "complete" && f.contentDocument.body && f.contentDocument.body.childElementCount) pret(); else f.addEventListener("load", pret); });
    document.querySelectorAll("[data-aller]").forEach(bt => bt.addEventListener("click", () => {
      aller(Number(bt.dataset.aller)); document.querySelector(".sb-comparer").scrollIntoView({ behavior: "smooth", block: "start" });
    }));
    barre.querySelectorAll("input[name=largeur]").forEach(r => r.addEventListener("change", () => { largeur = Number(r.value); echelle(); }));
    addEventListener("resize", echelle); echelle();
  }
  /* Éditeur : la vraie page à côté du formulaire. Un champ → son bloc dans la page (défilement, cadre) ; la saisie s'y
     affiche en direct ; une alerte → le champ, sur la phrase, et l'endroit dans la page. Le travail sur la page est fait
     par apercu-pont.js : directement sur un cadre lisible, ou par messages pour l'accueil (cadre isolé, animé). */
  function editeur() {
    const cadre = document.querySelector("[data-apercu-page]"); if (!cadre || cadre.dataset.branche || !window.LBTPont) return; cadre.dataset.branche = "1";
    const zone = document.querySelector("[data-apercu-zone]"), note = document.querySelector("[data-apercu-note]");
    const noteBase = note ? note.textContent : "", relais = cadre.hasAttribute("data-anime");
    let largeur = 390, pret = false, actif = null;
    const echelle = () => {
      const haut = largeur < 600 ? 844 : 860, k = Math.min(1, zone.clientWidth / largeur, relais ? zone.clientHeight / haut : 1);
      Object.assign(cadre.style, { width: largeur + "px", height: (relais ? haut : zone.clientHeight / k) + "px", transform: `scale(${k})`, left: Math.max(0, (zone.clientWidth - largeur * k) / 2) + "px" });
    };
    const grand = document.querySelector("[data-agrandir]");
    if (grand) grand.addEventListener("click", () => {
      const ouvert = zone.classList.toggle("sb-grand"); grand.textContent = ouvert ? "Réduire" : "Agrandir"; grand.classList.toggle("sb-grand-bouton", ouvert);
      requestAnimationFrame(echelle);
    });
    addEventListener("keydown", e => { if (e.key === "Escape" && zone.classList.contains("sb-grand")) grand.click(); });
    const google = cle => cle === "title" || cle === "description";
    const etat = (cle, valeur) => {  // réponse de la page : on explique ce qu'on voit
      if (!note) return;
      const textes = { absent: "Ce bloc n'apparaît pas dans cette page.", structure: "Paragraphe ou question ajouté ou retiré : la page complète se met à jour à l'enregistrement." };
      note.textContent = google(cle) ? "Ce champ ne s'affiche pas dans la page : il apparaît seulement dans Google (aperçu ci-dessous)." : textes[valeur] || noteBase;
      note.classList.toggle("sb-alerte-note", !!textes[valeur]);
    };
    // Une consigne à la page : sur le document du cadre, ou par message au cadre isolé (réponse asynchrone).
    const agir = (type, cle, contenu) => {
      if (!pret) return;
      if (relais) { cadre.contentWindow.postMessage(type === "montrer" ? { type, cle, avant: contenu } : { type, cle, valeur: contenu }, "*"); return; }
      const doc = cadre.contentDocument;
      etat(cle, type === "montrer" ? LBTPont.montrer(doc, cadre.contentWindow, cle, contenu) : LBTPont.rendre(doc, cle, contenu));
    };
    addEventListener("message", e => {
      if (!relais || e.source !== cadre.contentWindow || !e.data || !e.data.lbt) return;  // seulement le cadre de l'aperçu
      if (e.data.type === "pret") return demarrer();
      if (e.data.type === "clic") return allerAuChamp(e.data);
      if (e.data.type === "montrer" || e.data.etat !== "ok") etat(e.data.cle, e.data.etat);
    });
    const champs = [...document.querySelectorAll("[data-champ-form]")];
    const avantCurseur = champ => champ.value.slice(0, champ.selectionStart || 0);
    const montrer = champ => {
      const cle = champ.dataset.champForm; actif = champ;
      document.querySelectorAll("[data-champ-google]").forEach(g => g.classList.toggle("sb-google-actif", google(cle)));
      if (google(cle)) return etat(cle, "ok");
      agir("montrer", cle, cle === "faq" || cle.startsWith("texte:") ? avantCurseur(champ) : null);
    };
    // Un clic sur un texte de la page : le champ correspondant, curseur au début du paragraphe ou de la question.
    function allerAuChamp(c) {
      const champ = document.querySelector(`[data-champ-form="${CSS.escape(String(c.cle))}"]`); if (!champ) return;
      let pos = 0;
      if (c.cle === "faq") { const qs = [...champ.value.matchAll(/^Q\s*:/gm)]; pos = qs[c.index] ? qs[c.index].index : 0; }
      else if (String(c.cle).startsWith("texte:")) { const d = LBTPont.debutsBlocs(champ.value); pos = d[c.index] != null ? d[c.index] : 0; }
      champ.scrollIntoView({ behavior: "smooth", block: "center" }); champ.focus({ preventScroll: true });
      champ.setSelectionRange(pos, pos);
      if (champ.tagName === "TEXTAREA") champ.scrollTop = Math.max(0, (champ.value.slice(0, pos).split("\n").length - 2) * 24);
      champ.classList.remove("sb-champ-vise"); void champ.offsetWidth; champ.classList.add("sb-champ-vise");
      montrer(champ);
    }
    function demarrer() {
      if (pret) return; pret = true;
      const attente = document.querySelector("[data-apercu-attente]"); if (attente) attente.hidden = true;
      if (!relais) { LBTPont.preparer(cadre.contentDocument); LBTPont.ecouterClics(cadre.contentDocument, allerAuChamp); }
      champs.filter(c => !google(c.dataset.champForm)).forEach(c => agir("rendre", c.dataset.champForm, c.value));
    }
    if (!relais) {
      if (cadre.contentDocument && cadre.contentDocument.readyState === "complete" && cadre.contentDocument.body && cadre.contentDocument.body.childElementCount) demarrer();
      else cadre.addEventListener("load", demarrer);
    }
    champs.forEach(champ => {
      champ.addEventListener("focus", () => montrer(champ)); champ.addEventListener("click", () => montrer(champ));
      champ.addEventListener("keyup", e => { if (e.key.startsWith("Arrow") || e.key === "Enter") montrer(champ); });
      champ.addEventListener("input", () => {
        if (!google(champ.dataset.champForm)) agir("rendre", champ.dataset.champForm, champ.value);
        if (actif === champ) montrer(champ);
      });
    });
    document.querySelectorAll("[data-aller-champ]").forEach(bt => bt.addEventListener("click", () => {
      const champ = document.querySelector(`[data-champ-form="${CSS.escape(bt.dataset.allerChamp)}"]`); if (!champ) return;
      const i = champ.value.indexOf(bt.dataset.phrase);
      champ.scrollIntoView({ behavior: "smooth", block: "center" }); champ.focus();
      if (i >= 0) { champ.setSelectionRange(i, i + bt.dataset.phrase.length); champ.scrollTop = Math.max(0, (champ.value.slice(0, i).split("\n").length - 3) * 24); }
      montrer(champ);
    }));
    document.querySelectorAll("input[name=_largeur]").forEach(r => r.addEventListener("change", () => { largeur = Number(r.value); echelle(); }));
    addEventListener("resize", echelle); echelle();
  }
  document.addEventListener("DOMContentLoaded", editeur);
  document.addEventListener("htmx:afterSettle", editeur);
  document.addEventListener("DOMContentLoaded", comparer);
  document.addEventListener("htmx:afterSettle", comparer);
  document.addEventListener("DOMContentLoaded", brancher);
  document.addEventListener("htmx:afterSettle", brancher);
})();
