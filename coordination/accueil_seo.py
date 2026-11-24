"""L'accueil de l'Atelier, comme celui de noctua : le site et le SEO d'abord (Search Console, pages, agence SEO).

noctua montre les abonnés, les vues et le post star ; ici : clics, impressions et position de la semaine, les pages du
site, ce que les gens cherchent, le rapport de l'analyste, la veille, le travail des agents et les prochaines
publications. Tout est lu sans modèle, dans le cerveau. Le fonctionnement de l'Atelier (missions, tokens, durées) est
dans les coulisses (/coulisses).
"""
from datetime import date, datetime, timedelta, timezone
import json

from coordination import agence_seo as a, cerveau

JOURS_GRAPHIQUE = 28


def _ecart(actuel, avant):
    return None if actuel is None or avant is None else round(actuel - avant, 1) if isinstance(actuel, float) or isinstance(avant, float) else actuel - avant


def search_console(chemin=None):
    """Les chiffres de la période (28 jours au plus, comme Statistiques), la tendance de la semaine (7 derniers jours de
    données contre les 7 d'avant), les séries par jour et ce que les gens cherchent."""
    from coordination import agence_rapports, google_seo
    etat = google_seo.etat(chemin)
    if etat.get('derniere_collecte'):  # horodatage local sans fuseau : ramené à Paris pour l'affichage « il y a… »
        moment = datetime.fromisoformat(etat['derniere_collecte'])
        etat['derniere_collecte'] = (moment if moment.tzinfo else moment.replace(tzinfo=a.PARIS)).isoformat()
    if not etat['lignes']:
        return {'etat': etat, 'branchee': False}
    with agence_rapports.connecter(chemin) as db:
        semaine = agence_rapports._semaine_gsc(db)
        fin = date.fromisoformat(etat['donnees_au'])
        debut = max(date.fromisoformat(etat['donnees_du']), fin - timedelta(days=JOURS_GRAPHIQUE - 1))
        lignes = {r['date']: dict(r) for r in db.execute('SELECT date, sum(clics) AS clics, sum(impressions) AS impressions, '
                                                          'round(sum(position*impressions)/max(sum(impressions),1), 1) AS position '
                                                          'FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY date', (debut.isoformat(), fin.isoformat()))}
        # Les chiffres clés portent sur la même période que le graphique et la page Statistiques (28 jours au plus).
        t = db.execute('SELECT sum(clics), sum(impressions), sum(position*impressions)/max(sum(impressions),1) FROM gsc_ligne WHERE date BETWEEN ? AND ?',
                       (debut.isoformat(), fin.isoformat())).fetchone()
    jours = [debut + timedelta(days=i) for i in range((fin - debut).days + 1)]
    series = [{'jour': j, 'date': j.strftime('%d/%m'), 'clics': (lignes.get(j.isoformat()) or {}).get('clics') or 0,
               'impressions': (lignes.get(j.isoformat()) or {}).get('impressions') or 0} for j in jours]
    s, p = semaine['actuelle'], semaine['precedente']
    periode = {'du': debut.isoformat(), 'au': fin.isoformat(), 'jours': len(jours), 'clics': t[0] or 0, 'impressions': t[1] or 0,
               'position': round(t[2], 1) if t[1] else None}
    return {'etat': etat, 'branchee': True, 'semaine': semaine, 'series': series, 'periode': periode,
            'ecarts': {'clics': _ecart(s['clics'], p['clics']), 'impressions': _ecart(s['impressions'], p['impressions']),
                       'position': _ecart(s['position'], p['position']), 'requetes': _ecart(s['requetes'], p['requetes'])},
            'requetes': semaine['requetes'][:8], 'pages': semaine['pages'][:6]}


def site(chemin=None):
    """Les pages du nouveau site : prêtes au lancement, textes validés, créées par l'agence."""
    with a.connecter(chemin) as db:
        lancement = db.execute("SELECT count(*) FROM ref_page WHERE statut='a_construire' AND optionnelle=0 AND coalesce(publication, 'lancement')='lancement'").fetchone()[0]
        contenus = db.execute("SELECT count(*) FROM decision WHERE genre='contenu'").fetchone()[0]
        creees = db.execute("SELECT count(*) FROM decision WHERE genre='creation'").fetchone()[0]
        vision = db.execute("SELECT count(*) FROM ref_page WHERE statut='vision'").fetchone()[0]
    return {'pages': lancement, 'contenus': contenus, 'creees_par_l_agence': creees, 'a_creer': vision}


