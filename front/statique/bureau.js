// Relie le moteur Pixel Agents (interface/src/office.ts) à la page Agents : états réels de Paperclip, bulles, fiches.
(() => {
  // Rôle et prénom viennent du serveur, seule source de ces libellés.
  const equipe = () => { try { return JSON.parse(document.querySelector("[data-equipe]")?.dataset.equipe || "{}"); } catch (erreur) { return {}; } };
  window.atelier = {
    displayRole: (agent) => equipe()[agent?.name || agent]?.role || "",
    displayName: (agent) => equipe()[agent?.name || agent]?.prenom || agent?.name || agent,
    selectMission: (id) => { location.href = "/missions/" + encodeURIComponent(id); },
  };

  let dernier = null;
  let enLigne = false;

  let suiviPose = false;
  let silence = false;
  function annoncer() {
    if (dernier) window.dispatchEvent(new CustomEvent("atelier:snapshot", { detail: { snapshot: dernier, online: enLigne } }));
    // Arrivée depuis une mission : l'agent concerné est mis en avant, sans ouvrir sa fiche.
    const suivi = document.querySelector("[data-agent-suivi]")?.dataset.agentSuivi;
    if (suivi && dernier && !suiviPose && window.atelierOffice) {
      suiviPose = true; silence = true;
      window.atelierOffice.showAgent(suivi);
      silence = false;
    }
  }

  async function actualiser() {
    try {
      const reponse = await fetch("/agents/etat", { credentials: "same-origin" });
      if (!reponse.ok) throw new Error("indisponible");
      dernier = await reponse.json();
      enLigne = true;
    } catch (erreur) {
      enLigne = false;
    }
    annoncer();
  }

  function actionEnCours(items) {
    const derniere = [...items].reverse().find((i) => i.kind === "action" || i.kind === "message");
    if (!derniere) return "";
    const phrase = derniere.text.split(/(?<=[.!?:])\s/)[0];
    return phrase.length > 70 ? phrase.slice(0, 69) + "…" : phrase;
  }

  // Bulle réelle au-dessus d'un agent au travail ; aucune bulle au repos.
  let bullesOccupees = false;
  async function actualiserBulles() {
    if (bullesOccupees || !dernier || !window.atelierOffice?.setBubble) return;
    bullesOccupees = true;
    try {
      for (const agent of dernier.agents) {
        const auTravail = enLigne && agent.live_runs.some((r) => r.status === "running");
        if (!auTravail) { window.atelierOffice.setBubble(agent.id, ""); continue; }
        try {
          const reponse = await fetch("/agents/" + encodeURIComponent(agent.id) + "/activite", { credentials: "same-origin" });
          if (reponse.ok) window.atelierOffice.setBubble(agent.id, actionEnCours((await reponse.json()).items) || "Démarre son travail");
        } catch (erreur) { /* la bulle attendra le prochain passage */ }
      }
    } finally { bullesOccupees = false; }
  }

  // La fiche s'ouvre par-dessus le bureau, sans recharger la page : les personnages gardent leur place.
  function ouvrirFiche(id) {
    window.htmx.ajax("GET", "/agents/" + encodeURIComponent(id), { target: "#fiche-agent", select: "#detail", swap: "innerHTML" });
  }
  function fermerFiche() {
    document.querySelector("#fiche-agent").replaceChildren();
    window.atelierOffice?.clearFocus?.();
    document.querySelectorAll(".office-pin.selected").forEach((p) => p.classList.remove("selected"));
  }
  // Une actualisation du bureau resélectionne l'agent suivi (scroll à false) : seul un vrai clic ouvre la fiche.
  window.addEventListener("atelier:agent", (e) => { if (e.detail.scroll !== false && !silence) ouvrirFiche(e.detail.id); });
  document.addEventListener("click", (e) => {
    const lienAgent = e.target.closest?.("[data-agent]");
    if (lienAgent) { e.preventDefault(); window.atelierOffice?.showAgent(lienAgent.dataset.agent); return; }
    if (e.target.closest?.('#fiche-agent .modale-voile, #fiche-agent .btn-icone[aria-label="Fermer"]')) { e.preventDefault(); fermerFiche(); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && document.querySelector("#fiche-agent")?.children.length) fermerFiche(); });

  document.addEventListener("DOMContentLoaded", () => {
    actualiser();
    setInterval(actualiser, 5000);
    setInterval(actualiserBulles, 4000);
  });
})();
