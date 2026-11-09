// Petits comportements de l'interface, sans dépendance. Aucun script en ligne dans les pages (politique de sécurité).

// Formulaire envoyé dès qu'un fichier est choisi (dépôt de rushs et de références).
document.addEventListener("change", (evenement) => {
  if (evenement.target.matches("[data-envoi-auto]")) evenement.target.form.requestSubmit();
});

// --- À valider : enchaîner les posts au clavier (ordinateur) et d'un geste (téléphone) ---
// Valider reste un clic volontaire sur le bouton : ni raccourci, ni geste. Après chaque décision, la page se replace sur la carte suivante.

const SEUIL_GESTE = 0.33;  // part de la largeur de la carte à parcourir pour déclencher l'action

const revues = () => [...document.querySelectorAll(".revue")];
let courante = null;

function carteCourante() {
  if (!courante || !document.contains(courante)) courante = revues()[0] || null;
  return courante;
}

function choisir(carte) {
  if (!carte) return;
  revues().forEach((c) => c.classList.toggle("courante", c === carte));
  courante = carte;
  carte.scrollIntoView({ block: "start", behavior: "smooth" });
}

function retenirSuivant(carte) {
  const liste = revues();
  const suivante = liste[liste.indexOf(carte) + 1] || liste[liste.indexOf(carte) - 1];
  try { sessionStorage.setItem("post-suivant", suivante ? suivante.id : ""); } catch (e) { /* navigation privée */ }
}

function ouvrirFormulaire(carte, selecteur) {
  const details = carte?.querySelector(selecteur);
  if (!details) return;
  details.open = true;
  details.querySelector("textarea")?.focus();
}

// Toute décision prise sur une carte (bouton, raccourci, geste) : la page suivante se place sur le post d'après.
document.addEventListener("submit", (evenement) => {
  const carte = evenement.target.closest(".revue");
  if (carte) retenirSuivant(carte);
}, true);

document.addEventListener("htmx:afterSettle", () => {
  let id = "";
  try { id = sessionStorage.getItem("post-suivant") || ""; sessionStorage.removeItem("post-suivant"); } catch (e) { /* idem */ }
  const carte = id && document.getElementById(id);
  if (carte) choisir(carte);
});

document.addEventListener("keydown", (evenement) => {
  if (!document.querySelector(".revue") || evenement.metaKey || evenement.ctrlKey || evenement.altKey) return;
  if (evenement.target.closest?.("input, textarea, select, [contenteditable]")) {
    if (evenement.key === "Escape") evenement.target.blur();
    return;
  }
  // Formulaire de refus ouvert : le clavier sert à l'écrire, jamais à agir sur la carte.
  if (document.querySelector(".revue details.refus[open]")) return;
  const carte = carteCourante();
  const liste = revues();
  const actions = {
    j: () => choisir(liste[liste.indexOf(carte) + 1] || carte),
    k: () => choisir(liste[liste.indexOf(carte) - 1] || carte),
    r: () => ouvrirFormulaire(carte, "details.refus:not(.ecart)"),
    e: () => ouvrirFormulaire(carte, "details.ecart"),
  };
  const action = actions[evenement.key.toLowerCase()];
  if (action) {
    evenement.preventDefault();
    action();
  }
});

// Geste sur téléphone : glisser la carte à gauche pour refuser (le motif est demandé). Valider reste un clic.
let geste = null;

document.addEventListener("pointerdown", (evenement) => {
  const carte = evenement.target.closest(".revue");
  if (!carte || evenement.pointerType !== "touch" || carte.classList.contains("en-validation")) return;
  // Pas de geste depuis les médias (carrousel qui défile), les champs ou un formulaire ouvert.
  if (evenement.target.closest(".medias, input, textarea, button, summary, details[open], a, video")) return;
  geste = { carte, x: evenement.clientX, y: evenement.clientY, dx: 0, horizontal: null };
});

document.addEventListener("pointermove", (evenement) => {
  if (!geste) return;
  const dx = evenement.clientX - geste.x;
  const dy = evenement.clientY - geste.y;
  if (geste.horizontal === null && Math.hypot(dx, dy) > 10) geste.horizontal = Math.abs(dx) > Math.abs(dy) * 1.5;
  if (!geste.horizontal) return;
  geste.dx = dx;
  const largeur = geste.carte.offsetWidth;
  geste.carte.classList.add("en-geste");
  geste.carte.style.transform = `translateX(${dx}px) rotate(${dx / largeur * 3}deg)`;
  geste.carte.dataset.geste = Math.abs(dx) > largeur * SEUIL_GESTE ? (dx > 0 ? "" : "refuser") : "";
});

function finirGeste() {
  if (!geste) return;
  const { carte, dx } = geste;
  const action = carte.dataset.geste;
  carte.classList.remove("en-geste");
  carte.style.transform = "";
  carte.dataset.geste = "";
  geste = null;
  if (action === "refuser") ouvrirFormulaire(carte, "details.refus:not(.ecart)");
  if (Math.abs(dx) > 10) courante = carte;
}

document.addEventListener("pointerup", finirGeste);
document.addEventListener("pointercancel", finirGeste);

// Parcours du rapport : flèches gauche et droite pour changer d'étape (hors saisie en cours).
document.addEventListener("keydown", (evenement) => {
  if (evenement.metaKey || evenement.ctrlKey || evenement.altKey || evenement.target.closest?.("input, textarea, select")) return;
  const lien = document.querySelector(evenement.key === "ArrowRight" ? "[data-parcours-suivant]" : evenement.key === "ArrowLeft" ? "[data-parcours-precedent]" : null);
  if (lien) { evenement.preventDefault(); lien.click(); }
});

