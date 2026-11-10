"""Superviseur de l'agence SEO : l'horloge, les tâches Paperclip, un agent à la fois, les validations natives.

Appelé chaque minute par le battement /tick, comme la collecte Google :
- le dimanche à partir de 21 h, il ouvre le cycle de la semaine suivante ;
- il relit les validations faites directement dans Paperclip (acceptée → page validée ; refusée → reprise) ;
- il lance la prochaine étape d'agent (ops/executer-agence.py) si aucune mission ni étape ne tourne, hors maintenance,
  dans son créneau (coordination/creneaux.py, comme noctua : production la nuit, sans entamer la matinée), sous le
  seuil du quota Codex et sous le plafond de tokens de la semaine.
Aucun modèle n'est appelé ici.
"""
from datetime import datetime, timezone
import json
import subprocess
import sys

from coordination import agence_seo as a, creneaux, lifecycle, quota_codex

ACTIVES = {'FRAMING', 'EXECUTING'}
ATELIER = 'http://127.0.0.1:8012'


def _m():
    from coordination import missions  # import tardif : missions charge le portail
    return missions


def api(methode, chemin, donnees=None):
    return _m().api(methode, chemin, donnees)


def entreprise():
    return _m().config()['company_id']


def projet():
    """Le projet Paperclip de l'agence, créé au premier besoin. Jamais celui des missions : ses tâches n'y sont pas des demandes."""
    p = next((p for p in api('GET', '/companies/' + entreprise() + '/projects') if p['name'] == a.PROJET), None)
    if not p:
        p = api('POST', '/companies/' + entreprise() + '/projects', {'name': a.PROJET, 'status': 'in_progress',
                'description': "Agence SEO de La Belle Table (docs/AGENCE_SEO.md) : cycles du dimanche, pages, étapes des agents. Créé par le superviseur."})
    if p['id'] == _m().config()['inbox_project_id']:
        raise ValueError('Le projet de l’agence ne peut pas être la boîte de réception des missions.')
    return p['id']


def agent_id(nom_etape, agents=None):
    """L'agent Paperclip de l'étape : métier SEO (Nina), métier Contenus (rédacteur), QA (relecteur). Toujours en pause hors passage."""
    from coordination import instance, metiers
    cle_agent = a.ETAPES[nom_etape][1]
    if cle_agent in ('QA', 'RESEARCH'):  # contrôle qualité ; veille : l'agent de recherche concurrentielle (recherche web en lecture seule)
        return instance.load()['agents'][cle_agent]
    aid = metiers.agent_id(cle_agent, agents if agents is not None else api('GET', '/companies/' + entreprise() + '/agents'))
    if not aid:
        raise ValueError(f'Agent du métier « {cle_agent} » absent ou pas en pause dans Paperclip.')
    return aid


def _jour(semaine):
    mois = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
    d = datetime.fromisoformat(semaine)
    return f'{d.day} {mois[d.month - 1]} {d.year}'


def issue_cycle(semaine):
    """La tâche Paperclip du cycle, créée une fois."""
    with a.connecter() as db:
        c = dict(db.execute('SELECT * FROM agence_cycle WHERE semaine=?', (semaine,)).fetchone())
    if c['issue_id']:
        return c['issue_id']
    issue = api('POST', '/companies/' + entreprise() + '/issues', {
        'projectId': projet(), 'status': 'in_progress', 'assigneeUserId': 'local-board', 'title': f'Agence SEO — semaine du {_jour(semaine)}',
        'description': "Cycle automatique de l'agence SEO (docs/AGENCE_SEO.md) : planning de Nina, rédaction, relecture, puis validation de chaque page par l'utilisateur. Aucune publication."})
    with a.connecter() as db:
        db.execute('UPDATE agence_cycle SET issue_id=?, identifiant=? WHERE semaine=?', (issue['id'], issue.get('identifier'), semaine))
    return issue['id']


def issue_sujet(ident):
    s = a.sujet(ident)
    if s['issue_id']:
        return s['issue_id']
    brief = json.loads(s['brief'])
    with a.connecter() as db:
        titre = db.execute('SELECT titre FROM ref_page WHERE route=?', (s['route'],)).fetchone()['titre']
    issue = api('POST', '/companies/' + entreprise() + '/issues', {
        'projectId': projet(), 'parentId': issue_cycle(s['semaine']), 'status': 'in_progress', 'assigneeUserId': 'local-board',
        'title': f'Page : {titre} ({s["route"]})',
        'description': f"Création de la page {s['route']}, choisie par Nina.\n\nPourquoi : {brief['pourquoi']}\n\nIntention : {brief['intention']}\n\nAngle : {brief['angle']}"})
    a._maj(ident, statut=s['statut'], issue_id=issue['id'], identifiant=issue.get('identifier'))
    return issue['id']


