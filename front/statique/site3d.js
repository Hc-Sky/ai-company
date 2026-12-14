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
        actif = actif || ['attente', 'en_cours'].includes(d.chaine.etat) || !['pret'].includes(d.etat) && Object.values(d.videos).some((v) => ['envoi', 'controle'].includes(v.etat));
      }
      if (aRecharger.length) await remplacer(aRecharger).catch(() => {});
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

  document.addEventListener('DOMContentLoaded', demarrer);
  document.addEventListener('htmx:afterSettle', demarrer);
  document.addEventListener('visibilitychange', () => { if (!document.hidden && page()) actualiser(); });
})();
