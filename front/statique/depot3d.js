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
    bouton.textContent = depot && choisis && choisis < 3 ? 'Envoyer ' + (choisis > 1 ? 'ces vidéos' : 'cette vidéo') : 'Envoyer';
  };

  cases.forEach((c) => {
    const champ = c.querySelector('input');
    champ.addEventListener('change', () => {
      const f = champ.files[0];
      if (!f) return;
      fichiers[c.dataset.tour] = f;
      c.classList.remove('ok', 'ko');
      c.classList.add('choisie');
      c.querySelector('.info').textContent = f.name + ' · ' + taille(f.size);
      const r = c.querySelector('.raisons');
      if (r) r.remove();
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
      c.querySelector('.info').textContent = `Envoi : ${taille(decalage)} sur ${taille(f.size)}`;
    }
    c.classList.remove('envoi', 'choisie');
    c.querySelector('.info').textContent = 'Reçue, contrôle en cours…';
    delete fichiers[tour];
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
        if (r.corps.etat === 'controle' || r.corps.etat === 'en_cours') suivi = setTimeout(tour, 4000);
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