def ouvrir_validation(ident):
    """La validation native, réservée à un humain. Elle se fait dans l'Atelier (avec l'aperçu) ou dans Paperclip."""
    s = a.sujet(ident)
    if s['statut'] != 'a_valider' or s['interaction_id']:
        return s['interaction_id']
    page = json.loads(s['page']);verdict = json.loads(s['verdict']) if s['verdict'] else {'findings': []}
    restes = '\n'.join('- ' + x for x in verdict['findings'])
    details = (f"**{page['h1']}**\n\nTitle : {page['title']}\n\nDescription : {page['description']}\n\n{page['chapo']}\n\n"
               f"Pourquoi, selon le rédacteur : {page['pourquoi']}\n\n"
               + (f"Défauts restants après {s['corrections']} correction(s) :\n{restes}\n\n" if restes else 'Relecture : aucun défaut.\n\n')
               + f"Aperçu réel de la page : {ATELIER}/a-valider#agence-{ident}")
    issue = issue_sujet(ident)
    carte = api('POST', '/issues/' + issue + '/interactions', {
        'kind': 'request_confirmation', 'resolverPolicy': 'human_only',
        'idempotencyKey': f'agence:{ident}:{len(json.loads(s["reprises"]))}:{len(json.loads(s.get("modifications") or "[]"))}',
        'title': 'Valider cette page ?', 'continuationPolicy': 'none',
        'payload': {'version': 1, 'prompt': 'Valider cette page ?', 'detailsMarkdown': details[:19500], 'acceptLabel': 'Valider', 'rejectLabel': 'Refuser',
                    'supersedeOnUserComment': True}})
    a._maj(ident, statut='a_valider', interaction_id=carte['id'])
    return carte['id']


def _carte(s):
    donnees = api('GET', '/issues/' + s['issue_id'] + '/interactions')
    lignes = donnees if isinstance(donnees, list) else donnees.get('items', donnees.get('interactions', []))
    return next((x for x in lignes if x['id'] == s['interaction_id']), None)


def decider(ident, action, motif='', publier_le=None):
    """Votre décision depuis l'Atelier : d'abord dans Paperclip (validation native), puis dans le cerveau."""
    s = a.sujet(ident)
    if s['statut'] != 'a_valider':
        raise ValueError('Cette page n’attend plus de décision : actualisez.')
    if action == 'refuser' and len(' '.join(str(motif or '').split())) < 4:
        raise ValueError('Dites ce qui ne va pas : le rédacteur reprendra la page avec votre motif.')
    if s['interaction_id']:
        carte = _carte(s)
        if carte and carte['status'] == 'pending':
            if action == 'valider':
                api('POST', f"/issues/{s['issue_id']}/interactions/{s['interaction_id']}/accept", {})
            else:
                raison = motif if action == 'refuser' else 'Sujet écarté par l’utilisateur.'
                api('POST', f"/issues/{s['issue_id']}/interactions/{s['interaction_id']}/reject", {'reason': raison})
    if action == 'valider':
        a.valider(ident, publier_le)
        message = 'Page validée : elle entre dans le plan du site. Publication au lot de publication.'
    elif action == 'refuser':
        statut = a.refuser(ident, motif)
        message = 'Refus enregistré : le rédacteur reprend la page avec votre motif.' if statut == 'a_reprendre' else 'Refus enregistré : plus de reprise possible, la page est écartée.'
    elif action == 'abandonner':
        a.abandonner(ident);message = 'Sujet écarté : il ne sera plus proposé.'
    else:
        raise ValueError('Action inconnue.')
    if s['issue_id']:
        try:
            api('PATCH', '/issues/' + s['issue_id'], {'status': 'done' if action == 'valider' else ('cancelled' if action == 'abandonner' else 'in_progress'), 'comment': message})
        except Exception:  # le suivi Paperclip ne doit pas annuler une décision enregistrée
            pass
    return message


def modifier(ident, consignes, portee='texte', immediat=False, en_regle=False):
    """« Demander une modification » depuis l'Atelier. Dans Paperclip, un commentaire remplace la validation en cours
    (supersedeOnUserComment) : ce n'est pas un refus. La nouvelle version rouvrira une validation."""
    s = a.sujet(ident)
    lecon = a.modifier(ident, consignes, portee, immediat, en_regle)
    if s['issue_id']:
        try:
            api('POST', '/issues/' + s['issue_id'] + '/comments', {'body': f"Modification demandée ({'angle et texte' if portee == 'tout' else 'texte seulement'}) : {consignes}"})
        except Exception:  # le suivi Paperclip ne doit pas annuler une demande enregistrée
            pass
    quand = 'tout de suite' if immediat else 'cette nuit'
    return f"Modification demandée : nouvelle version {quand}, à valider ensuite." + (f" Elle devient aussi la leçon {lecon}." if lecon else '')


