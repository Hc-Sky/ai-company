// Dépôt 3D : envoi des trois vidéos d'un plateau par morceaux (reprise après coupure), puis suivi du contrôle.
(() => {
  const page = document.getElementById('depot');
  if (!page) return;
  const MORCEAU = Number(page.dataset.morceau) || 8 * 1024 * 1024;
  const bouton = document.getElementById('envoyer');
  const message = document.getElementById('message');
  const plateau = document.getElementById('plateau');
  const longueur = document.getElementById('longueur');
  let longueurs = {};
  try { longueurs = JSON.parse(plateau.dataset.longueurs || '{}'); } catch (e) { longueurs = {}; }
  const cases = [...page.querySelectorAll('.case')];
  const fichiers = {};
  let depot = page.dataset.depot || '';
  let occupe = false;
  let veille = null;
  const DUREE_MIN = Number(page.dataset.dureeMin) || 25;
  const DUREE_MAX = Number(page.dataset.dureeMax) || 120;
  const COTE_MIN = Number(page.dataset.coteMin) || 1080;
  const global = document.getElementById('global');
  const suite = document.getElementById('suite');
  const envoi = { total: 0, fait: 0, debut: 0 }; // pour la barre d'ensemble et le temps restant
  const mmss = (s) => (s >= 60 ? Math.floor(s / 60) + ' min ' + String(Math.round(s % 60)).padStart(2, '0') : Math.round(s) + ' s');

  function etapes(etat) { // plateau → vidéos → envoi → 3D
    const faits = { plateau: !!plateau.value && (!longueur || !!depot || Number(longueur.value) >= 10),
      videos: !!depot || Object.keys(fichiers).length === 3, envoi: etat && etat.etat === 'pret', '3d': etat && etat.chaine && etat.chaine.etat === 'fini' };
    for (const s of page.querySelectorAll('[data-etape]')) s.classList.toggle('fait', !!faits[s.dataset.etape] || (s.dataset.etape === 'videos' && faits.envoi));
  }

  const dire = (texte, genre = 'info') => {
    message.className = 'message vu ' + genre;
    message.innerHTML = texte;
  };
  const taille = (o) => (o / 1048576).toFixed(0) + ' Mo';
  const caseDe = (tour) => cases.find((c) => c.dataset.tour === tour);

  const pret = () => {
    const choisis = Object.keys(fichiers).length;
    const sansLongueur = !depot && longueur && !(Number(longueur.value) >= 10 && Number(longueur.value) <= 150);
    bouton.disabled = occupe || !plateau.value || sansLongueur || choisis === 0 || (!depot && choisis < 3);
    bouton.textContent = depot && choisis && choisis < 3 ? 'Envoyer ' + (choisis > 1 ? 'ces vidéos' : 'cette vidéo')
      : !depot && choisis < 3 ? `Envoyer (${choisis}/3 vidéos)` : 'Envoyer';
    etapes(null);
  };

  // Contrôle immédiat sur le téléphone (durée, définition) : une vidéo trop courte est signalée avant d'être envoyée.
  function verifier(c, f) {
    const video = c.querySelector('.apercu video');
    const badge = c.querySelector('.apercu em');
    if (video.src) URL.revokeObjectURL(video.src);
    return new Promise((fini) => {
      const finir = (raison) => { clearTimeout(attente); fini(raison); };
      const attente = setTimeout(() => finir(null), 8000); // métadonnées illisibles ici : le serveur tranchera
      video.onloadedmetadata = () => {
        c.classList.add('avec-apercu');
        badge.textContent = mmss(video.duration);
        try { video.currentTime = Math.min(1, video.duration / 2); } catch (e) { /* image de départ */ }
        const d = video.duration;
        const cote = Math.min(video.videoWidth || 9999, video.videoHeight || 9999);
        if (d && d < DUREE_MIN) finir(`Trop courte (${Math.round(d)} s) : il faut un tour complet, au moins ${DUREE_MIN} s.`);
        else if (d && d > DUREE_MAX) finir(`Trop longue (${mmss(d)}) : ${DUREE_MAX / 60} min au plus, un seul tour.`);
        else if (cote < COTE_MIN) finir(`Définition trop basse (${cote} px) : filmer en 4K ou 1080p au moins.`);
        else finir(null);
      };
      video.onerror = () => finir(null);
      video.src = URL.createObjectURL(f);
    });
  }

  cases.forEach((c) => {
    const champ = c.querySelector('input');
    champ.addEventListener('change', async () => {
      const f = champ.files[0];
      if (!f) return;
      c.classList.remove('ok', 'ko', 'choisie');
      const r = c.querySelector('.raisons');
      if (r) r.remove();
      c.querySelector('.info').textContent = 'Lecture de la vidéo…';
      delete fichiers[c.dataset.tour];
      pret();
      const raison = await verifier(c, f);
      champ.value = '';
      if (raison) {
        c.classList.add('ko');
        c.querySelector('.info').textContent = 'Toucher pour en choisir une autre';
        const s = document.createElement('span'); s.className = 'raisons'; s.textContent = raison;
        c.querySelector('.info').after(s);
      } else {
        fichiers[c.dataset.tour] = f;
        c.classList.add('choisie');
        c.querySelector('.info').textContent = taille(f.size) + ' · prête à envoyer';
      }
      pret();
    });
  });
  if (plateau.tagName === 'SELECT') {
    plateau.addEventListener('change', () => {
      if (longueurs[plateau.value]) longueur.value = longueurs[plateau.value]; // dernière mesure de ce plateau
      pret();
    });
    longueur.addEventListener('input', pret);
  }

  async function requete(url, options) {
    const r = await fetch(url, { credentials: 'same-origin', ...options });
    let corps = {};
    try { corps = await r.json(); } catch (e) { /* réponse vide ou HTML */ }
    return { statut: r.status, corps };
  }

  async function envoyerTour(tour, f) {
    const c = caseDe(tour);
    const barre = c.querySelector('.barre i');
    c.classList.add('envoi');
    let decalage = 0;
    let essais = 0;
    const avant = await requete('/depot3d/' + encodeURIComponent(depot)).catch(() => null);
    const deja = avant && avant.statut === 200 && avant.corps.videos[tour];
    if (deja && deja.etat === 'envoi' && deja.taille === f.size) decalage = deja.recu; // reprise d'un envoi coupé
    while (decalage < f.size) {
      const fin = Math.min(decalage + MORCEAU, f.size);
      const url = `/depot3d/${encodeURIComponent(depot)}/${tour}?` + new URLSearchParams({ decalage, taille: f.size, nom: f.name });
      let r;
      try {
        r = await requete(url, { method: 'PUT', body: f.slice(decalage, fin), headers: { 'Content-Type': 'application/octet-stream' } });
      } catch (e) {
        r = { statut: 0, corps: {} };
      }
      if (r.statut === 200) {
        decalage = fin;
        essais = 0;
      } else if (r.statut === 409 && typeof r.corps.recu === 'number') {
        decalage = r.corps.recu; // reprise là où le serveur s'est arrêté
      } else if ((r.statut === 0 || r.statut >= 500) && essais < 6) {
        essais += 1;
        c.querySelector('.info').textContent = 'Connexion coupée, nouvel essai…';
        await new Promise((ok) => setTimeout(ok, 2000 * essais));
        continue;
      } else {
        throw new Error(r.corps.erreur || (r.statut === 403 ? 'Session expirée : rechargez la page, puis renvoyez.' : 'Envoi refusé (' + r.statut + ').'));
      }
      barre.style.width = Math.round((100 * decalage) / f.size) + '%';
      ensemble(decalage - (envoi.parTour[tour] || 0), tour);
      c.querySelector('.info').textContent = `Envoi : ${taille(decalage)} sur ${taille(f.size)}`;
    }
    c.classList.remove('envoi', 'choisie');
    c.querySelector('.info').textContent = 'Reçue, contrôle en cours…';
    delete fichiers[tour];
  }

  function ensemble(plus, tour) {
    envoi.parTour[tour] = (envoi.parTour[tour] || 0) + plus;
    envoi.fait += plus;
    const pct = envoi.total ? Math.min(100, Math.round((100 * envoi.fait) / envoi.total)) : 0;
    global.querySelector('[data-pct]').textContent = pct + ' %';
    global.querySelector('.bg i').style.width = pct + '%';
    const ecoule = (Date.now() - envoi.debut) / 1000;
    const debit = envoi.fait / Math.max(ecoule, 1);
    global.querySelector('[data-reste]').textContent = envoi.fait > MORCEAU && debit > 0
      ? `${taille(envoi.fait)} sur ${taille(envoi.total)} · reste ≈ ${mmss((envoi.total - envoi.fait) / debit)}` : `${taille(envoi.total)} à envoyer`;
  }

  function suivreChaine(etat) { // après les vidéos : ce que devient le plateau, jusqu'à la décision de l'équipe
    const ch = etat.chaine || {};
    const v = etat.validation;
    let titre = '';
    let texte = '';
    let genre = '';
    if (v && v.decision === 'valide') { titre = 'Modèle 3D validé ✓'; texte = 'Merci ! Rien d’autre à faire pour ce plateau.'; genre = 'fini'; }
    else if (v && v.decision === 'refuse') { titre = 'Nouvelle prise demandée'; texte = v.motif || ''; genre = 'ko'; }
    else if (ch.etat === 'fini') { titre = 'Modèle 3D prêt'; texte = 'L’équipe le regarde, puis le valide ou demande une nouvelle prise.'; genre = 'fini'; }
    else if (ch.etat === 'en_cours' || ch.etat === 'attente') {
      const n = { photos: 1, modele: 2, web: 3, rendus: 4 }[ch.etape] || 1;
      titre = ch.etat === 'attente' ? 'En file sur le Mac' : `Le Mac calcule le modèle 3D · étape ${n}/4`;
      texte = 'Environ 10 minutes. Vous pouvez fermer cette page.';
    } else if (ch.etat === 'echec' || ch.etat === 'interrompue') { titre = 'Calcul arrêté sur le Mac'; texte = 'L’équipe le relance : rien à refaire de votre côté.'; genre = 'ko'; }
    suite.hidden = !titre;
    suite.className = 'suite ' + genre;
    suite.querySelector('[data-suite-titre]').textContent = titre;
    suite.querySelector('[data-suite-texte]').textContent = texte;
    return ch.etat === 'en_cours' || ch.etat === 'attente';
  }

  function afficher(etat) {
    for (const [tour, v] of Object.entries(etat.videos)) {
      const c = caseDe(tour);
      if (!c || fichiers[tour] || c.classList.contains('envoi')) continue;
      c.classList.toggle('ok', v.etat === 'ok');
      c.classList.toggle('ko', v.etat === 'a_refaire');
      const info = c.querySelector('.info');
      info.textContent = { ok: 'Vidéo validée ✓', a_refaire: 'À refaire : toucher pour la remplacer', controle: 'Reçue, contrôle en cours…', envoi: 'Envoi interrompu : choisir à nouveau la vidéo', absent: 'Toucher pour choisir la vidéo' }[v.etat] || '';
      let r = c.querySelector('.raisons');
      if (v.raisons && v.raisons.length) {
        if (!r) { r = document.createElement('span'); r.className = 'raisons'; info.after(r); }
        r.textContent = v.raisons.join(' ');
      } else if (r) r.remove();
    }
    bouton.hidden = etat.etat === 'pret';
    document.getElementById('ecran').hidden = etat.etat === 'pret';
    etapes(etat);
    if (etat.etat === 'pret') global.hidden = true;
    if (etat.etat === 'pret') dire('<div class="recus">✓</div>Les trois vidéos sont validées. Merci, le plateau part en 3D.', 'ok');
    else if (etat.etat === 'a_refaire') dire('Une vidéo est à refaire : voir la raison sur la case rouge, refilmer ce tour seul, puis Envoyer.', 'ko');
    else if (etat.etat === 'controle') dire('<div class="recus">Reçu ✓</div>Contrôle des vidéos en cours (1 à 2 min). Vous pouvez rester sur cette page.', 'info');
  }

  let suivi = null;
  function suivre() {
    clearTimeout(suivi);
    const tour = async () => {
      const r = await requete('/depot3d/' + encodeURIComponent(depot)).catch(() => null);
      if (r && r.statut === 200) {
        afficher(r.corps);
        const calcul = r.corps.etat === 'pret' && suivreChaine(r.corps);
        if (r.corps.etat === 'controle' || r.corps.etat === 'en_cours') suivi = setTimeout(tour, 4000);
        else if (calcul) suivi = setTimeout(tour, 10000);
      }
    };
    tour();
  }

  bouton.addEventListener('click', async () => {
    occupe = true;
    pret();
    try {
      veille = await navigator.wakeLock?.request('screen');
    } catch (e) { veille = null; }
    try {
      if (!depot) {
        const r = await requete('/depot3d/nouveau', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ plateau: plateau.value, longueur: longueur.value }) });
        if (r.statut !== 200) throw new Error(r.corps.erreur || 'Dépôt refusé (' + r.statut + ').');
        depot = r.corps.id;
        history.replaceState(null, '', '/depot3d?depot=' + encodeURIComponent(depot));
        if (plateau.tagName === 'SELECT') { plateau.disabled = true; longueur.disabled = true; }
      }
      dire('Envoi en cours : garder l\'écran ouvert.', 'info');
      Object.assign(envoi, { total: Object.values(fichiers).reduce((s, f) => s + f.size, 0), fait: 0, debut: Date.now(), parTour: {} });
      global.hidden = false;
      ensemble(0, 'bas');
      for (const tour of ['bas', 'milieu', 'haut']) {
        if (fichiers[tour]) await envoyerTour(tour, fichiers[tour]);
      }
      suivre();
    } catch (e) {
      dire(e.message + ' Rien n\'est perdu : appuyez de nouveau sur Envoyer pour reprendre.', 'ko');
    } finally {
      occupe = false;
      if (veille) veille.release().catch(() => {});
      pret();
    }
  });

  if (depot) suivre();
  pret();
})();
