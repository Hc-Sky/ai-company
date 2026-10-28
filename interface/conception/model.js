/**
 * Modèle local de conception. Le contenu initial est un scénario illustratif :
 * aucune recherche, mesure SEO ou action externe n'est exécutée ici.
 */
const STAGES = new Set(['brief', 'analysis', 'structure', 'review', 'ready']);
const TABS = new Set(['brief', 'map', 'keywords', 'sources', 'versions', 'review']);
const PRIORITIES = new Set(['haute', 'moyenne', 'basse']);
const clone = (value) => JSON.parse(JSON.stringify(value));
const isRecord = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const isText = (value, max = 12000) => typeof value === 'string' && value.length <= max;
const requiredText = (value, max = 12000) => isText(value, max) && value.trim().length > 0;
const pageById = (pages, pageId) => {
  const page = pages.find((item) => item.id === pageId);
  if (!page) throw new Error('Cette page n’existe plus. Sélectionnez une page de la version actuelle.');
  return page;
};

function checkPages(pages, sourceIds) {
  if (!Array.isArray(pages) || !pages.length || pages.length > 250) throw new Error('L’arborescence doit contenir entre 1 et 250 pages.');
  const ids = new Set();
  const paths = new Set();
  for (const page of pages) {
    if (!isRecord(page) || !requiredText(page.id, 120) || ids.has(page.id)) throw new Error('Chaque page doit avoir un identifiant unique.');
    ids.add(page.id);
    if (!requiredText(page.title, 240)) throw new Error('Donnez un titre à chaque page.');
    if (!isText(page.path, 500) || !/^\/(?:[a-z0-9-]+\/)*[a-z0-9-]*$/.test(page.path)) throw new Error('Utilisez une adresse de page comme /plateaux/entreprises, sans espace.');
    if (paths.has(page.path)) throw new Error('Deux pages ne peuvent pas avoir la même adresse.');
    paths.add(page.path);
    if (!isText(page.description) || !isText(page.intent, 500) || !isText(page.query, 500) || !PRIORITIES.has(page.priority)) throw new Error('Une page contient des informations incomplètes.');
    if (!Array.isArray(page.sections) || page.sections.length > 40 || !page.sections.every((item) => requiredText(item, 2000))) throw new Error('Les sections doivent être une liste de titres.');
    if (!Array.isArray(page.sourceIds) || !page.sourceIds.every((id) => sourceIds.has(id))) throw new Error('Une page cite une source inconnue.');
    if (!(page.parentId === null || requiredText(page.parentId, 120))) throw new Error('Une page doit être rattachée à une page parente.');
  }
  const roots = pages.filter((page) => page.parentId === null);
  if (roots.length !== 1 || roots[0].id !== 'home' || roots[0].path !== '/') throw new Error('L’accueil doit rester l’unique racine, avec l’adresse /.');
  for (const page of pages) {
    const visited = new Set([page.id]);
    let parentId = page.parentId;
    while (parentId !== null) {
      if (visited.has(parentId)) throw new Error('Ce déplacement créerait une boucle : une page ne peut pas dépendre d’elle-même ou de l’un de ses enfants.');
      visited.add(parentId);
      const parent = pages.find((item) => item.id === parentId);
      if (!parent) throw new Error('La page parente choisie n’existe pas.');
      parentId = parent.parentId;
    }
  }
}

