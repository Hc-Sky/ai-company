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
      window.addEventListener("beforeunload", e => { if (modifie && !form.dataset.libre) { e.preventDefault(); e.returnValue = ""; } });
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
    const cadre = document.querySelector("[data-apercu-page]"); if (!cadre || cadre.closest("[data-editeur-page]") || cadre.dataset.branche || !window.LBTPont) return; cadre.dataset.branche = "1";
    const zone = document.querySelector("[data-apercu-zone]"), note = document.querySelector("[data-apercu-note]");
    const noteBase = note ? note.textContent : "", relais = cadre.hasAttribute("data-anime");
    let largeur = 1280, pret = false, actif = null;  // vue ordinateur par défaut, comme l'éditeur visuel
    const echelle = () => {
      // Accueil animé en vue téléphone : un écran entier (844 px), centré. Sinon (pages ordinaires, accueil en vue ordinateur),
      // le cadre prend toute la hauteur de la zone : plus de bande beige vide sous l'accueil réduit.
      const telephone = relais && largeur < 600, k = Math.min(1, zone.clientWidth / largeur, telephone ? zone.clientHeight / 844 : 1);
      Object.assign(cadre.style, { width: largeur + "px", height: (telephone ? 844 : zone.clientHeight / k) + "px", transform: `scale(${k})`, left: Math.max(0, (zone.clientWidth - largeur * k) / 2) + "px" });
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
  /* Éditeur centré sur la page. La page en grand ; un clic sur un texte ouvre ce bloc dans le panneau de droite ; chaque
     frappe met à jour le champ caché du formulaire (même enregistrement qu'avant) et la page, via apercu-pont.js. */
  function editeurPage() {
    const form = document.querySelector("[data-editeur-page]"); if (!form || form.dataset.branche || !window.LBTPont) return; form.dataset.branche = "1";
    const cadre = form.querySelector("[data-apercu-page]"), zone = form.querySelector("[data-apercu-zone]"), relais = cadre.hasAttribute("data-anime");
    const panneau = form.querySelector("[data-panneau]"), vues = {}; panneau.querySelectorAll("[data-vue]").forEach(v => { vues[v.dataset.vue] = v; });
    const valeurs = {}; form.querySelectorAll("[data-valeur]").forEach(c => { valeurs[c.dataset.valeur] = c; });
    const initial = Object.fromEntries(Object.entries(valeurs).map(([k, c]) => [k, c.value]));
    const alertes = JSON.parse(form.dataset.alertes || "[]");
    let largeur = 1280, pret = false, choix = null;
    const el = (nom, attrs, texte) => { const n = document.createElement(nom); Object.entries(attrs || {}).forEach(([k, v]) => { if (k === "class") n.className = v; else n.setAttribute(k, v); }); if (texte != null) n.textContent = texte; return n; };

    // ---- Markdown d'un texte ⇄ blocs ; questions ⇄ liste
    const lire = md => {
      const liste = [];
      for (const brut of md.split(/\n\s*\n/)) {
        let para = []; const vider = () => { if (para.length) liste.push({ k: "p", t: para.join(" ") }); para = []; };
        for (const l of brut.split("\n").map(x => x.trim()).filter(Boolean)) {
          if (l.startsWith("## ")) { vider(); liste.push({ k: "h", t: l.slice(3) }); }
          else if (/^[-*] /.test(l)) { vider(); liste.push({ k: "li", t: l.slice(2) }); }
          else para.push(l);
        }
        vider();
      }
      return liste;
    };
    const ecrire = liste => liste.map((b, i) => (b.k === "h" ? "## " + b.t : b.k === "li" ? "- " + b.t : b.t) + (i < liste.length - 1 ? (b.k === "li" && liste[i + 1].k === "li" ? "\n" : "\n\n") : "")).join("");
    const lireFaq = t => [...t.matchAll(/^Q\s*:\s*(.*)\n\s*R\s*:\s*(.*)$/gm)].map(m => ({ q: m[1], r: m[2] }));
    const ecrireFaq = l => l.map(x => `Q : ${x.q}\nR : ${x.r}`).join("\n\n");

    // ---- La page
    const echelle = () => {
      // Accueil animé en vue téléphone : un écran entier (844 px), centré. Sinon (pages ordinaires, accueil en vue ordinateur),
      // le cadre prend toute la hauteur de la zone : plus de bande beige vide sous l'accueil réduit.
      const telephone = relais && largeur < 600, k = Math.min(1, zone.clientWidth / largeur, telephone ? zone.clientHeight / 844 : 1);
      Object.assign(cadre.style, { width: largeur + "px", height: (telephone ? 844 : zone.clientHeight / k) + "px", transform: `scale(${k})`, left: Math.max(0, (zone.clientWidth - largeur * k) / 2) + "px" });
    };
    const agir = (type, cle, contenu) => {
      if (!pret) return;
      if (relais) return cadre.contentWindow.postMessage(type === "montrer" ? { type, cle, index: contenu } : { type, cle, valeur: contenu }, "*");
      return type === "montrer" ? LBTPont.montrer(cadre.contentDocument, cadre.contentWindow, cle, null, contenu) : LBTPont.rendre(cadre.contentDocument, cle, contenu);
    };
    const changer = (cle, valeur) => {  // champ caché + page + compteur de modifications
      valeurs[cle].value = valeur; agir("rendre", cle, valeur); compter();
      form.dispatchEvent(new Event("input"));
      if (!vues.plan || !vues.plan.hidden) rendrePlan();
    };
    const compter = () => {
      const n = Object.keys(valeurs).filter(k => valeurs[k].value !== initial[k]).length;
      const nb = form.querySelector("[data-nombre]"); nb.textContent = n ? ` (${n})` : "";
      form.querySelector("[data-annuler]").hidden = !n;
      const envoi = document.querySelector("[data-pub-bouton]");
      if (envoi) { envoi.disabled = n > 0; envoi.title = n > 0 ? "Enregistrez d'abord : seules les versions enregistrées partent sur le staging." : "Vérifier le site puis l'envoyer sur le staging (invisible pour Google)"; }
    };

    // ---- Le panneau
    const onglets = panneau.querySelectorAll(".ep-onglet");
    const afficher = nom => {
      Object.entries(vues).forEach(([k, v]) => { v.hidden = k !== nom; });
      const actif = nom === "edition" || nom === "produit" ? "plan" : nom;  // modifier un bloc, c'est encore le plan
      onglets.forEach(o => { const oui = o.dataset.ouvrir === actif; o.classList.toggle("actif", oui); o.setAttribute("aria-selected", oui ? "true" : "false"); });
      if (nom === "plan") rendrePlan();
    };
    // ---- Le plan de la page : chaque bloc, son état (écrit, vide), sa longueur ; un clic l'ouvre.
    const planListe = panneau.querySelector("[data-plan]");
    const blocsPlan = planListe ? JSON.parse(planListe.dataset.blocs || "[]") : [];
    const nbMots = t => (t.replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").match(/[\p{L}\p{N}’'-]+/gu) || []).length;
    function rendrePlan() {
      if (!planListe) return;
      planListe.replaceChildren(...blocsPlan.filter(b => valeurs[b.cle]).map(b => {
        const v = valeurs[b.cle].value, faq = b.cle === "faq" ? lireFaq(v).length : null;
        const plein = faq !== null ? faq > 0 : !!v.trim(), modifie = v !== initial[b.cle];
        const meta = faq !== null ? (faq ? `${faq} question${faq > 1 ? "s" : ""}` : "aucune") : plein ? `${nbMots(v)} mots` : "vide";
        const li = el("li"), bt = el("button", { type: "button", class: "ep-plan-bloc" + (plein ? "" : " ep-plan-vide") });
        bt.append(el("span", { class: "ep-plan-etat", "aria-hidden": "true" }), el("span", { class: "ep-plan-nom" }, b.nom), el("span", { class: "ep-plan-meta" }, (modifie ? "modifié · " : "") + meta));
        bt.title = plein ? "Modifier ce bloc" : "Écrire ce bloc (ou demander à Nina)";
        bt.onclick = () => ouvrir(b.cle, 0); li.append(bt); return li;
      }));
    }
    const compteur = (champ, max) => { const c = el("span", { class: "sb-compteur" }); const maj = () => { c.textContent = `${champ.value.length} / ${max}`; c.classList.toggle("sb-trop", champ.value.length > max); }; champ.addEventListener("input", maj); maj(); return c; };
    const nav = (n, i, aller) => {
      const d = el("div", { class: "ep-nav" });
      const a = el("button", { type: "button", class: "btn btn-fantome btn-petit" }, "‹ Précédent"); a.disabled = i <= 0; a.onclick = () => aller(i - 1);
      const b = el("button", { type: "button", class: "btn btn-fantome btn-petit" }, "Suivant ›"); b.disabled = i >= n - 1; b.onclick = () => aller(i + 1);
      d.append(a, el("span", { class: "aide" }, `${i + 1} / ${n}`), b); return d;
    };
    function ouvrir(cle, index, phrase) {
      if (!valeurs[cle]) return;
      choix = { cle, index: index || 0 }; const v = vues.edition; v.replaceChildren(); afficher("edition");
      const nomTexte = cle.startsWith("texte:") ? (cle.slice(6) ? `Texte « ${cle.slice(6)} »` : form.dataset.gabarit === "LegalPage" ? "Texte juridique" : "Texte") : null;
      if (cle === "h1" || cle === "chapo") {
        v.append(el("p", { class: "ep-titre" }, cle === "h1" ? "Titre de la page (H1)" : "Introduction (chapô)"));
        const champ = el(cle === "h1" ? "input" : "textarea", cle === "h1" ? { maxlength: "120" } : { rows: "6" }); champ.value = valeurs[cle].value;
        champ.addEventListener("input", () => changer(cle, champ.value));
        v.append(champ, compteur(champ, cle === "h1" ? 70 : 320)); agir("montrer", cle, null); champ.focus(); selectionner(champ, phrase);
      } else if (nomTexte) {
        const liste = lire(valeurs[cle].value); if (!liste.length) liste.push({ k: "p", t: "" });
        const i = Math.min(Math.max(0, choix.index), liste.length - 1); choix.index = i; const b = liste[i];
        v.append(el("p", { class: "ep-titre" }, nomTexte), nav(liste.length, i, j => ouvrir(cle, j)));
        const genre = el("div", { class: "segments ep-genre", role: "radiogroup", "aria-label": "Type de bloc" });
        [["p", "Paragraphe"], ["h", "Intertitre"], ["li", "Élément de liste"]].forEach(([k, l]) => {
          const lab = el("label", { class: "segment" }), r = el("input", { type: "radio", name: "_genre" }); r.checked = b.k === k;
          r.onchange = () => { liste[i].k = k; changer(cle, ecrire(liste)); ouvrir(cle, i); }; lab.append(r, el("span", null, l)); genre.append(lab);
        });
        const champ = el("textarea", { rows: b.k === "h" ? "2" : "9" }); champ.value = b.t;
        champ.addEventListener("input", () => { liste[i].t = champ.value.replace(/\n+/g, " "); changer(cle, ecrire(liste)); agir("montrer", cle, i); });
        const actions = el("div", { class: "ep-boutons" });
        const ajout = (k, l) => { const bt = el("button", { type: "button", class: "btn btn-secondaire btn-petit" }, l); bt.onclick = () => { liste.splice(i + 1, 0, { k, t: k === "h" ? "Nouvel intertitre" : "Nouveau paragraphe." }); changer(cle, ecrire(liste)); ouvrir(cle, i + 1); }; return bt; };
        const suppr = el("button", { type: "button", class: "btn btn-fantome btn-petit ep-danger" }, "Supprimer ce bloc");
        suppr.onclick = () => { if (liste.length <= 1) return; liste.splice(i, 1); changer(cle, ecrire(liste)); ouvrir(cle, Math.max(0, i - 1)); };
        actions.append(ajout("p", "+ Paragraphe après"), ajout("h", "+ Intertitre après"), suppr);
        v.append(genre, champ, actions, el("p", { class: "aide" }, "Lien : [texte du lien](/adresse/) · gras : **texte**."));
        agir("montrer", cle, i); champ.focus(); selectionner(champ, phrase);
      } else if (cle === "faq") {
        const liste = lireFaq(valeurs.faq.value); if (!liste.length) liste.push({ q: "", r: "" });
        const i = Math.min(Math.max(0, choix.index), liste.length - 1); choix.index = i;
        v.append(el("p", { class: "ep-titre" }, "Question fréquente"), nav(liste.length, i, j => ouvrir("faq", j)));
        const q = el("input", { maxlength: "160" }); q.value = liste[i].q; const r = el("textarea", { rows: "7" }); r.value = liste[i].r;
        const maj = () => { liste[i] = { q: q.value.replace(/\n+/g, " "), r: r.value.replace(/\n+/g, " ") }; changer("faq", ecrireFaq(liste)); agir("montrer", "faq", i); };
        q.addEventListener("input", maj); r.addEventListener("input", maj);
        const lq = el("label", { class: "champ" }, "Question"); lq.append(q); const lr = el("label", { class: "champ" }, "Réponse"); lr.append(r);
        const actions = el("div", { class: "ep-boutons" });
        const ajout = el("button", { type: "button", class: "btn btn-secondaire btn-petit" }, "+ Question après");
        ajout.onclick = () => { liste.splice(i + 1, 0, { q: "Nouvelle question ?", r: "Sa réponse." }); changer("faq", ecrireFaq(liste)); ouvrir("faq", i + 1); };
        const suppr = el("button", { type: "button", class: "btn btn-fantome btn-petit ep-danger" }, "Supprimer la question");
        suppr.onclick = () => { if (liste.length <= 1) return; liste.splice(i, 1); changer("faq", ecrireFaq(liste)); ouvrir("faq", Math.max(0, i - 1)); };
        actions.append(ajout, suppr); v.append(lq, lr, actions);
        agir("montrer", "faq", i); (phrase && r.value.includes(phrase) ? r : q).focus(); selectionner(phrase && r.value.includes(phrase) ? r : q, phrase);
      }
    }
    const selectionner = (champ, phrase) => { if (!phrase) return; const i = champ.value.indexOf(phrase); if (i >= 0) champ.setSelectionRange(i, i + phrase.length); };

    // ---- Google et menus, alertes
    panneau.querySelectorAll("[data-lie]").forEach(c => {
      c.value = valeurs[c.dataset.lie].value; c.dispatchEvent(new Event("input"));
      c.addEventListener("input", () => { valeurs[c.dataset.lie].value = c.value; compter(); });
    });
    form.querySelectorAll("[data-ouvrir]").forEach(b => b.addEventListener("click", () => { choix = null; afficher(b.dataset.ouvrir); }));
    rendrePlan();
    panneau.querySelectorAll("[data-alerte]").forEach(b => b.addEventListener("click", () => {
      const a = alertes[Number(b.dataset.alerte)]; if (!a) return;
      if (a.cle === "title" || a.cle === "description") { afficher("google"); const c = panneau.querySelector(`[data-lie="${a.cle}"]`); c.focus(); selectionner(c, a.phrase); return; }
      let index = 0;
      if (a.cle.startsWith("texte:")) index = Math.max(0, lire(valeurs[a.cle].value).findIndex(x => x.t.includes(a.phrase)));
      if (a.cle === "faq") index = Math.max(0, lireFaq(valeurs.faq.value).findIndex(x => (x.q + " " + x.r).includes(a.phrase)));
      ouvrir(a.cle, index, a.phrase);
    }));
    // « Appliquer la correction » : la phrase en cause est remplacée par la proposition dans le champ ; la page change
    // aussitôt, rien n'est enregistré avant « Enregistrer ».
    panneau.querySelectorAll("[data-appliquer]").forEach(b => b.addEventListener("click", () => {
      const a = alertes[Number(b.dataset.appliquer)], champ = a && valeurs[a.cle]; if (!champ) return;
      const ligne = b.closest("[data-probleme]");
      if (!champ.value.includes(a.brut)) { b.disabled = true; b.querySelector("span").textContent = "Phrase déjà modifiée"; return; }
      changer(a.cle, champ.value.replace(a.brut, a.brut_corrige));
      panneau.querySelectorAll(`[data-probleme="${b.dataset.appliquer}"]`).forEach(l => {
        l.classList.add("ep-probleme-fait");
        const x = l.querySelector("[data-appliquer]"); if (x) { x.disabled = true; x.querySelector("span").textContent = "Corrigé, à enregistrer"; }
      });
      if (ligne) ligne.querySelector("[data-alerte]").click();
    }));

    // ---- Naviguer : un lien de la page ou « Aller à une page » ; la garde avertit des modifications non enregistrées.
    const ici = form.querySelector("input[name=route]").value;
    const naviguer = route => { if (route && route !== ici) location.href = "/site/page?route=" + encodeURIComponent(route); };
    const routeDuLien = href => {
      try { const u = new URL(href, location.href); const m = u.pathname.match(/^\/site\/apercu\/[^/]+(\/.*)$/); return u.origin === location.origin && m ? m[1] : null; } catch (_) { return null; }
    };
    const pages = JSON.parse(form.dataset.pages || "[]"), aller = form.querySelector("[data-aller-page]");
    if (aller) aller.addEventListener("change", () => { const p = pages.find(x => x.titre === aller.value) || pages.find(x => x.route === aller.value); if (p) naviguer(p.route); });

    // ---- Les plateaux : tout ce qui les montre dans la page se modifie ici (catalogue), enregistrement à part.
    const produits = JSON.parse(form.dataset.produits || "[]");
    const agirProduit = (type, id, valeurs) => {
      if (!pret) return;
      if (relais) return cadre.contentWindow.postMessage({ type: type === "montrer" ? "montrerProduit" : "produit", id, valeurs }, "*");
      return type === "montrer" ? LBTPont.montrerProduit(cadre.contentDocument, cadre.contentWindow, id) : LBTPont.rendreProduit(cadre.contentDocument, id, valeurs);
    };
    function ouvrirProduit(id) {
      const pr = produits.find(x => x.id === id); if (!pr) return;
      choix = null; const v = vues.produit; v.replaceChildren(); afficher("produit");
      v.append(el("p", { class: "ep-titre" }, "Plateau du catalogue"), el("p", { class: "aide" }, "Modifié partout où il apparaît : cartes, fiche, galerie, accueil."));
      const champ = (nom, lib, val, attrs) => { const l = el("label", { class: "champ" }, lib), c = el(nom === "composition" ? "textarea" : "input", { ...(attrs || {}), "data-pr": nom }); c.value = val == null ? "" : val; l.append(c); v.append(l); return c; };
      const fmt = n => (n == null ? "" : Number(n).toFixed(2).replace(".", ","));
      const c = { nom: champ("nom", "Nom", pr.nom, { maxlength: "80" }), prix_ttc: champ("prix_ttc", "Prix TTC (€)", fmt(pr.prix_ttc), { inputmode: "decimal" }),
        quantite: champ("quantite", "Quantité", pr.quantite, { maxlength: "40" }), convives: champ("convives", "Convives", pr.convives, { maxlength: "20" }),
        composition: champ("composition", "Composition", pr.composition, { rows: "5" }) };
      const vente = el("label", { class: "sb-interrupteur" }), coche = el("input", { type: "checkbox" }); coche.checked = pr.en_ligne !== false;
      vente.append(coche, el("span", { class: "sb-glissiere" }), el("span", null, "En vente sur le site")); v.append(vente);
      const valeursActuelles = () => Object.fromEntries(Object.entries(c).map(([k, x]) => [k, x.value]));
      Object.values(c).forEach(x => x.addEventListener("input", () => agirProduit("rendre", id, valeursActuelles())));
      const bt = el("button", { type: "button", class: "btn btn-primaire btn-petit" }, "Enregistrer ce plateau"), etat = el("p", { class: "aide" });
      bt.onclick = async () => {
        const corps = new URLSearchParams({ ...valeursActuelles(), en_ligne: coche.checked ? "oui" : "" });
        bt.disabled = true; etat.textContent = "Enregistrement…";
        try {
          const r = await fetch("/site/produit/" + encodeURIComponent(id), { method: "POST", body: corps, headers: { "Content-Type": "application/x-www-form-urlencoded" }, credentials: "same-origin" });
          const url = new URL(r.url); const err = url.searchParams.get("erreur");
          etat.textContent = err ? err : "Plateau enregistré : le site est à jour."; etat.classList.toggle("sb-alerte-note", !!err);
          if (!err) Object.assign(pr, valeursActuelles(), { en_ligne: coche.checked });
        } catch (_) { etat.textContent = "Enregistrement impossible."; }
        bt.disabled = false;
      };
      v.append(el("div", { class: "ep-boutons" }), etat); v.querySelector(".ep-boutons").append(bt);
      agirProduit("montrer", id);
    }

    // ---- Clics dans la page, démarrage
    const clic = c => {
      if (c.aller) { const route = routeDuLien(c.aller); if (route) naviguer(route); return; }
      if (c.produit) return ouvrirProduit(c.produit);
      ouvrir(c.cle, c.index);
    };
    // ---- « Demander à Nina » : une proposition remplit les champs (et la page) ; l'utilisateur relit puis enregistre.
    const ninaVue = panneau.querySelector("[data-nina]");
    if (ninaVue) {
      const lancer = ninaVue.querySelector("[data-nina-lancer]"), etat = ninaVue.querySelector("[data-nina-etat]"), resultat = ninaVue.querySelector("[data-nina-resultat]");
      const dire = t => { etat.textContent = t; etat.hidden = !t; };
      lancer.addEventListener("click", async () => {
        if (lancer.dataset.occupe) return;
        const corps = new URLSearchParams();
        corps.set("route", form.querySelector("input[name=route]").value);
        corps.set("portee", (ninaVue.querySelector("input[name=_nina_portee]:checked") || {}).value || "vides");
        corps.set("demande", ninaVue.querySelector("textarea[name=_nina_demande]").value);
        if (valeurs.chapo) corps.set("chapo", valeurs.chapo.value);
        Object.keys(valeurs).filter(k => k.startsWith("texte:")).forEach(k => { corps.append("bloc", k.slice(6)); corps.append("texte", valeurs[k].value); });
        if (valeurs.faq) corps.set("faq", valeurs.faq.value);
        lancer.dataset.occupe = "1"; lancer.setAttribute("aria-busy", "true"); lancer.classList.add("btn-occupe"); resultat.hidden = true;
        dire("Nina rédige… (30 secondes à 2 minutes)");
        try {
          const r = await fetch("/site/page/nina", { method: "POST", body: corps, credentials: "same-origin" });
          const d = await r.json().catch(() => ({ erreur: "Réponse illisible." }));
          if (!r.ok) { dire(d.erreur || "Nina n'a pas pu répondre."); return; }
          const noms = [];
          for (const k of d.remplis || []) {
            if (k === "chapo" && valeurs.chapo) { changer("chapo", d.chapo); noms.push("l'introduction"); }
            else if (k === "faq" && valeurs.faq) { changer("faq", ecrireFaq(d.faq.map(x => ({ q: x.question, r: x.reponse })))); noms.push(`${d.faq.length} questions`); }
            else if (valeurs["texte:" + k]) { changer("texte:" + k, (d.textes.find(t => t.titre === k) || {}).texte || ""); noms.push(`« ${k} »`); }
          }
          dire(noms.length ? `Nina a écrit ${noms.join(", ")}. Relisez dans la page (cliquez sur un texte pour le corriger), puis « Enregistrer ». « Annuler » remet tout comme avant.` : "Nina n'a rien rendu de nouveau.");
          resultat.replaceChildren();
          if (d.pourquoi) resultat.append(el("p", { class: "aide" }, "Son explication : " + d.pourquoi));
          if ((d.controles || []).length) {
            resultat.append(el("p", { class: "ep-titre" }, "À vérifier avant d'enregistrer"));
            const ul = el("ul", { class: "aide" }); d.controles.forEach(c => ul.append(el("li", null, c))); resultat.append(ul);
          }
          resultat.hidden = !resultat.childElementCount;
        } catch (e) { dire("Connexion à l'Atelier perdue : réessayez."); }
        finally { delete lancer.dataset.occupe; lancer.removeAttribute("aria-busy"); lancer.classList.remove("btn-occupe"); }
      });
    }
    function demarrer() {
      if (pret) return; pret = true;
      const attente = form.querySelector("[data-apercu-attente]"); if (attente) attente.hidden = true;
      if (!relais) { LBTPont.preparer(cadre.contentDocument); LBTPont.ecouterClics(cadre.contentDocument, clic); }
    }
    addEventListener("message", e => {
      if (!relais || e.source !== cadre.contentWindow || !e.data || !e.data.lbt) return;
      if (e.data.type === "pret") demarrer(); else if (e.data.type === "clic") clic(e.data);  // texte, plateau ou lien
    });
    // Accueil animé : si la page était prête avant que l'éditeur écoute (navigation depuis le menu, aperçu en cache), son « prêt » est perdu ;
    // on le redemande jusqu'à réponse (20 s au plus).
    if (relais) { let essais = 0; const redemander = () => { if (pret || ++essais > 33) return; if (cadre.contentWindow) cadre.contentWindow.postMessage({ lbt: true, type: "ping" }, "*"); setTimeout(redemander, 600); }; redemander(); }
    if (!relais) { if (cadre.contentDocument && cadre.contentDocument.readyState === "complete" && cadre.contentDocument.body && cadre.contentDocument.body.childElementCount) demarrer(); else cadre.addEventListener("load", demarrer); }
    form.querySelector("[data-annuler]").addEventListener("click", () => { if (confirm("Annuler toutes les modifications non enregistrées ?")) { form.dataset.libre = "1"; location.reload(); } });
    form.querySelectorAll("input[name=_largeur]").forEach(r => r.addEventListener("change", () => { largeur = Number(r.value); echelle(); }));
    addEventListener("resize", echelle); echelle();
  }
  // Interrupteur « Publiée / Masquée » de la liste : bascule sur place (sans recharger), avertit avant de masquer une page
  // dont d'autres dépendent, propose « Annuler » quelques secondes, et tient à jour le compte des changements non envoyés.
  const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;
  // ---- Barre de publication (en-tête du Site) : ce qui attend, l'envoi sur le staging, la reconstruction suivie jusqu'au bout.
  const icone = nom => `<svg class="icone" aria-hidden="true"><use href="#i-${nom}"></use></svg>`;
  const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function rendrePublication(pub, phase) {
    const barre = document.querySelector("[data-publication]"); if (!barre || !pub) return;
    const etat = barre.querySelector("[data-pub-etat]"), liste = barre.querySelector("[data-pub-liste]"), bouton = barre.querySelector("[data-pub-bouton]");
    const ci = pub.ci || {}, refuse = pub.controle && pub.controle.ok === false;
    barre.dataset.ci = ci.etat || "";
    etat.className = "pub-etat " + (pub.nombre ? "pub-attente" : refuse ? "pub-erreur" : "pub-ok");
    etat.innerHTML = phase ? `<span class="pub-roue" aria-hidden="true"></span><span>${echapper(phase)}</span>`
      : pub.nombre ? `<span class="pub-point" aria-hidden="true"></span><span>${pub.nombre} changement${pub.nombre > 1 ? "s" : ""} à envoyer</span>`
      : ci.etat === "en_cours" ? `<span class="pub-roue" aria-hidden="true"></span><span>Staging en reconstruction</span>`
      : refuse ? `${icone("warning-circle")}<span>Dernier envoi refusé</span>` : `${icone("check")}<span>Staging à jour</span>`;
    liste.innerHTML = (pub.changements || []).map(c => `<li>${c.page ? `<a href="/site/page?route=${encodeURIComponent(c.page)}">${echapper(c.nom)}</a>` : `<strong>${echapper(c.nom)}</strong>`}<span>${echapper(c.quoi)}</span><time>${echapper(c.heure)}</time></li>`).join("")
      || `<li class="pub-vide">Le staging montre la dernière version de vos changements.</li>`;
    if (pub.autres) liste.insertAdjacentHTML("beforeend", `<li class="pub-vide">et ${pub.autres} autre${pub.autres > 1 ? "s" : ""} : voir l'<a href="/site/historique">historique</a></li>`);
    barre.querySelector(".pub-titre").textContent = pub.nombre ? "Pas encore sur le staging" : "Rien en attente";
    const erreurs = barre.querySelector("[data-pub-erreurs]");
    if (erreurs && !phase) erreurs.innerHTML = refuse ? `<p class="pub-erreur-texte">${icone("warning-circle")}<span>La dernière vérification a trouvé des erreurs : rien n'est parti.</span></p><pre class="erreur-code">${echapper((pub.controle.resume || []).join("\n"))}</pre>` : "";
    bouton.classList.toggle("btn-primaire", pub.nombre > 0); bouton.classList.toggle("btn-secondaire", !pub.nombre);
  }
  function majNonEnvoyes() {  // après une bascule : la barre relit l'état (liste nommée comprise)
    fetch("/site/publication", { credentials: "same-origin" }).then(r => r.ok ? r.json() : null).then(p => rendrePublication(p)).catch(() => {});
  }
  let suivi = null;
  function suivreReconstruction(depuis, annonce) {
    clearTimeout(suivi); let tours = 0;
    const tour = async () => {
      if (++tours > 45) return;  // 6 min au plus
      const pub = await fetch("/site/publication", { credentials: "same-origin" }).then(r => r.ok ? r.json() : null).catch(() => null);
      const ci = pub && pub.ci, recent = ci && (!depuis || new Date(ci.le) >= depuis);
      if (!ci || !recent || ci.etat === "en_cours") { if (pub) rendrePublication(pub, "Reconstruction du staging…"); suivi = setTimeout(tour, 8000); return; }
      rendrePublication(pub);
      if (!annonce) return;
      if (ci.etat === "ok") notifier("En ligne sur le staging.", null, { texte: "Voir ↗", lien: pub.adresse });
      else notifier("La reconstruction du staging a échoué : le staging garde la version précédente.", null, { texte: "Détail ↗", lien: ci.url });
    };
    tour();
  }
  document.addEventListener("submit", async e => {
    const form = e.target.closest && e.target.closest("form[data-pub-form]"); if (!form || !window.fetch) return;
    e.preventDefault(); e.stopImmediatePropagation();
    const bouton = form.querySelector("button"); if (bouton.getAttribute("aria-busy") === "true") return;
    const libelle = bouton.querySelector("span"), avant = libelle.textContent, debut = new Date(Date.now() - 5000);
    bouton.setAttribute("aria-busy", "true"); bouton.classList.add("btn-occupe"); libelle.textContent = "Vérification…";
    rendrePublication({ nombre: 0, changements: [], ci: {} }, "Vérification du site…");
    try {
      const r = await fetch(form.action, { method: "POST", headers: { Accept: "application/json" }, credentials: "same-origin" });
      const d = await r.json().catch(() => ({ ok: false, erreur: "Réponse illisible." }));
      if (!d.ok) {
        if (d.publication) rendrePublication(d.publication); else majNonEnvoyes();
        const details = document.querySelector(".pub-details"); if (details) details.open = true;
        notifier(d.erreur || "La vérification a trouvé des erreurs : rien n'est parti."); return;
      }
      rendrePublication(d.publication, "Reconstruction du staging…");
      suivreReconstruction(debut, true);
    } catch (err) { notifier("Connexion à l'Atelier perdue : réessayez."); majNonEnvoyes(); }
    finally { bouton.removeAttribute("aria-busy"); bouton.classList.remove("btn-occupe"); libelle.textContent = avant; }
  }, true);
  // Page ouverte pendant une reconstruction (envoi depuis une autre page) : on suit sans annoncer.
  const demarrerSuivi = () => { const b = document.querySelector("[data-publication]"); if (b && b.dataset.ci === "en_cours" && !b.dataset.suivi) { b.dataset.suivi = "1"; suivreReconstruction(null, false); } };
  document.addEventListener("DOMContentLoaded", demarrerSuivi); document.addEventListener("htmx:afterSettle", demarrerSuivi);
  // Menu de la barre : se referme au clic ailleurs ou avec Échap.
  document.addEventListener("click", e => document.querySelectorAll(".pub-details[open]").forEach(d => { if (!d.contains(e.target)) d.open = false; }));
  document.addEventListener("keydown", e => { if (e.key === "Escape") document.querySelectorAll(".pub-details[open]").forEach(d => { d.open = false; }); });
  function notifier(texte, annuler, lien) {
    document.querySelectorAll(".toast[data-bascule-toast]").forEach(t => t.remove());
    const t = document.createElement("div"); t.className = "toast"; t.dataset.basculeToast = "1"; t.setAttribute("role", "status");
    const s = document.createElement("span"); s.textContent = texte; t.append(s);
    if (lien) { const a = document.createElement("a"); a.className = "btn btn-secondaire btn-petit"; a.href = lien.lien; a.target = "_blank"; a.rel = "noopener"; a.textContent = lien.texte; t.append(a); }
    if (annuler) { const b = document.createElement("button"); b.type = "button"; b.className = "btn btn-secondaire btn-petit"; b.textContent = "Annuler"; b.onclick = () => { t.remove(); annuler(); }; t.append(b); }
    const barre = document.createElement("span"); barre.className = "toast-barre"; barre.style.setProperty("--duree", "6s"); barre.append(document.createElement("i")); t.append(barre);
    document.body.append(t); setTimeout(() => t.remove(), 6000);
  }
  // Fenêtre de confirmation (dialog natif : focus gardé, Échap ferme) ; rien à confirmer si aucune page n'en dépend.
  function confirmerMasquage(form, titre) {
    const n = Number(form.dataset.sousPages || 0), l = Number(form.dataset.liens || 0), menus = form.dataset.menus === "1";
    const d = document.querySelector("[data-confirmer-masquage]");
    if (!(n || l || menus)) return Promise.resolve(true);
    if (!d || !d.showModal) return Promise.resolve(confirm(`Masquer « ${titre} » ?`));
    const noms = JSON.parse(form.dataset.sousTitres || "[]");
    d.querySelector("[data-c-titre]").textContent = `« ${titre} »`;
    d.querySelector("[data-c-sous]").hidden = !n; d.querySelector("[data-c-sous-texte]").textContent = pluriel(n, "sous-page");
    d.querySelector("[data-c-noms]").textContent = noms.length ? noms.join(" · ") + (n > noms.length ? ` et ${n - noms.length} autre${n - noms.length > 1 ? "s" : ""}` : "") : "";
    d.querySelector("[data-c-liens]").hidden = !l; d.querySelector("[data-c-liens-texte]").textContent = pluriel(l, "page");
    d.querySelector("[data-c-menus]").hidden = !menus;
    d.returnValue = "non";
    return new Promise(ok => {
      const fond = e => { if (e.target === d) d.close("non"); };  // clic sur le fond : on garde la page
      d.addEventListener("click", fond);
      d.addEventListener("close", () => { d.removeEventListener("click", fond); ok(d.returnValue === "oui"); }, { once: true });
      d.showModal();
    });
  }
  // La cible est le formulaire d'une ligne de la liste, ou le bouton de l'éditeur (dans le formulaire de la page).
  const cible = c => c.tagName === "FORM" ? { action: c.action.split("/").pop(), route: c.querySelector("input[name=route]").value, bouton: c.querySelector("button") }
                                          : { action: c.dataset.action, route: c.dataset.route, bouton: c };
  async function basculer(el, sansAvertir) {
    const { action, route, bouton } = cible(el), titre = el.dataset.titre || "cette page";
    if (bouton.getAttribute("aria-busy") === "true") return;
    if (action === "retirer" && !sansAvertir && !(await confirmerMasquage(el, titre))) return;
    bouton.setAttribute("aria-busy", "true");
    try {
      const r = await fetch("/site/" + action, { method: "POST", body: new URLSearchParams({ route }), headers: { Accept: "application/json" }, credentials: "same-origin" });
      const d = await r.json().catch(() => ({ erreur: "Réponse illisible." }));
      if (!r.ok) { notifier(d.erreur || "La page n'a pas pu changer d'état."); return; }
      if (el.tagName === "FORM") el.action = "/site/" + d.action; else el.dataset.action = d.action;
      bouton.setAttribute("aria-checked", d.etat === "en_ligne" ? "true" : "false");
      bouton.title = d.etat === "en_ligne" ? "Masquer la page du site" : "Publier la page";
      bouton.querySelector("span:last-child").textContent = d.libelle;
      majNonEnvoyes();
      notifier(`${titre} : ${d.etat === "en_ligne" ? "publiée" : "masquée"}. À envoyer sur le staging quand vous êtes prêt.`, () => basculer(el, true));
    } catch (e) { notifier("Connexion à l'Atelier perdue : réessayez."); }
    finally { bouton.removeAttribute("aria-busy"); }
  }
  document.addEventListener("click", e => {
    const b = e.target.closest && e.target.closest("button[data-bascule]"); if (!b || !window.fetch) return;
    e.preventDefault(); basculer(b);
  });
  document.addEventListener("submit", e => {
    const form = e.target.closest && e.target.closest("form[data-bascule]"); if (!form || !window.fetch) return;
    e.preventDefault(); basculer(form);
  });
  // Formulaires longs (data-occupe) : le bouton montre que le travail est en cours, et ne part pas deux fois.
  document.addEventListener("submit", e => {
    const form = e.target.closest && e.target.closest("form[data-occupe]"); if (!form || e.defaultPrevented) return;
    const b = form.querySelector("button[type=submit], button:not([type])"); if (!b) return;
    if (b.dataset.occupe) { e.preventDefault(); return; }
    b.dataset.occupe = "1"; b.setAttribute("aria-busy", "true"); b.classList.add("btn-occupe");
    const libelle = b.querySelector("span"); if (libelle) libelle.textContent = form.dataset.occupe;
  });
  // Menu « Plus » de l'éditeur : se referme au clic ailleurs ou avec Échap.
  document.addEventListener("click", e => document.querySelectorAll("details.ep-plus[open]").forEach(d => { if (!d.contains(e.target)) d.open = false; }));
  window.addEventListener("blur", () => document.querySelectorAll("details.ep-plus[open]").forEach(d => { d.open = false; }));  // clic dans l'aperçu (cadre)
  document.addEventListener("keydown", e => { if (e.key === "Escape") document.querySelectorAll("details.ep-plus[open]").forEach(d => { d.open = false; d.querySelector("summary").focus(); }); });
  document.addEventListener("DOMContentLoaded", editeurPage);
  document.addEventListener("htmx:afterSettle", editeurPage);
  document.addEventListener("DOMContentLoaded", editeur);
  document.addEventListener("htmx:afterSettle", editeur);
  document.addEventListener("DOMContentLoaded", comparer);
  document.addEventListener("htmx:afterSettle", comparer);
  document.addEventListener("DOMContentLoaded", brancher);
  document.addEventListener("htmx:afterSettle", brancher);
})();