def reconcilier():
    """Les décisions prises directement dans Paperclip, et les validations à (r)ouvrir."""
    with a.connecter() as db:
        attente = [dict(r) for r in db.execute("SELECT * FROM agence_sujet WHERE statut='a_valider'")]
    for s in attente:
        if not s['interaction_id']:
            ouvrir_validation(s['id']);continue
        carte = _carte(s)
        if not carte or carte['status'] == 'pending':
            continue
        if carte['status'] == 'accepted':
            a.valider(s['id'])
        elif carte['status'] == 'rejected':
            motif = ((carte.get('result') or {}).get('reason') or '').strip() or 'Refusé dans Paperclip, sans motif précisé.'
            a.refuser(s['id'], motif)
        else:  # remplacée (commentaire) ou annulée : une nouvelle validation sera ouverte
            a._maj(s['id'], statut='a_valider', interaction_id=None)


def missions_actives():
    jobs = _m().JOBS
    for p in jobs.glob('*.json') if jobs.is_dir() else []:
        try:
            if json.loads(p.read_text()).get('status') in ACTIVES:
                return True
        except (OSError, ValueError):
            continue
    return False


def occupee():
    from coordination import cerveau
    if not cerveau.BASE.is_file():  # pas de cerveau (installation neuve, tests) : pas d'agence
        return False
    with a.connecter() as db:
        return bool(db.execute("SELECT 1 FROM agence_etape WHERE statut='en_cours'").fetchone())


def surveiller(instant=None):
    """Une étape dont le processus a disparu (portail ou Mac redémarré) passe en échec ; elle sera relancée (3 essais)."""
    instant = instant or datetime.now(timezone.utc)
    with a.connecter() as db:
        en_cours = [dict(r) for r in db.execute("SELECT * FROM agence_etape WHERE statut='en_cours'")]
    for e in en_cours:
        age = (instant - datetime.fromisoformat(e['debut'])).total_seconds()
        vivant = e['identite'] and lifecycle.same_process(json.loads(e['identite']))
        if not vivant and age > 60:
            a.finir_etape(e['id'], 'echec', erreur='interrompue (processus disparu)')


def lancer_etape(etape, lancer=subprocess.Popen):
    ident = a.commencer_etape(etape)
    journaux = a.PRIVE / 'journaux';journaux.mkdir(parents=True, exist_ok=True)
    try:
        with open(journaux / (ident + '.log'), 'a') as journal:
            proc = lancer([sys.executable, str(a.ROOT / 'ops/executer-agence.py'), ident], cwd=a.ROOT, stdout=journal, stderr=journal, start_new_session=True)
        identite = lifecycle.process_identity(proc.pid)
        with a.connecter() as db:
            db.execute('UPDATE agence_etape SET pid=?, identite=? WHERE id=?', (proc.pid, json.dumps(identite) if identite else None, ident))
    except Exception as exc:
        a.finir_etape(ident, 'echec', erreur='lancement impossible : ' + str(exc)[:200]);raise
    return ident


def planifier(maintenant=None, lancer=subprocess.Popen):
    """Le battement de l'agence. Rend ce qui a été fait, pour les journaux et les tests."""
    if lifecycle.maintenance():
        return {'statut': 'maintenance'}
    maintenant = maintenant or datetime.now(a.PARIS)
    ouvert = None
    if maintenant.weekday() == 6 and maintenant.hour >= a.HEURE_PLANNING:
        ouvert = a.ouvrir_cycle(a.semaine_cible(maintenant.date()))
    surveiller()
    try:
        from coordination import corbeille
        corbeille.purger()  # versions analysées depuis plus de 24 heures
    except Exception:
        pass
    try:
        reconcilier()
    except Exception:  # Paperclip indisponible : les décisions seront relues au prochain battement
        pass
    if occupee():
        return {'statut': 'occupee', 'cycle_ouvert': ouvert}
    if missions_actives():
        return {'statut': 'mission_en_cours', 'cycle_ouvert': ouvert}
    quota = quota_codex.actuel()
    if creneaux.quota_atteint(maintenant, quota):
        return {'statut': 'quota', 'cycle_ouvert': ouvert}
    attente = a.etapes_a_faire()
    if not attente:
        return {'statut': 'rien', 'cycle_ouvert': ouvert}
    # Comme noctua : le gros du travail attend la nuit ; une étape qui ne peut plus attendre passe en journée.
    etape = next((e for e in attente if creneaux.peut_lancer(e['creneau'], e['echeance'], maintenant, quota)), None)
    if not etape:
        return {'statut': 'attente_nuit', 'cycle_ouvert': ouvert, 'prochaine_nuit': creneaux.prochaine_nuit(maintenant).isoformat()}
    if a.tokens_semaine(etape['semaine']) >= a.PLAFOND_TOKENS_SEMAINE:
        return {'statut': 'plafond', 'cycle_ouvert': ouvert}
    return {'statut': 'lancee', 'etape': lancer_etape(etape, lancer), 'nom': etape['nom'], 'cycle_ouvert': ouvert}
