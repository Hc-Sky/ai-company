import test from 'node:test';
import assert from 'node:assert/strict';
import { createInitialState, createProposal, applyProposal, revisePage, acceptVersion, restoreVersion, getCurrentVersion, validateState } from '../interface/conception/model.js';

const deepFreeze = (value) => {
  if (value && typeof value === 'object') {
    Object.values(value).forEach(deepFreeze);
    Object.freeze(value);
  }
  return value;
};

test('the initial scenario is valid, explicitly illustrative and has no fabricated metrics', () => {
  const state = createInitialState();
  assert.equal(validateState(state), true);
  assert.match(state.brief.note, /démonstration/);
  assert.equal(getCurrentVersion(state).pages.length, 8);
  assert.equal(getCurrentVersion(state).pages.filter((page) => page.parentId === 'home').length, 3);
  assert.deepEqual(state.sources.map((source) => source.type), ['user', 'hypothesis']);
  assert.equal(getCurrentVersion(state).pages.some((page) => 'volume' in page), false);
});

test('applying a proposal creates a new version, preserving an accepted version and its input', () => {
  const initial = createInitialState();
  const accepted = deepFreeze(acceptVersion(initial));
  const proposal = deepFreeze(createProposal(accepted, 'plateaux', 'split'));
  const before = JSON.stringify(accepted);
  const next = applyProposal(accepted, proposal);
  assert.equal(JSON.stringify(accepted), before);
  assert.equal(initial.versions[0].accepted, false);
  assert.equal(next.versions[0].accepted, true);
  assert.equal(getCurrentVersion(next).accepted, false);
  assert.equal(getCurrentVersion(next).pages.length, 10);
  assert.equal(next.currentVersionId, 'v2');
  assert.equal(next.stage, 'structure');
  assert.equal(proposal.changes.filter((change) => change.type === 'add').length, 2);
  assert.equal(validateState(next), true);
});

test('restoring copies old pages into a new version without changing history or acceptance', () => {
  const first = acceptVersion(createInitialState());
  const edited = revisePage(first, 'plateaux', { title: 'Un titre révisé' });
  const history = JSON.stringify(edited.versions);
  const restored = restoreVersion(deepFreeze(edited), 'v1');
  assert.equal(restored.currentVersionId, 'v3');
  assert.equal(getCurrentVersion(restored).restoredFrom, 'v1');
  assert.equal(getCurrentVersion(restored).accepted, false);
  assert.deepEqual(getCurrentVersion(restored).pages, first.versions[0].pages);
  assert.equal(JSON.stringify(restored.versions.slice(0, 2)), history);
  assert.equal(restored.versions[0].accepted, true);
});

test('page movement rejects descendant cycles, self cycles, orphan parents, and moving the root', () => {
  const state = createInitialState();
  assert.throws(() => createProposal(state, 'plateaux', 'reparent', 'plateaux-signature'), /boucle/);
  assert.throws(() => createProposal(state, 'plateaux', 'reparent', 'plateaux'), /boucle/);
  assert.throws(() => createProposal(state, 'plateaux', 'reparent', 'missing'), /n’existe plus/);
  assert.throws(() => createProposal(state, 'home', 'reparent', 'plateaux'), /racine/);
  assert.throws(() => revisePage(state, 'plateaux', { parentId: 'plateaux-sur-mesure' }), /boucle/);
  assert.throws(() => revisePage(state, 'home', { parentId: 'seminaires' }), /racine/);
  const moved = applyProposal(state, createProposal(state, 'plateaux-signature', 'reparent', 'seminaires'));
  assert.equal(getCurrentVersion(moved).pages.find((page) => page.id === 'plateaux-signature').parentId, 'seminaires');
});

test('a stale proposal cannot overwrite a later edit, including mutation of its base snapshot', () => {
  const state = createInitialState();
  const proposal = createProposal(state, 'plateaux', 'split');
  const changed = revisePage(state, 'yachts', { title: 'À bord' });
  assert.throws(() => applyProposal(changed, proposal), /ancienne version/);
  const tampered = createInitialState();
  tampered.versions[0].pages[0].title = 'Autre contexte';
  assert.throws(() => applyProposal(tampered, proposal), /origine/);
});

test('free text is retained as a contextual request and never represented as performed research', () => {
  const state = createInitialState();
  const text = 'Mettre en avant les besoins des entreprises';
  const proposal = createProposal(state, 'plateaux', 'improve', text);
  assert.equal(proposal.note, text);
  assert.deepEqual(proposal.context, state.versions[0].pages.find((page) => page.id === 'plateaux'));
  assert.match(proposal.summary, /n’est pas une analyse SEO/);
  assert.match(proposal.pages.find((page) => page.id === 'plateaux').description, /Point à travailler/);
  const selected = getCurrentVersion(state);
  selected.pages[0].title = 'Detached';
  assert.equal(getCurrentVersion(state).pages[0].title, 'La Belle Table');
});