// « / » place le curseur dans la recherche du menu (hors saisie en cours).
document.addEventListener("keydown", (evenement) => {
  if (evenement.key !== "/" || evenement.metaKey || evenement.ctrlKey || evenement.target.closest?.("input, textarea, select")) return;
  const champ = document.querySelector(".recherche-menu input");
  if (champ && champ.offsetParent !== null) {
    evenement.preventDefault();
    champ.focus();
  }
});

// Nouvelle demande : fichiers à joindre, par clic ou par glisser-déposer.
function afficherPieces(entree) {
  const zone = entree.closest(".depot");
  const liste = zone.querySelector("[data-pieces-liste]");
  const accord = zone.querySelector("[data-pieces-accord]");
  liste.replaceChildren(...[...entree.files].map((fichier) => {
    const ligne = document.createElement("li");
    const taille = fichier.size < 1048576 ? `${Math.max(1, Math.round(fichier.size / 1024))} Ko` : `${(fichier.size / 1048576).toFixed(1).replace(".", ",")} Mio`;
    ligne.textContent = `${fichier.name} · ${taille}`;
    return ligne;
  }));
  liste.hidden = accord.hidden = entree.files.length === 0;
  accord.querySelector("input").required = entree.files.length > 0;
}
document.addEventListener("change", (e) => { if (e.target.matches?.("[data-pieces]")) afficherPieces(e.target); });
for (const type of ["dragover", "dragleave", "drop"]) {
  document.addEventListener(type, (e) => {
    const zone = e.target.closest?.("[data-depot]");
    if (!zone) return;
    e.preventDefault();
    zone.classList.toggle("survol", type === "dragover");
    if (type === "drop" && e.dataTransfer.files.length) {
      const entree = zone.querySelector("[data-pieces]");
      entree.files = e.dataTransfer.files;
      afficherPieces(entree);
    }
  });
}

// Refuser ou écarter : le curseur va directement dans le champ à écrire.
document.addEventListener("toggle", (e) => {
  if (e.target.matches?.("details.refus") && e.target.open) e.target.querySelector("textarea")?.focus();
}, true);

// Alertes : ce qui attend une décision se signale sur toutes les pages, sans jamais changer de page tout seul.
(() => {
  const CLE = "atelier.alertes";
  const TITRE = /^\(\d+\)\s*/;
  let etat = { vus: null, ouvertes: [] };
  try { etat = { ...etat, ...JSON.parse(sessionStorage.getItem(CLE) || "{}") }; } catch (e) { /* navigation privée */ }
  let compte = 0;

  function retenir() { try { sessionStorage.setItem(CLE, JSON.stringify(etat)); } catch (e) { /* navigation privée */ } }

  function afficher() {
    let zone = document.querySelector("#alertes");
    if (!zone) {
      zone = document.createElement("div");
      zone.id = "alertes";
      zone.setAttribute("aria-live", "polite");
      document.body.append(zone);
    }
    const ici = location.pathname;
    etat.ouvertes = etat.ouvertes.filter((a) => a.lien !== ici);
    zone.replaceChildren(...etat.ouvertes.map((alerte) => {
      const carte = document.createElement("div");
      carte.className = "alerte-flottante";
      const texte = document.createElement("span");
      const qui = document.createElement("strong");
      qui.textContent = alerte.identifiant;
      texte.append(qui, " : " + alerte.texte);
      const voir = document.createElement("a");
      voir.className = "btn btn-primaire btn-petit";
      voir.href = alerte.lien;
      voir.textContent = "Voir";
      const fermer = document.createElement("button");
      fermer.type = "button";
      fermer.className = "btn-icone";
      fermer.setAttribute("aria-label", "Masquer");
      fermer.textContent = "×";
      const retirer = () => { etat.ouvertes = etat.ouvertes.filter((a) => a.cle !== alerte.cle); retenir(); afficher(); };
      fermer.addEventListener("click", retirer);
      voir.addEventListener("click", retirer);
      carte.append(texte, voir, fermer);
      return carte;
    }));
    document.title = (compte ? "(" + compte + ") " : "") + document.title.replace(TITRE, "");
  }

  function compteurs(valeurs) {
    for (const [lien, nombre] of Object.entries(valeurs)) {
      const entree = document.querySelector('.nav-lien[href="' + lien + '"]');
      if (!entree) continue;
      let pastille = entree.querySelector(".compteur");
      if (!nombre) { pastille?.remove(); continue; }
      if (!pastille) { pastille = document.createElement("span"); pastille.className = "compteur"; entree.append(pastille); }
      pastille.textContent = nombre;
    }
  }

  async function actualiser() {
    let reponse;
    try { reponse = await fetch("/direct", { credentials: "same-origin" }); } catch (e) { return; }
    if (!reponse.ok) return;
    const direct = await reponse.json();
    compte = direct.attentes.length;
    compteurs({ "/a-valider": direct.nb_a_valider, "/lecons": direct.nb_lecons, "/calendrier": direct.nb_actifs, "/bilan": direct.nb_rapport, "/demande": direct.nb_nina });
    // À la première lecture, l'existant est seulement compté : seul ce qui arrive ensuite fait une alerte.
    const cles = direct.attentes.map((a) => a.cle);
    if (etat.vus === null) etat.vus = cles;
    for (const attente of direct.attentes) {
      if (!etat.vus.includes(attente.cle) && attente.lien !== location.pathname) etat.ouvertes.push(attente);
    }
    etat.vus = cles;
    etat.ouvertes = etat.ouvertes.filter((a) => cles.includes(a.cle));
    retenir();
    afficher();
  }

  document.addEventListener("DOMContentLoaded", () => { actualiser(); setInterval(actualiser, 8000); });
  document.addEventListener("htmx:afterSettle", afficher);
})();
