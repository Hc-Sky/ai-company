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
     affiche en direct (rendu simplifié du Markdown) ; une alerte → le champ, sur la phrase, et l'endroit dans la page. */
  function editeur() {
    const cadre = document.querySelector("[data-apercu-page]"); if (!cadre || cadre.dataset.branche) return; cadre.dataset.branche = "1";
    const zone = document.querySelector("[data-apercu-zone]"), note = document.querySelector("[data-apercu-note]");
    const noteBase = note ? note.textContent : "";
    let largeur = 390, doc = null, actif = null;
    // Accueil : une vraie hauteur d'écran (téléphone 844, ordinateur 860), réduite pour tenir dans le cadre.
    const echelle = () => {
      const anime = cadre.hasAttribute("data-anime"), haut = largeur < 600 ? 844 : 860;
      const k = Math.min(1, zone.clientWidth / largeur, anime ? zone.clientHeight / haut : 1);
      Object.assign(cadre.style, { width: largeur + "px", height: (anime ? haut : zone.clientHeight / k) + "px", transform: `scale(${k})`, left: Math.max(0, (zone.clientWidth - largeur * k) / 2) + "px" });
    };
    const grand = document.querySelector("[data-agrandir]");
    if (grand) grand.addEventListener("click", () => {
      const ouvert = zone.classList.toggle("sb-grand"); grand.textContent = ouvert ? "Réduire" : "Agrandir"; grand.classList.toggle("sb-grand-bouton", ouvert);
      requestAnimationFrame(echelle);
    });
    addEventListener("keydown", e => { if (e.key === "Escape" && zone.classList.contains("sb-grand")) grand.click(); });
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
    const bloc = cle => doc && (cle === "title" || cle === "description" ? null : doc.querySelector(`[data-champ="${CSS.escape(cle)}"]`));
    const STYLE = "[data-lbt-actif]{outline:3px solid #713cf5;outline-offset:6px;border-radius:4px;transition:outline-color .3s}.lbt-ici{background:#ede6ff;box-shadow:0 0 0 4px #ede6ff;border-radius:3px}";
    const montrer = (cle, cible) => {
      if (cadre.hasAttribute("data-anime")) return;
      document.querySelectorAll("[data-champ-google]").forEach(g => g.classList.toggle("sb-google-actif", cle === "title" || cle === "description"));
      if (!doc) return;
      doc.querySelectorAll("[data-lbt-actif]").forEach(x => x.removeAttribute("data-lbt-actif")); doc.querySelectorAll(".lbt-ici").forEach(x => x.classList.remove("lbt-ici"));
      const el = cible || bloc(cle);
      if (note) { note.textContent = cle === "title" || cle === "description" ? "Ce champ ne s'affiche pas dans la page : il apparaît seulement dans Google (aperçu ci-dessous)." : el ? noteBase : "Ce bloc n'apparaît pas dans cette page."; note.classList.toggle("sb-alerte-note", !el && !(cle === "title" || cle === "description")); }
      if (!el) return;
      (cible ? el : el).setAttribute(cible ? "class" : "data-lbt-actif", cible ? (el.className + " lbt-ici").trim() : "1");
      if (cible) bloc(cle) && bloc(cle).setAttribute("data-lbt-actif", "1");
      const win = cadre.contentWindow; win.scrollTo({ top: el.getBoundingClientRect().top + win.scrollY - win.innerHeight / 4, behavior: "smooth" });
    };
    // Le bloc de la page qui correspond à la position du curseur dans un texte long ou dans les questions.
    const sousBloc = (champ) => {
      const cle = champ.dataset.champForm, el = bloc(cle); if (!el) return null;
      const avant = champ.value.slice(0, champ.selectionStart || 0);
      if (cle === "faq") {
        const n = (avant.match(/^Q\s*:/gm) || []).length - 1, d = el.querySelectorAll("details")[Math.max(0, n)];
        if (d) d.open = true; return d || null;
      }
      if (cle.startsWith("texte:")) { const i = blocs(avant + "x").length - 1, els = elementsTexte(el); return els[Math.max(0, i)] || null; }
      return null;
    };
    const rendre = champ => {
      if (cadre.hasAttribute("data-anime")) return;
      const cle = champ.dataset.champForm, el = bloc(cle); if (!el) return;
      const v = champ.value;
      if (cle === "h1") { const m = v.trim().split(/\s+/), der = m.pop() || ""; el.innerHTML = (m.length ? esc(m.join(" ")) + " " : "") + "<i>" + esc(der) + "</i>"; }
      else if (cle === "chapo") el.textContent = v;
      else if (cle === "faq") {
        const qr = [...v.matchAll(/^Q\s*:\s*(.+)\n\s*R\s*:\s*(.+)$/gm)], ds = el.querySelectorAll("details");
        qr.forEach((m, i) => { if (ds[i]) { ds[i].querySelector("summary").textContent = m[1]; ds[i].querySelector("p").textContent = m[2]; } });
        if (note && qr.length !== ds.length) { note.textContent = "Question ajoutée ou retirée : elle apparaîtra à l'enregistrement."; note.classList.add("sb-alerte-note"); }
      } else if (cle.startsWith("texte:")) {
        const b = blocs(v), els = elementsTexte(el);
        if (b.length === els.length) b.forEach((x, i) => { els[i].innerHTML = enLigne(x.t); });
        else if (note) { note.textContent = "Paragraphe ou intertitre ajouté ou retiré : la page complète se met à jour à l'enregistrement."; note.classList.add("sb-alerte-note"); }
      }
    };
    const pret = () => {
      doc = cadre.contentDocument; if (!doc || !doc.body) return;
      const attente = document.querySelector("[data-apercu-attente]"); if (attente) attente.hidden = true;
      const st = doc.createElement("style"); st.textContent = STYLE; doc.head.append(st);
      doc.querySelectorAll("details").forEach(x => { if (!x.closest("header, nav")) x.open = true; });
      document.querySelectorAll("[data-champ-form]").forEach(rendre);
    };
    if (cadre.hasAttribute("data-anime")) {  // accueil animé : cadre isolé, pas d'accès à la page depuis l'éditeur
      cadre.addEventListener("load", () => { const a = document.querySelector("[data-apercu-attente]"); if (a) a.hidden = true; });
    } else if (cadre.contentDocument && cadre.contentDocument.readyState === "complete" && cadre.contentDocument.body && cadre.contentDocument.body.childElementCount) pret(); else cadre.addEventListener("load", pret);
    document.querySelectorAll("[data-champ-form]").forEach(champ => {
      const suivre = () => { actif = champ; montrer(champ.dataset.champForm, sousBloc(champ)); };
      champ.addEventListener("focus", suivre); champ.addEventListener("click", suivre); champ.addEventListener("keyup", e => { if (e.key.startsWith("Arrow") || e.key === "Enter") suivre(); });
      champ.addEventListener("input", () => { rendre(champ); if (actif === champ) montrer(champ.dataset.champForm, sousBloc(champ)); });
    });
    document.querySelectorAll("[data-aller-champ]").forEach(bt => bt.addEventListener("click", () => {
      const champ = document.querySelector(`[data-champ-form="${CSS.escape(bt.dataset.allerChamp)}"]`); if (!champ) return;
      const i = champ.value.indexOf(bt.dataset.phrase);
      champ.scrollIntoView({ behavior: "smooth", block: "center" }); champ.focus();
      if (i >= 0) { champ.setSelectionRange(i, i + bt.dataset.phrase.length); const avant = champ.value.slice(0, i); champ.scrollTop = Math.max(0, (avant.split("\n").length - 3) * 24); }
      actif = champ; montrer(champ.dataset.champForm, sousBloc(champ));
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
