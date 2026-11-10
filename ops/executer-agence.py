"""Worker de l'agence SEO : une étape d'agent Paperclip (planning, rédaction ou relecture), lancée par le superviseur.

Même mécanique que les missions (ops/executer-mission.py, lanceur de ops/tester-chaine-complete.py) :
- l'agent reste en pause hors de son passage ;
- sa consigne est injectée, puis restaurée ;
- son dossier de travail se trouve dans projects/missions/, isolé, sans réseau pour les commandes ;
- sa réponse finale est rendue entre balises, puis contrôlée par coordination/agence_seo.py.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coordination import missions as m  # noqa: E402  (charge le portail en premier, comme le worker des missions)
from coordination import agence_rapports as ar, agence_seo as a, agence_superviseur as sv, isolation  # noqa: E402

spec = importlib.util.spec_from_file_location('chaine', ROOT / 'ops/tester-chaine-complete.py')
c = importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

DELAI = 600  # une page longue (guide de 900 à 1 300 mots) peut demander plusieurs minutes
EFFORT = 'medium'
BLOCS = {'rebrief': 'planning.json', 'analyse': 'rapport.json', 'veille': 'veille.json', 'planning': 'planning.json', 'redaction': 'page.json', 'relecture': 'verdict.json'}


def messages_agent(run):
    """Les messages de l'agent, dans l'ordre, lus dans la sortie JSONL du passage enregistrée par Paperclip."""
    textes = []
    for ligne in str((run.get('resultJson') or {}).get('stdout') or '').splitlines():
        try:
            evenement = json.loads(ligne)
        except ValueError:
            continue
        element = evenement.get('item') or {}
        if evenement.get('type') == 'item.completed' and element.get('type') == 'agent_message' and element.get('text'):
            textes.append(element['text'])
    return textes


def dossier(titre):
    """Un dossier de travail isolé, au format des missions (projects/missions/<uuid>-v1, sortie dans execution/)."""
    chemin = m.WORKS / (str(uuid.uuid4()) + '-v1')
    (chemin / 'execution').mkdir(parents=True)
    (chemin / 'brief.md').write_text(f'# {titre}\n\nToutes les données sont dans la consigne de l’agent. Rien d’autre à lire ici. Aucun envoi ni publication.\n')
    subprocess.run(['git', 'init', '-q'], cwd=chemin, check=True)
    subprocess.run(['git', 'add', 'brief.md'], cwd=chemin, check=True)
    subprocess.run(['git', '-c', 'user.name=Agence SEO', '-c', 'user.email=agence@localhost', 'commit', '-qm', 'Dossier de l’étape'], cwd=chemin, check=True)
    return chemin


def preparer(e):
    """Consigne, tâche parente et titre de l'étape ; les données viennent du cerveau."""
    if e['nom'] == 'analyse':
        donnees = ar.donnees_analyse(e['semaine'])
        return ar.consigne_analyse(e['semaine'], donnees), sv.issue_cycle(e['semaine']), 'Rapport de la semaine', donnees
    if e['nom'] == 'veille':
        donnees = ar.donnees_veille(e['semaine'])
        return ar.consigne_veille(e['semaine'], donnees), sv.issue_cycle(e['semaine']), 'Veille de la semaine', donnees
    if e['nom'] == 'planning':
        liste = a.candidats_avec_fiche()
        if not liste:
            raise ValueError('Aucune page candidate : toute l’architecture prête est déjà traitée.')
        return a.consigne_planning(e['semaine'], liste), sv.issue_cycle(e['semaine']), 'Planning de la semaine', liste
    s = a.sujet(e['sujet']);f = a.fiche(s['route'])
    if e['nom'] == 'rebrief':
        return a.consigne_rebrief(s, f), sv.issue_sujet(s['id']), f'Brief revu — {s["route"]}', None
    if e['nom'] == 'redaction':
        titre = {'a_corriger': 'Correction', 'a_reprendre': 'Reprise après refus', 'a_modifier': 'Modification demandée'}.get(s['statut'], 'Rédaction')
        return a.consigne_redaction(s, f), sv.issue_sujet(s['id']), f'{titre} — {s["route"]}', None
    return a.consigne_relecture(s, f, a.controles(s['route'], json.loads(s['page']))), sv.issue_sujet(s['id']), f'Relecture — {s["route"]}', None


