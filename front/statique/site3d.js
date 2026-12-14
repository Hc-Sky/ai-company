// Plateaux en 3D (/site/3d) : la page suit en direct l'envoi du labo et la chaîne 3D (/site/3d/direct), sans rechargement.
// Toutes les 2 s pendant un envoi ou un calcul, toutes les 5 s sinon ; chrono à la seconde. Quand l'état d'un dépôt change
// de nature (calcul fini, nouveau dépôt, vidéos prêtes), sa carte est remplacée par celle du serveur, boutons compris.
(() => {
  const ORDRE = ['photos', 'modele', 'web', 'rendus'];
  const TITRES = { photos: 'Photos tirées des vidéos', modele: 'Object Capture assemble le modèle 3D', web: 'Fichiers web et AR', rendus: 'Rendus dans les décors La Belle Table' };
  const NOMS = { creme: 'Crème', yacht: 'Yacht', riviera: 'Riviera' };
  const ARC = 94.25;
  let minuterie = null;
  let lance = false; // une seule boucle, même si htmx rappelle demarrer()
  let chrono = null;
  let decalage = 0; // horloge du serveur moins celle du navigateur
  let ANGLES = [{ cle: 'trois-quarts', titre: 'Trois-quarts' }];
  const etats = {}; // dernier état connu de chaque dépôt (angles calculés pour la visionneuse)

  const page = () => document.querySelector('[data-p3d]');
  const secondes = (iso) => (iso ? (Date.now() + decalage - Date.parse(iso)) / 1000 : 0);
  const duree = (s) => {
    s = Math.max(0, Math.round(s));
    return s >= 60 ? `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')}` : `${s} s`;
  };

  function signature(d) {
    // Ce qui change la structure de la carte (boutons, blocs) : on la recharge alors du serveur.
    const actif = ['attente', 'en_cours'].includes(d.chaine.etat);
    return [d.etat, actif ? 'actif' : d.chaine.etat, d.validation, d.chaine.etapes.photos.etat === 'fini'].join('|');
  }

  async function remplacer(ids) {
    const r = await fetch('/site/3d', { credentials: 'same-origin' });
    if (!r.ok) return;
    const neuf = new DOMParser().parseFromString(await r.text(), 'text/html');
    const liste = page();
    const source = neuf.querySelector('[data-p3d]');
    if (!liste || !source) return;
    for (const id of ids) {
      const venue = source.querySelector('#d-' + CSS.escape(id));
      const ici = liste.querySelector('#d-' + CSS.escape(id));
      if (!venue) continue;
      if (ici) {
        const fini = ici.dataset.chaine && ['attente', 'en_cours'].includes(ici.dataset.chaine) && venue.dataset.chaine === 'fini';
        ici.replaceWith(venue);
        if (fini) venue.classList.add('p3d-fini-flash');
      } else {
        liste.querySelector('[data-vide]')?.remove();
        liste.prepend(venue); // nouveau dépôt du labo
      }
      if (window.htmx) window.htmx.process(venue);
    }
  }

  function envoi(carte, d) {
    for (const [tour, v] of Object.entries(d.videos)) {
      const li = carte.querySelector(`.p3d-envoi [data-tour="${tour}"]`);
      if (!li) continue;
      const pct = v.taille ? Math.round((100 * v.recu) / v.taille) : 0;
      li.className = 'e-' + v.etat;
      li.querySelector('.p3d-jauge i').style.width = (['ok', 'controle', 'a_refaire'].includes(v.etat) ? 100 : pct) + '%';
      li.querySelector('[data-texte]').textContent = { absent: 'en attente', envoi: pct + ' %', controle: 'contrôle…', ok: 'validée ✓', a_refaire: 'à refaire' }[v.etat] || '';
    }
  }

  function chaine(carte, d, typiques) {
    const c = d.chaine;
    const actif = ['attente', 'en_cours'].includes(c.etat);
    carte.classList.toggle('p3d-actif', actif);
    for (const cle of ORDRE) {
      const noeud = carte.querySelector(`.p3d-noeud[data-cle="${cle}"]`);
      if (!noeud) continue;
      const e = c.etapes[cle] || {};
      const etat = e.etat || 'attente';
      const pct = d.avancement[cle];
      noeud.className = `p3d-noeud n-${etat}` + (etat === 'en_cours' && pct === null ? ' sans-pct' : '');
      noeud.querySelector('.arc').style.strokeDashoffset = etat === 'fini' ? 0 : ARC * (1 - (pct || 0) / 100);
      noeud.querySelector('[data-pct]').textContent = pct === null ? '' : pct + '%';
      const texte = noeud.querySelector('[data-duree]');
      if (e.secondes) texte.textContent = duree(e.secondes);
      else if (etat === 'en_cours') texte.dataset.depuis = e.debut || '';
      else texte.textContent = '';
    }
    const direct = carte.querySelector('[data-direct]');
    if (direct) {
      direct.hidden = !actif;
      // Avancement total pondéré par les durées habituelles ; temps restant estimé sur l'étape en cours.
      const total = ORDRE.reduce((s, k) => s + typiques[k], 0);
      let fait = 0;
      let reste = 0;
      for (const k of ORDRE) {
        const e = c.etapes[k] || {};
        if (e.etat === 'fini') fait += typiques[k];
        else if (k === c.etape) {
          const p = d.avancement[k] === null ? 50 : d.avancement[k];
          fait += (typiques[k] * p) / 100;
          const ecoule = secondes(e.debut);
          // Object Capture n'avance pas régulièrement : moyenne entre l'extrapolation et la durée habituelle, pour un reste plus stable.
          const habituel = Math.max(typiques[k] - ecoule, (typiques[k] * (100 - p)) / 100);
          reste += p > 5 ? ((ecoule * (100 - p)) / p + habituel) / 2 : habituel;
        } else reste += typiques[k];
      }
      direct.querySelector('[data-total]').style.width = (c.etat === 'attente' ? 2 : Math.max(3, (100 * fait) / total)) + '%';
      const rang = ORDRE.indexOf(c.etape) + 1;
      direct.querySelector('[data-ligne]').textContent = c.etat === 'attente' ? 'En file d’attente derrière un autre plateau'
        : `Étape ${rang}/4 · ${TITRES[c.etape] || ''}` + (d.avancement[c.etape] ? ` · ${d.avancement[c.etape]} %` : '');
      direct.dataset.debut = c.debut || '';
      direct.dataset.reste = c.etat === 'en_cours' ? String(Math.round(reste)) : '';
      direct.dataset.lu = String(Date.now());
    }
    const mosaique = carte.querySelector('[data-mosaique]');
    if (mosaique) {
      mosaique.classList.toggle('p3d-balaye', c.etat === 'en_cours' && c.etape === 'modele');
      const legende = mosaique.querySelector('[data-legende]');
      if (legende) legende.textContent = c.etape === 'modele' && c.etat === 'en_cours' ? `Object Capture assemble ${d.photos} photos · ${d.avancement.modele || 0} %` : `${d.photos} photos tirées des vidéos`;
    }
    for (const fig of carte.querySelectorAll('[data-rendu]')) {
      const amb = fig.dataset.rendu;
      const pret = d.rendus.includes(amb);
      const enCours = c.etat === 'en_cours' && c.etape === 'rendus' && !pret && d.rendus.length === ['creme', 'yacht', 'riviera'].indexOf(amb);
      fig.classList.toggle('en-cours', enCours);
      const texte = fig.querySelector('[data-rendu-texte]');
      if (texte) texte.textContent = enCours ? `Rendu ${NOMS[amb]}…` : 'En attente';
      if (pret && !fig.querySelector('img')) {
        const img = new Image();
        img.alt = 'Rendu ' + NOMS[amb];
        img.dataset.neuf = '1';
        img.onload = () => requestAnimationFrame(() => img.classList.add('charge'));
        img.src = `/site/3d/${encodeURIComponent(d.id)}/${amb}.png?v=${Date.now()}`;
        fig.querySelector('.p3d-cadre').prepend(img);
        fig.classList.replace('r-vide', 'r-pret');
      }
    }
  }

  function tic() {
    // Chrono : temps écoulé depuis le début du calcul et reste estimé, à la seconde.
    for (const direct of document.querySelectorAll('[data-direct]:not([hidden])')) {
      const sortie = direct.querySelector('[data-chrono]');
      if (!direct.dataset.debut) { sortie.textContent = ''; continue; }
      const reste = direct.dataset.reste ? Number(direct.dataset.reste) - (Date.now() - Number(direct.dataset.lu)) / 1000 : null;
      sortie.textContent = duree(secondes(direct.dataset.debut)) + (reste !== null ? ` · reste ≈ ${duree(Math.max(reste, 5))}` : '');
    }
    for (const texte of document.querySelectorAll('.p3d-noeud.n-en_cours [data-duree]')) {
      if (texte.dataset.depuis) texte.textContent = duree(secondes(texte.dataset.depuis));
    }
  }

  async function actualiser() {
    clearTimeout(minuterie);
    if (!page()) return arreter();
    let donnees = null;
    try {
      const r = await fetch('/site/3d/direct', { credentials: 'same-origin' });
      if (r.ok) donnees = await r.json();
    } catch (e) { donnees = null; }
    let actif = false;
    if (donnees && page()) {
      decalage = Date.parse(donnees.maintenant) - Date.now();
      ANGLES = donnees.angles || ANGLES;
      for (const d of donnees.depots) etats[d.id] = d;
      const aRecharger = [];
      for (const d of donnees.depots) {
        const carte = document.getElementById('d-' + d.id);
        const sig = signature(d);
        if (!carte || (carte.dataset.sig && carte.dataset.sig !== sig)) aRecharger.push(d.id);
        if (carte) {
          carte.dataset.sig = sig;
          envoi(carte, d);
          chaine(carte, d, donnees.typiques);
        }
        actif = actif || Object.values(d.angles || {}).some((e) => ['attente', 'en_cours'].includes(e)) || ['attente', 'en_cours'].includes(d.chaine.etat) || !['pret'].includes(d.etat) && Object.values(d.videos).some((v) => ['envoi', 'controle'].includes(v.etat));
      }
      if (aRecharger.length) await remplacer(aRecharger).catch(() => {});
      visionneuse.actualiser();
      for (const d of donnees.depots) {
        const carte = document.getElementById('d-' + d.id);
        if (carte && !carte.dataset.sig) { carte.dataset.sig = signature(d); chaine(carte, d, donnees.typiques); envoi(carte, d); }
      }
    }
    minuterie = setTimeout(actualiser, actif ? 2000 : 5000); // au repos : un nouveau dépôt du labo apparaît en 5 s
  }

  function arreter() {
    clearTimeout(minuterie);
    clearInterval(chrono);
    minuterie = chrono = null;
    lance = false;
  }

  function demarrer() {
    if (!page()) return arreter();
    if (lance) return;
    lance = true;
    chrono = setInterval(tic, 1000);
    actualiser();
  }

  // --- Visionneuse : un clic sur un rendu ou une photo l'affiche en grand, sans quitter la page. Flèches, clavier (← → Échap),
  // balayage au doigt ; pour un rendu, les autres angles de vue, calculés à la demande sur le Mac (≈ 1 min chacun). ---
  const nomRendu = (amb, angle) => (angle === 'trois-quarts' ? `${amb}.png` : `${amb}-${angle}.png`);
  const icone = (nom) => `<svg class="icone" aria-hidden="true"><use href="#i-${nom}"></use></svg>`;
  const visionneuse = (() => {
    let el = null;
    let items = [];
    let rang = 0;
    let angle = 'trois-quarts';
    let retourFocus = null;
    let depart = null;

    function construire() {
      el = document.createElement('div');
      el.className = 'p3d-vis';
      el.hidden = true;
      el.setAttribute('role', 'dialog');
      el.setAttribute('aria-modal', 'true');
      el.setAttribute('aria-label', 'Aperçu');
      el.innerHTML = `
        <div class="p3d-vis-haut"><span class="p3d-vis-compte"></span>
          <span class="p3d-vis-outils"><a class="p3d-vis-dl" hx-boost="false" download>${icone('download-simple')}<span>Télécharger</span></a>
          <button type="button" class="p3d-vis-fermer" aria-label="Fermer">${icone('x')}</button></span></div>
        <div class="p3d-vis-centre">
          <img class="p3d-vis-img" alt="">
          <span class="p3d-vis-attente" hidden><span class="p3d-spin"></span><span data-attente>Rendu en cours sur le Mac…</span></span>
          <button type="button" class="p3d-vis-fleche p3d-vis-prec" aria-label="Image précédente">${icone('caret-left')}</button>
          <button type="button" class="p3d-vis-fleche p3d-vis-suiv" aria-label="Image suivante">${icone('caret-right')}</button>
        </div>
        <div class="p3d-vis-bas"><p class="p3d-vis-legende"></p><div class="p3d-vis-angles" role="group" aria-label="Angle de vue"></div><p class="p3d-vis-note"></p></div>`;
      document.body.append(el);
      el.querySelector('.p3d-vis-fermer').addEventListener('click', fermer);
      el.querySelector('.p3d-vis-prec').addEventListener('click', () => aller(-1));
      el.querySelector('.p3d-vis-suiv').addEventListener('click', () => aller(1));
      el.addEventListener('click', (e) => { if (e.target === el || e.target.classList.contains('p3d-vis-centre')) fermer(); });
      el.addEventListener('touchstart', (e) => { depart = e.touches[0].clientX; }, { passive: true });
      el.addEventListener('touchend', (e) => {
        if (depart === null) return;
        const dx = e.changedTouches[0].clientX - depart;
        depart = null;
        if (Math.abs(dx) > 50) aller(dx < 0 ? 1 : -1);
      });
      el.querySelector('.p3d-vis-img').addEventListener('load', (e) => e.target.classList.remove('change'));
      el.querySelector('.p3d-vis-angles').addEventListener('click', (e) => {
        const b = e.target.closest('button[data-angle]');
        if (b) choisirAngle(b.dataset.angle);
      });
    }

    function ouvrir(lien) {
      if (!el) construire();
      const groupe = lien.dataset.visionneuse;
      items = [...document.querySelectorAll(`[data-visionneuse="${CSS.escape(groupe)}"]`)].filter((a) => a.querySelector('img') || a.closest('.r-pret'))
        .map((a) => ({ src: a.getAttribute('href'), legende: a.dataset.titre || '', amb: a.closest('[data-rendu]')?.dataset.rendu || null,
          depot: a.closest('.p3d-carte')?.dataset.id || null }));
      rang = Math.max(0, items.findIndex((i) => i.src === lien.getAttribute('href')));
      retourFocus = document.activeElement;
      el.hidden = false;
      document.documentElement.style.overflow = 'hidden';
      afficher();
      el.querySelector('.p3d-vis-fermer').focus();
    }

    function fermer() {
      if (!el || el.hidden) return;
      el.hidden = true;
      document.documentElement.style.overflow = '';
      if (retourFocus) retourFocus.focus();
    }

    function aller(pas) {
      if (items.length < 2) return;
      rang = (rang + pas + items.length) % items.length;
      afficher();
    }

    function etatAngle(item, cle) {
      return ((etats[item.depot] || {}).angles || {})[nomRendu(item.amb, cle)] || (cle === 'trois-quarts' ? 'fini' : null);
    }

    function afficher() {
      const item = items[rang];
      if (!item) return fermer();
      if (item.amb && !etatAngle(item, angle)) angle = 'trois-quarts';
      const etat = item.amb ? etatAngle(item, angle) : 'fini';
      const src = item.amb ? `/site/3d/${encodeURIComponent(item.depot)}/${nomRendu(item.amb, angle)}` : item.src;
      const pret = !item.amb || etatAngle(item, angle) === 'fini';
      const img = el.querySelector('.p3d-vis-img');
      el.querySelector('.p3d-vis-attente').hidden = pret;
      el.querySelector('.p3d-vis-attente .p3d-spin').hidden = etat === 'echec';
      el.querySelector('[data-attente]').textContent = etat === 'echec' ? 'Ce rendu a échoué : cliquer sur l’angle pour le relancer.'
        : etat === 'en_cours' ? 'Rendu en cours sur le Mac (≈ 1 min)…' : 'En file d’attente sur le Mac…';
      img.style.visibility = pret ? '' : 'hidden';
      if (pret && img.getAttribute('src') !== src) {
        img.classList.add('change');
        img.src = src;
      }
      img.alt = item.legende;
      const dl = el.querySelector('.p3d-vis-dl');
      dl.href = src + (src.includes('?') ? '&' : '?') + 'telecharger=1';
      dl.hidden = !pret;
      el.querySelector('.p3d-vis-compte').textContent = items.length > 1 ? `${rang + 1} / ${items.length}` : '';
      const titreAngle = (ANGLES.find((a) => a.cle === angle) || {}).titre || '';
      el.querySelector('.p3d-vis-legende').textContent = item.legende + (item.amb && angle !== 'trois-quarts' ? ` · ${titreAngle}` : '');
      for (const b of el.querySelectorAll('.p3d-vis-fleche')) b.hidden = items.length < 2;
      const zone = el.querySelector('.p3d-vis-angles');
      const note = el.querySelector('.p3d-vis-note');
      zone.hidden = !item.amb;
      note.textContent = '';
      if (item.amb) {
        zone.innerHTML = ANGLES.map((a) => {
          const e = etatAngle(item, a.cle);
          const classe = e === 'fini' ? '' : e ? `a-${e}` : 'a-calculer';
          return `<button type="button" data-angle="${a.cle}" class="${classe}" aria-pressed="${a.cle === angle}" title="${e === 'fini' ? '' : 'Calculer ce rendu sur le Mac (≈ 1 min)'}">${a.titre}</button>`;
        }).join('');
        const attente = ANGLES.some((a) => ['attente', 'en_cours'].includes(etatAngle(item, a.cle)));
        note.textContent = attente ? 'Rendu en cours sur le Mac : il s’affiche dès qu’il est prêt.' : 'Les angles en pointillé se calculent au clic (≈ 1 min chacun).';
      }
    }

    async function choisirAngle(cle) {
      const item = items[rang];
      if (!item || !item.amb) return;
      angle = cle;
      const e = etatAngle(item, cle);
      if (e !== 'fini' && !['attente', 'en_cours'].includes(e)) {
        const r = await fetch(`/site/3d/${encodeURIComponent(item.depot)}/angle`, { method: 'POST', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ ambiance: item.amb, angle: cle }) }).catch(() => null);
        const corps = r ? await r.json().catch(() => ({})) : {};
        if (r && r.ok) {
          etats[item.depot] = { ...(etats[item.depot] || {}), angles: { ...((etats[item.depot] || {}).angles || {}), [nomRendu(item.amb, cle)]: corps.etat } };
          actualiser(); // suivi rapproché jusqu'à la fin du rendu
        } else {
          el.querySelector('.p3d-vis-note').textContent = corps.erreur || 'Rendu refusé : rechargez la page.';
          return;
        }
      }
      afficher();
    }

    document.addEventListener('click', (e) => {
      const lien = e.target.closest('[data-visionneuse]');
      if (!lien || e.metaKey || e.ctrlKey || e.shiftKey) return; // Cmd/Ctrl-clic : nouvel onglet, comme avant
      if (!lien.querySelector('img') && !lien.closest('.r-pret')) { e.preventDefault(); return; }
      e.preventDefault();
      e.stopPropagation(); // ni HTMX ni navigation : l'aperçu reste dans la page
      ouvrir(lien);
    }, true);
    document.addEventListener('keydown', (e) => {
      if (!el || el.hidden) return;
      if (e.key === 'Escape') fermer();
      else if (e.key === 'ArrowRight') aller(1);
      else if (e.key === 'ArrowLeft') aller(-1);
      else if (e.key === 'Tab') { // le focus reste dans la visionneuse
        const f = [...el.querySelectorAll('button:not([hidden]), a[href]:not([hidden])')].filter((x) => x.offsetParent);
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
    });
    document.addEventListener('htmx:beforeSwap', fermer);
    return { actualiser: () => { if (el && !el.hidden) afficher(); } };
  })();

  // --- Décision : « Demander une nouvelle prise » ouvre le panneau ; les motifs cliqués remplissent le message au labo. ---
  document.addEventListener('click', (e) => {
    const ouvrirRefus = e.target.closest('[data-ouvrir-refus]');
    const fermerRefus = e.target.closest('[data-fermer-refus]');
    const motif = e.target.closest('[data-motif]');
    if (ouvrirRefus || fermerRefus) {
      const decision = (ouvrirRefus || fermerRefus).closest('[data-decision]');
      const panneau = decision.querySelector('.p3d-refus');
      const bouton = decision.querySelector('[data-ouvrir-refus]');
      const ouvert = ouvrirRefus ? panneau.hidden : false;
      panneau.hidden = !ouvert;
      bouton.setAttribute('aria-expanded', String(ouvert));
      if (ouvert) panneau.querySelector('textarea').focus({ preventScroll: true });
      if (ouvert) panneau.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    if (motif) {
      const zone = motif.closest('form').querySelector('textarea');
      const actif = motif.getAttribute('aria-pressed') !== 'true';
      motif.setAttribute('aria-pressed', String(actif));
      const choisis = [...motif.closest('.p3d-motifs').querySelectorAll('[aria-pressed="true"]')].map((b) => b.dataset.motif);
      const libre = zone.dataset.libre || '';
      zone.value = choisis.join(', ') + (choisis.length && libre ? ' — ' : '') + libre;
    }
  });
  document.addEventListener('input', (e) => {
    // Texte libre après les motifs choisis : gardé à part pour que cocher/décocher un motif ne l'efface pas.
    if (!e.target.matches('.p3d-refus textarea')) return;
    const choisis = [...e.target.closest('form').querySelectorAll('[data-motif][aria-pressed="true"]')].map((b) => b.dataset.motif).join(', ');
    const v = e.target.value;
    e.target.dataset.libre = choisis && v.startsWith(choisis) ? v.slice(choisis.length).replace(/^\s*—\s*/, '') : v;
  });

  document.addEventListener('DOMContentLoaded', demarrer);
  document.addEventListener('htmx:afterSettle', demarrer);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && page()) actualiser(); });
})();