def agence(instant=None, chemin=None):
    """La semaine de l'agence (depuis lundi), son travail en cours ou programmé, ses rapports et ses publications."""
    from coordination import agence_rapports, creneaux, quota_codex
    instant = instant or datetime.now(a.PARIS)
    lundi = (instant - timedelta(days=instant.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    depuis = lundi.astimezone(timezone.utc).isoformat()  # les horodatages de l'agence sont en UTC
    with a.connecter(chemin) as db:
        etapes = [dict(r) for r in db.execute('SELECT * FROM agence_etape WHERE debut >= ? ORDER BY debut', (depuis,))]
        sujets = [dict(r) for r in db.execute('SELECT * FROM agence_sujet ORDER BY maj_le DESC')]
        dernier = db.execute('SELECT semaine FROM agence_cycle ORDER BY semaine DESC LIMIT 1').fetchone()
        titres = dict(db.execute('SELECT route, titre FROM ref_page').fetchall())
    for s in sujets:
        s['titre'] = (json.loads(s['page']).get('h1') if s['page'] else None) or titres.get(s['route']) or s['route']
    bilan = {'proposees': sum(1 for s in sujets if s['cree_le'] >= depuis), 'validees': sum(1 for s in sujets if s['statut'] == 'valide' and (s['decide_le'] or '') >= depuis),
             'a_valider': sum(1 for s in sujets if s['statut'] == 'a_valider'), 'etapes': len(etapes), 'echecs': sum(1 for e in etapes if e['statut'] == 'echec'),
             'tokens': sum(e['tokens'] or 0 for e in etapes)}
    quota = quota_codex.actuel()
    travail = [{'role': a.ETAPES[e['nom']][0], 'quoi': e['nom'], 'etat': 'en_cours'} for e in etapes if e['statut'] == 'en_cours']
    par_id = {s['id']: s for s in sujets}
    for e in a.etapes_a_faire(chemin):
        maintenant_ok = creneaux.peut_lancer(e['creneau'], e['echeance'], instant, quota)
        travail.append({'role': a.ETAPES[e['nom']][0], 'quoi': (par_id[e['sujet']]['titre'] if e['sujet'] in par_id else e['nom']), 'etat': 'attente' if maintenant_ok else 'nuit'})
    vignette = lambda s: f"/agence/vignette/{s['id']}.png" if s['page'] else None
    prochaines = sorted(({'quand': datetime.fromisoformat(s['publier_le']), 'titre': s['titre'], 'route': s['route'], 'etat': 'programmee', 'lien': '/agence', 'vignette': vignette(s)}
                         for s in sujets if s['statut'] == 'valide' and s['publier_le'] and datetime.fromisoformat(s['publier_le']) >= instant), key=lambda x: x['quand'])
    attente = [{'quand': datetime.fromisoformat(s['maj_le']).astimezone(a.PARIS), 'titre': s['titre'], 'route': s['route'], 'etat': 'a_valider', 'lien': f"/a-valider#agence-{s['id']}", 'vignette': vignette(s)}
               for s in sujets if s['statut'] == 'a_valider']
    rapports = None
    if dernier:
        rapports = {'semaine': dernier['semaine'], 'analyse': agence_rapports.rapport(dernier['semaine'], 'analyse', chemin), 'veille': agence_rapports.rapport(dernier['semaine'], 'veille', chemin)}
    etat = 'pause' if creneaux.quota_atteint(instant, quota) else ('nuit' if creneaux.periode_nuit(instant) else 'active')
    return {'bilan': bilan, 'travail': travail[:6], 'prochaines': (attente + prochaines)[:6], 'rapports': rapports, 'etat': etat,
            'prochain_cycle': a.prochaine_ouverture(instant, chemin), 'a_valider': [s for s in sujets if s['statut'] == 'a_valider']}


def donnees(chemin=None):
    """Tout l'accueil SEO ; sans cerveau (installation neuve, tests), un accueil vide mais lisible."""
    if not (chemin or cerveau.BASE).is_file():
        return None
    return {'search_console': search_console(chemin), 'site': site(chemin), 'agence': agence(chemin=chemin)}


def est_marque(requete):
    """Recherche de la marque (« la belle table », « labelle table », fautes comprises) : elle ne dit rien du SEO hors marque."""
    from coordination.referentiel import cle
    k = cle(requete).replace(' ', '')
    return 'belletabl' in k or 'labelle' in k


def statistiques(chemin=None):
    """La page Statistiques, comme celle de noctua mais pour le site : Search Console sur toute la période disponible
    (28 jours au plus), opportunités, mesures des pages publiées, et ce que coûte l'agence, étape par étape et page par page."""
    from coordination import agence_rapports, google_seo
    sc = search_console(chemin)
    sortie = {'search_console': sc, 'opportunites': [], 'requetes': [], 'pages': [], 'periode': None}
    if sc['branchee']:
        debut, fin = sc['series'][0]['jour'].isoformat(), sc['series'][-1]['jour'].isoformat()
        sortie['periode'] = {'du': debut, 'au': fin, 'jours': len(sc['series']),
                             'clics': sum(p['clics'] for p in sc['series']), 'impressions': sum(p['impressions'] for p in sc['series'])}
        with agence_rapports.connecter(chemin) as db:
            agregat = lambda cle: [dict(r) for r in db.execute(
                f'SELECT {cle}, sum(clics) AS clics, sum(impressions) AS impressions, round(sum(position*impressions)/max(sum(impressions),1), 1) AS position '
                f'FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY {cle} ORDER BY impressions DESC LIMIT 15', (debut, fin))]
            sortie['requetes'], sortie['pages'] = agregat('requete'), agregat('route')
            toutes = db.execute('SELECT requete, sum(impressions), sum(clics) FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY requete', (debut, fin)).fetchall()
        marque = [r for r in toutes if est_marque(r[0])]
        sortie['marque'] = {'marque': sum(r[1] for r in marque), 'hors_marque': sum(r[1] for r in toutes) - sum(r[1] for r in marque),
                            'clics_marque': sum(r[2] for r in marque), 'clics_hors_marque': sum(r[2] for r in toutes) - sum(r[2] for r in marque)}
        jours = max(1, min(28, len(sc['series']) // 2))
        sortie['opportunites'] = google_seo.detecteurs(jours=jours, chemin=chemin).get('opportunites', [])[:10]
    with a.connecter(chemin) as db:
        par_etape = [dict(r) for r in db.execute("""SELECT nom, count(*) AS passages, coalesce(sum(tokens), 0) AS tokens, sum(statut='echec') AS echecs,
                                                     round(avg(CASE WHEN statut='fait' THEN tokens END)) AS moyenne FROM agence_etape GROUP BY nom""")]
        par_page = [dict(r) for r in db.execute("""SELECT s.id, s.route, s.statut, s.corrections, s.reprises, s.page, s.publier_le, coalesce(sum(e.tokens), 0) AS tokens
                                                    FROM agence_sujet s LEFT JOIN agence_etape e ON e.sujet = s.id GROUP BY s.id ORDER BY s.cree_le DESC""")]
        titres = dict(db.execute('SELECT route, titre FROM ref_page').fetchall())
    ordre = list(a.ETAPES)
    par_etape.sort(key=lambda x: ordre.index(x['nom']) if x['nom'] in ordre else 99)
    for x in par_etape:
        x['role'] = a.ETAPES.get(x['nom'], (x['nom'],))[0]
    for s in par_page:
        s['titre'] = (json.loads(s['page']).get('h1') if s['page'] else None) or titres.get(s['route']) or s['route']
        s['reprises'] = len(json.loads(s['reprises']));s['libelle'] = a.STATUT_PAGE.get(s['statut'], (a.LIBELLES.get(s['statut'], s['statut']), ''))[0]
    decidees = [s for s in par_page if s['statut'] in ('valide', 'refuse', 'abandonne')]
    sortie['agence'] = {'par_etape': par_etape, 'par_page': par_page, 'tokens': sum(x['tokens'] for x in par_etape),
                        'pages_validees': sum(1 for s in par_page if s['statut'] == 'valide'),
                        'sans_correction': round(100 * sum(1 for s in decidees if s['statut'] == 'valide' and not s['corrections'] and not s['reprises']) / len(decidees)) if decidees else None,
                        'tokens_par_page': round(sum(s['tokens'] for s in par_page) / len(par_page)) if par_page else None}
    sortie['mesures'] = google_seo.mesurer_modifications(chemin)[:15]
    return sortie