def recevoir(e, donnees, liste):
    if e['nom'] == 'analyse':
        r, alertes = ar.lire_analyse(donnees, json.dumps(liste, ensure_ascii=False, default=str))
        ar.enregistrer(e['semaine'], 'analyse', r, liste, alertes);a.avancer_cycle(e['semaine'], 'analyse')
        return 'Rapport de la semaine : ' + r['synthese'] + (' Alertes : ' + ' ; '.join(alertes) if alertes else '')
    if e['nom'] == 'veille':
        r, alertes = ar.lire_veille(donnees, {c['route'] for c in liste['sujets_que_l_agence_peut_produire']})
        ar.enregistrer(e['semaine'], 'veille', r, liste, alertes);a.avancer_cycle(e['semaine'], 'veille')
        return 'Veille : ' + r['synthese'] + f" ({len(r['concurrents'])} concurrent(s), {len(r['sujets'])} sujet(s))."
    if e['nom'] == 'planning':
        sujets = a.lire_planning(donnees, liste);a.creer_sujets(e['semaine'], sujets)
        with a.connecter() as db:
            for (ident,) in db.execute('SELECT id FROM agence_sujet WHERE semaine=? AND issue_id IS NULL', (e['semaine'],)).fetchall():
                sv.issue_sujet(ident)
        return 'Nina a choisi : ' + ', '.join(s['route'] for s in sujets) + '.'
    if e['nom'] == 'rebrief':
        brief = a.recevoir_brief(e['sujet'], donnees)
        return f"Brief revu par Nina : {brief['angle']}"
    if e['nom'] == 'redaction':
        page = a.recevoir_page(e['sujet'], donnees)
        return f"Page écrite : « {page['h1']} ». Relecture à suivre."
    v = a.recevoir_verdict(e['sujet'], donnees)
    s = a.sujet(e['sujet'])
    if s['statut'] == 'a_valider':
        sv.ouvrir_validation(s['id'])
        return 'Relecture : ' + ('aucun défaut.' if v['verdict'] == 'PASS' else f"{len(v['findings'])} défaut(s) restant(s) après les corrections.") + ' Page à valider dans l’Atelier.'
    return f"Relecture : {len(v['findings'])} défaut(s), renvoyés au rédacteur."


def main(ident):
    e = a.etape(ident);tache = None;etat = {'steps': {}};nom_etape = 'AGENCE_' + e['nom'].upper();tokens = None
    try:
        consigne, parent, titre, liste = preparer(e)
        travail = dossier(titre);aid = sv.agent_id(e['nom']);pid = sv.projet()
        with a.connecter() as db:
            db.execute('UPDATE agence_etape SET dossier=? WHERE id=?', (str(travail), ident))
        espace = m.api('POST', '/projects/' + pid + '/workspaces', {'name': 'Agence ' + ident, 'cwd': str(travail), 'isPrimary': False})
        tache = m.api('POST', '/companies/' + sv.entreprise() + '/issues', {
            'projectId': pid, 'projectWorkspaceId': espace['id'], 'parentId': parent, 'assigneeAgentId': aid, 'status': 'backlog',
            'title': f"{a.ETAPES[e['nom']][0]} — {titre}",
            'description': 'Consigne complète et données du cerveau SEO dans les instructions de l’agent. Réponse finale entre balises, contrôlée par le superviseur. Aucun envoi ni publication.'})
        with a.connecter() as db:
            db.execute('UPDATE agence_etape SET tache_id=? WHERE id=?', (tache['id'], ident))
        prive = a.PRIVE / 'etapes' / ident;prive.mkdir(parents=True, exist_ok=True)
        c.OUT = travail / 'execution';c.STATE = prive / 'etat.json';c.PRIVATE = prive;c.TEST = 'AGENCE-' + ident;c.ADAPTER_CWD = travail
        c.INCOMING = {'brief_id': ident};c.state = etat;c.instructions = lambda _etape: consigne;c.AGENTS = {nom_etape: aid};c.DELAI = DELAI
        c.ADAPTER_OVERRIDES = {**isolation.adaptateur(), 'modelReasoningEffort': EFFORT}
        c.launch(nom_etape, tache)
        passage = etat['steps'][nom_etape]
        usage = passage.get('usage') or {};tokens = (usage.get('inputTokens') or 0) + (usage.get('outputTokens') or 0)
        with a.connecter() as db:
            db.execute('UPDATE agence_etape SET run_id=?, tokens=? WHERE id=?', (passage.get('run_id'), tokens, ident))
        donnees = a.bloc_json(messages_agent(m.api('GET', '/heartbeat-runs/' + passage['run_id'])), BLOCS[e['nom']])
        (travail / 'execution' / BLOCS[e['nom']]).write_text(json.dumps(donnees, ensure_ascii=False, indent=1) + '\n')
        bilan = recevoir(e, donnees, liste)
        m.api('POST', '/issues/' + tache['id'] + '/comments', {'body': bilan + f"\n\nPassage réel : {passage['run_id']} · {tokens} tokens."})
        m.api('PATCH', '/issues/' + tache['id'], {'status': 'done'})
        a.finir_etape(ident, 'fait', tokens=tokens)
    except Exception as exc:
        erreur = type(exc).__name__ + ' : ' + str(exc)[:400]
        a.finir_etape(ident, 'echec', erreur=erreur, tokens=tokens)
        if tache:
            try:
                m.api('POST', '/issues/' + tache['id'] + '/comments', {'body': 'Étape en échec : ' + erreur + '\n\nElle sera relancée (trois essais au plus).'})
            except Exception:
                pass
        raise


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage : executer-agence.py <étape>')
    main(sys.argv[1])