test('persisted state rejects broken trees, versions, sources, or mismatched proposal details', () => {
  for (const bad of [null, {}, [], { schema: 2 }]) assert.equal(validateState(bad), false);
  const mutate = (fn) => { const state = createInitialState(); fn(state); assert.equal(validateState(state), false); };
  mutate((state) => { state.versions[0].pages[1].parentId = 'plateaux-signature'; });
  mutate((state) => { state.versions[0].pages[1].path = 'javascript:alert(1)'; });
  mutate((state) => { state.versions[0].pages[1].sourceIds.push('unknown'); });
  mutate((state) => { state.versions[0].accepted = 'yes'; });
  mutate((state) => { state.versions.push(structuredClone(state.versions[0])); });
  mutate((state) => { state.currentVersionId = 'gone'; });
  mutate((state) => { state.sources[0].url = 'javascript:alert(1)'; });
  mutate((state) => { state.pendingProposal = createProposal(state, 'plateaux', 'split'); state.pendingProposal.changes = []; });
  const good = createInitialState();
  good.selectedPageId = null;
  good.ui = { screen: 'home', mobilePane: 'chat', recipient: 'alex', draft: '' };
  good.pendingProposal = createProposal(good, 'plateaux', 'split');
  assert.equal(validateState(JSON.parse(JSON.stringify(good))), true);
});

test('acceptance is repeatable but requires an explicit pending proposal decision', () => {
  const state = createInitialState();
  state.pendingProposal = createProposal(state, 'plateaux', 'split');
  assert.throws(() => acceptVersion(state), /proposition en attente/);
  const accepted = acceptVersion(applyProposal(state, state.pendingProposal));
  const repeated = acceptVersion(deepFreeze(accepted));
  assert.deepEqual(repeated, accepted);
});

test('direct edits preserve historic snapshots and reject duplicate paths or unknown fields', () => {
  const state = deepFreeze(createInitialState());
  const next = revisePage(state, 'plateaux', { title: 'Nos plateaux', description: 'Description revue par l’utilisateur.' });
  assert.equal(state.versions[0].pages[1].title, 'Plateaux traiteur');
  assert.equal(getCurrentVersion(next).pages[1].title, 'Nos plateaux');
  assert.throws(() => revisePage(state, 'plateaux', { path: '/yachts' }), /même adresse/);
  assert.throws(() => revisePage(state, 'plateaux', { id: 'changed' }), /champ/);
  assert.throws(() => revisePage(state, 'missing', { title: 'Absent' }), /n’existe plus/);
});

test('saving one page carries another page draft to the new version without mutating its source', () => {
  const state = createInitialState();
  state.ui = { pageDrafts: { 'v1:yachts': { title: 'Titre encore en cours de saisie' } } };
  const before = JSON.stringify(state);
  const next = revisePage(deepFreeze(state), 'plateaux', { title: 'Nos plateaux' });
  assert.equal(JSON.stringify(state), before);
  assert.deepEqual(next.ui.pageDrafts, { 'v2:yachts': { title: 'Titre encore en cours de saisie' } });
  assert.equal(getCurrentVersion(next).pages.find((page) => page.id === 'yachts').title, 'À bord des yachts');
});

test('applying a proposal preserves unrelated drafts and rejects a conflicting unsaved draft', () => {
  const state = createInitialState();
  state.ui = { pageDrafts: { 'v1:yachts': { description: 'À terminer' } } };
  const proposal = createProposal(state, 'plateaux', 'split');
  const next = applyProposal(deepFreeze(state), proposal);
  assert.deepEqual(next.ui.pageDrafts, { 'v2:yachts': { description: 'À terminer' } });
  const conflict = createInitialState();
  conflict.ui = { pageDrafts: { 'v1:plateaux': { title: 'Mon brouillon' } } };
  const before = JSON.stringify(conflict);
  assert.throws(() => applyProposal(deepFreeze(conflict), proposal), /brouillon non enregistré.*Plateaux traiteur.*Enregistrez-le ou annulez/);
  assert.equal(JSON.stringify(conflict), before);
});

test('restoring a version carries unchanged page drafts and refuses to replace a drafted page', () => {
  const state = revisePage(createInitialState(), 'plateaux', { title: 'Un titre révisé' });
  state.ui = { pageDrafts: { 'v2:yachts': { description: 'À terminer' } } };
  const restored = restoreVersion(deepFreeze(state), 'v1');
  assert.deepEqual(restored.ui.pageDrafts, { 'v3:yachts': { description: 'À terminer' } });
  const conflict = structuredClone(state);
  conflict.ui.pageDrafts['v2:plateaux'] = { title: 'Brouillon plus récent' };
  const before = JSON.stringify(conflict);
  assert.throws(() => restoreVersion(deepFreeze(conflict), 'v1'), /brouillon non enregistré.*Un titre révisé/);
  assert.equal(JSON.stringify(conflict), before);
});

test('saving a page consumes its own draft while carrying other drafts and keeping options out of history', () => {
  const state = createInitialState();
  state.ui = { pageDrafts: { 'v1:plateaux': { title: 'Notre sélection' }, 'v1:yachts': { path: '/a-bord' } } };
  const next = revisePage(deepFreeze(state), 'plateaux', { title: 'Notre sélection' });
  assert.deepEqual(next.ui.pageDrafts, { 'v2:yachts': { path: '/a-bord' } });
  assert.equal(getCurrentVersion(next).pages.find((page) => page.id === 'plateaux').title, 'Notre sélection');
  assert.equal('consumedDraftPageId' in getCurrentVersion(next), false);
  assert.equal(validateState(next), true);
});