function checkState(state) {
  if (!isRecord(state) || state.schema !== 1 || !isRecord(state.brief) || !STAGES.has(state.stage) || !TABS.has(state.activeTab)) throw new Error('La sauvegarde du prototype est incompatible.');
  if (!Array.isArray(state.sources) || !state.sources.length || state.sources.length > 250) throw new Error('Les sources de la sauvegarde sont invalides.');
  const sourceIds = new Set();
  for (const source of state.sources) {
    if (!isRecord(source) || !requiredText(source.id, 120) || sourceIds.has(source.id) || !requiredText(source.title, 500) || !['user', 'hypothesis'].includes(source.type) || !isText(source.detail)) throw new Error('Une source de la sauvegarde est invalide.');
    if (source.url !== null && source.url !== undefined && (!isText(source.url, 2000) || !/^https?:\/\//i.test(source.url))) throw new Error('Une adresse de source est invalide.');
    sourceIds.add(source.id);
  }
  if (!Array.isArray(state.versions) || !state.versions.length || state.versions.length > 250) throw new Error('L’historique de versions est invalide.');
  const versionIds = new Set();
  let previousNumber = 0;
  for (const version of state.versions) {
    if (!isRecord(version) || !requiredText(version.id, 120) || versionIds.has(version.id) || !Number.isInteger(version.number) || version.number <= previousNumber || typeof version.accepted !== 'boolean' || !requiredText(version.label, 500) || !requiredText(version.createdAt, 100) || !Number.isFinite(Date.parse(version.createdAt))) throw new Error('Une version de la sauvegarde est invalide.');
    versionIds.add(version.id);
    previousNumber = version.number;
    checkPages(version.pages, sourceIds);
  }
  if (!versionIds.has(state.currentVersionId)) throw new Error('La version actuelle est introuvable.');
  const current = state.versions.find((version) => version.id === state.currentVersionId);
  if (state.selectedPageId !== null && !current.pages.some((page) => page.id === state.selectedPageId)) throw new Error('La page sélectionnée est introuvable.');
  if (!Array.isArray(state.messages) || state.messages.length > 1000 || !state.messages.every(isRecord)) throw new Error('La conversation enregistrée est invalide.');
  if (state.pendingProposal !== null) checkProposal(state, state.pendingProposal, false);
}

/** Safe localStorage gate. Does not repair an invalid history or silently lose work. */
export function validateState(value) {
  try { checkState(value); return true; } catch { return false; }
}

export function createInitialState() {
  const sourceIds = ['context-lbt', 'demo-hypothesis'];
  const page = (id, parentId, title, path, intent, query, priority, description, sections) => ({ id, parentId, title, path, intent, query, priority, description, sections, sourceIds: [...sourceIds] });
  return {
    schema: 1,
    brief: {
      company: 'La Belle Table',
      goal: 'Explorer une arborescence pour les plateaux traiteur, les séminaires et la livraison à bord.',
      audience: 'Responsables d’événements, entreprises et organisateurs à bord de yachts — hypothèse de travail.',
      scope: 'Structure éditoriale du site, en français.',
      language: 'Français',
      site: '',
      note: 'Scénario de démonstration. Les pages et requêtes sont des suggestions illustratives, sans recherche web ni volume mesuré.'
    },
    stage: 'brief', selectedPageId: 'home', activeTab: 'map',
    sources: [
      { id: 'context-lbt', title: 'Contexte fourni par l’utilisateur', type: 'user', detail: 'La Belle Table propose des plateaux traiteur et des prestations pour les événements, les séminaires et à bord de yachts. Ce contexte n’est pas un audit du site.', url: null },
      { id: 'demo-hypothesis', title: 'Hypothèses de la maquette', type: 'hypothesis', detail: 'Intitulés de pages, requêtes, intentions et priorités inventés pour tester l’interface. Aucune donnée de trafic, de positionnement ou de volume de recherche n’est disponible.', url: null }
    ],
    versions: [{
      id: 'v1', number: 1, createdAt: new Date().toISOString(), label: 'Première proposition illustrative', accepted: false,
      pages: [
        page('home', null, 'La Belle Table', '/', 'Découvrir les offres', 'La Belle Table traiteur', 'haute', 'Présenter les plateaux et orienter vers les trois usages proposés dans cette maquette.', ['Plateaux à découvrir', 'Pour quelle occasion ?', 'Préparer une demande']),
        page('plateaux', 'home', 'Plateaux traiteur', '/plateaux', 'Comparer les formats', 'plateaux traiteur', 'haute', 'Une entrée dédiée aux plateaux, produit central du scénario. Le catalogue réel reste à documenter.', ['Les formats', 'Les occasions', 'Demander une proposition']),
        page('seminaires', 'home', 'Séminaires & événements', '/seminaires', 'Préparer un événement', 'plateaux pour séminaire', 'haute', 'Aider à préciser le nombre de participants, le format et les contraintes de livraison, sans inventer de prestation.', ['Les besoins de votre événement', 'Formats à confirmer', 'Organiser la livraison']),
        page('yachts', 'home', 'À bord des yachts', '/yachts', 'Organiser une prestation à bord', 'traiteur à bord yacht', 'moyenne', 'Présenter le contexte de livraison à bord et recueillir les contraintes utiles à une demande.', ['Votre occasion à bord', 'Coordination de la livraison', 'Préparer une demande']),
        page('plateaux-signature', 'plateaux', 'Découvrir les plateaux', '/plateaux/selection', 'Explorer le catalogue', 'sélection plateaux traiteur', 'moyenne', 'Emplacement illustratif pour les vrais produits, leurs photos et leur description. Aucun produit n’est inventé.', ['Produits à renseigner', 'Composition à confirmer', 'Demande de disponibilité']),
        page('plateaux-sur-mesure', 'plateaux', 'Choisir son format', '/plateaux/formats', 'Comparer et choisir', 'format plateau traiteur', 'moyenne', 'Expliquer les formats réellement proposés une fois les informations commerciales disponibles.', ['Formats disponibles à confirmer', 'Occasions', 'Questions à préparer']),
        page('seminaires-livraison', 'seminaires', 'Préparer la livraison', '/seminaires/livraison', 'Vérifier la logistique', 'livraison plateaux séminaire', 'moyenne', 'Rassembler les informations de livraison utiles ; zones, délais et conditions restent à confirmer.', ['Lieu et horaire', 'Nombre de participants', 'Conditions à confirmer']),
        page('yachts-service', 'yachts', 'Organiser votre demande à bord', '/yachts/demande', 'Préparer une demande', 'livraison traiteur yacht', 'moyenne', 'Recueillir le lieu, la date et le besoin pour préparer une demande contextualisée.', ['Votre besoin', 'Lieu de livraison', 'Coordination à confirmer'])
      ]
    }],
    currentVersionId: 'v1', messages: [], pendingProposal: null
  };
}

export function getCurrentVersion(state) {
  const version = state?.versions?.find((item) => item.id === state.currentVersionId);
  if (!version) throw new Error('La version actuelle est introuvable.');
  return clone(version);
}

function diffPages(before, after) {
  const previous = new Map(before.map((page) => [page.id, page]));
  const following = new Map(after.map((page) => [page.id, page]));
  return [...new Set([...previous.keys(), ...following.keys()])].flatMap((id) => {
    const oldPage = previous.get(id) ?? null;
    const newPage = following.get(id) ?? null;
    if (JSON.stringify(oldPage) === JSON.stringify(newPage)) return [];
    return [{ type: !oldPage ? 'add' : !newPage ? 'remove' : 'update', pageId: id, before: clone(oldPage), after: clone(newPage) }];
  });
}

function checkProposal(state, proposal, requireCurrent = true) {
  if (!isRecord(proposal) || !requiredText(proposal.id, 160) || !['split', 'improve', 'reparent'].includes(proposal.kind) || !requiredText(proposal.summary, 2000) || !isText(proposal.note) || !Array.isArray(proposal.changes) || !proposal.changes.length) throw new Error('Cette proposition est invalide.');
  const base = state.versions.find((version) => version.id === proposal.baseVersionId);
  if (!base || proposal.baseFingerprint !== JSON.stringify(base.pages)) throw new Error('La version d’origine de cette proposition a changé. Demandez une nouvelle proposition.');
  if (requireCurrent && proposal.baseVersionId !== state.currentVersionId) throw new Error('Cette proposition concerne une ancienne version. Demandez une nouvelle proposition avant de l’appliquer.');
  const page = pageById(base.pages, proposal.pageId);
  if (JSON.stringify(page) !== JSON.stringify(proposal.context)) throw new Error('Le contexte de cette proposition est invalide.');
  checkPages(proposal.pages, new Set(state.sources.map((source) => source.id)));
  if (JSON.stringify(diffPages(base.pages, proposal.pages)) !== JSON.stringify(proposal.changes)) throw new Error('Le détail des changements ne correspond pas à cette proposition.');
}

export function createProposal(state, pageId, kind, text = '') {
  checkState(state);
  if (!isText(text, 6000)) throw new Error('La demande doit contenir au plus 6 000 caractères.');
  if (!['split', 'improve', 'reparent'].includes(kind)) throw new Error('Ce type de proposition n’est pas disponible dans la maquette.');
  const version = getCurrentVersion(state);
  const context = clone(pageById(version.pages, pageId));
  const pages = clone(version.pages);
  const page = pageById(pages, pageId);
  let summary;
  if (kind === 'split') {
    if (page.id === 'home') throw new Error('Choisissez une page de service pour proposer deux parcours.');
    const children = [{ suffix: 'entreprises', title: 'Pour les entreprises', intent: 'Préparer un besoin professionnel' }, { suffix: 'prive', title: 'Pour les particuliers', intent: 'Préparer une occasion privée' }];
    if (children.some(({ suffix }) => pages.some((item) => item.id === `${pageId}-${suffix}`))) throw new Error('Ces deux parcours existent déjà dans cette version.');
    for (const child of children) {
      pages.push({ ...clone(page), id: `${pageId}-${child.suffix}`, parentId: pageId, title: child.title, path: `${page.path.replace(/\/$/, '')}/${child.suffix}`, intent: child.intent, query: `${page.query} ${child.suffix === 'prive' ? 'particuliers' : 'entreprises'}`, description: `Hypothèse illustrative : organiser « ${page.title} » pour ce public. Les besoins, offres et expressions restent à vérifier.`, sections: ['Besoins à préciser', 'Offres à documenter', 'Préparer une demande'] });
    }
    page.description = `${page.description}\nDeux parcours proposés pour la discussion : entreprises et particuliers.`;
    summary = `Créer deux parcours sous « ${page.title} » : entreprises et particuliers.`;
  } else if (kind === 'improve') {
    const instruction = text.trim() || 'Clarifier le public, les offres disponibles et les informations nécessaires à une demande.';
    page.description = `${page.description}\nPoint à travailler : ${instruction}`;
    if (!page.sections.includes('Informations à vérifier avant rédaction')) page.sections.push('Informations à vérifier avant rédaction');
    summary = `Ajouter une piste de travail au brief de « ${page.title} ». Cette suggestion n’est pas une analyse SEO.`;
  } else {
    if (page.id === 'home') throw new Error('L’accueil doit rester à la racine.');
    const parentId = text.trim();
    const parent = pageById(pages, parentId);
    if (page.parentId === parentId) throw new Error('Cette page est déjà rattachée à cet emplacement.');
    page.parentId = parentId;
    summary = `Déplacer « ${page.title} » sous « ${parent.title} », en conservant son adresse.`;
  }
  checkPages(pages, new Set(state.sources.map((source) => source.id)));
  return {
    id: `proposal-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 9)}`,
    baseVersionId: version.id, baseFingerprint: JSON.stringify(version.pages), pageId, kind, summary,
    note: text, context, changes: diffPages(version.pages, pages), pages
  };
}

function appendVersion(state, pages, label, extra = {}, { consumedDraftPageId = null } = {}) {
  if (state.versions.length >= 250) throw new Error('L’historique de cette maquette atteint sa limite. Exportez votre travail avant de recommencer.');
  const next = clone(state);
  const number = Math.max(...next.versions.map((version) => version.number)) + 1;
  const version = { id: `v${number}`, number, pages: clone(pages), label, createdAt: new Date().toISOString(), accepted: false, ...extra };
  if (next.versions.some((item) => item.id === version.id)) throw new Error('Un identifiant de version existe déjà.');
  // Page drafts belong to the working version. Carry untouched pages forward,
  // and require an explicit save/discard before replacing a page being edited.
  if (isRecord(next.ui?.pageDrafts)) {
    const prefix = `${state.currentVersionId}:`;
    const before = new Map(getCurrentVersion(state).pages.map((page) => [page.id, page]));
    const after = new Map(pages.map((page) => [page.id, page]));
    for (const [key, draft] of Object.entries(next.ui.pageDrafts)) {
      if (!key.startsWith(prefix)) continue;
      const pageId = key.slice(prefix.length);
      delete next.ui.pageDrafts[key];
      if (pageId === consumedDraftPageId || (isRecord(draft) && !Object.keys(draft).length)) continue;
      if (!before.has(pageId) || !after.has(pageId) || JSON.stringify(before.get(pageId)) !== JSON.stringify(after.get(pageId))) {
        const title = before.get(pageId)?.title ?? pageId;
        throw new Error(`Un brouillon non enregistré existe pour « ${title} ». Enregistrez-le ou annulez ses modifications avant de changer cette page de version.`);
      }
      next.ui.pageDrafts[`${version.id}:${pageId}`] = draft;
    }
  }
  next.versions.push(version);
  next.currentVersionId = version.id;
  next.pendingProposal = null;
  if (!pages.some((page) => page.id === next.selectedPageId)) next.selectedPageId = null;
  if (next.stage === 'ready') next.stage = 'structure';
  return next;
}

export function applyProposal(state, proposal) {
  checkState(state);
  checkProposal(state, proposal);
  return appendVersion(state, proposal.pages, proposal.summary, { proposalId: proposal.id });
}

export function revisePage(state, pageId, fields) {
  checkState(state);
  if (!isRecord(fields)) throw new Error('Les modifications de page sont invalides.');
  const allowed = new Set(['title', 'description', 'parentId', 'path', 'intent', 'query', 'priority', 'sections']);
  if (Object.keys(fields).some((key) => !allowed.has(key))) throw new Error('Ce champ ne peut pas être modifié.');
  const version = getCurrentVersion(state);
  const page = pageById(version.pages, pageId);
  Object.assign(page, clone(fields));
  checkPages(version.pages, new Set(state.sources.map((source) => source.id)));
  if (!diffPages(getCurrentVersion(state).pages, version.pages).length) throw new Error('Aucune modification à enregistrer.');
  return appendVersion(state, version.pages, `Brief modifié : ${page.title}`, {}, { consumedDraftPageId: pageId });
}

export function acceptVersion(state) {
  checkState(state);
  if (state.pendingProposal) throw new Error('Appliquez ou écartez la proposition en attente avant de valider cette version.');
  const next = clone(state);
  const version = next.versions.find((item) => item.id === next.currentVersionId);
  if (!version.accepted) {
    version.accepted = true;
    version.acceptedAt = new Date().toISOString();
  }
  next.stage = 'ready';
  return next;
}

export function restoreVersion(state, versionId) {
  checkState(state);
  const previous = state.versions.find((version) => version.id === versionId);
  if (!previous) throw new Error('Cette version est introuvable dans l’historique.');
  return appendVersion(state, previous.pages, `Reprise de la version ${previous.number}`, { restoredFrom: previous.id });
}
