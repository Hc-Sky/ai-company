from datetime import datetime
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import agence_rapports as ar, agence_seo as a, agence_superviseur as sv, apercu_site, cerveau as c, lessons, plan_site, referentiel as r
from tests.test_cerveau import classeur
from tests.test_referentiel import ARCHI, HAUT, MD, MOTS, ligne

PILIER, SOEUR, NOUVELLE = '/plateaux-aperitifs/', '/plateaux-aperitifs/planche-charcuterie-apero/', '/plateaux-aperitifs/plateau-apero-chic/'
PAGES = (ligne(1, 'URL', 'Mot-clé principal', 'Volume/mois', 'KD', 'Niveau', 'Porte', 'Silo', 'Phase', 'Page parente', 'Nb sous-pages', 'Nb mots-clés intégrés', 'Pages voisines', 'H1 proposé', 'Bouton principal')
         + ligne(2, '/', 'Accueil', '40500', '', 'Accueil', '', 'Accueil', '', '', '3', '0', '', 'La table', 'Rendez-vous')
         + ligne(3, PILIER, 'plateau apéritif', '1900', '15', 'Pilier', 'À terre', 'Plateaux et apéritifs', 'Phase 1', '/', '', '', '', 'Plateaux', 'Commander')
         + ligne(4, '/plateaux-aperitifs/vieux/planche-charcuterie-apero/', 'planche charcuterie apero', '320', '12', 'Sous-page', 'À terre', 'Plateaux et apéritifs', 'Phase 1', PILIER, '', '', '', '', '')
         + ligne(5, '/buffets/', 'buffet traiteur', '2400', '30', 'Pilier', 'À terre', 'Buffets', 'Phase 2', '/', '', '', '', '', '')
         + ligne(6, NOUVELLE, 'plateau apéro chic', '720', '10', 'Sous-page', 'À terre', 'Plateaux et apéritifs', 'Phase 1', PILIER, '', '', '', '', ''))
LIENS = (ligne(1, 'URL départ', 'Page de départ', 'Emplacement', 'Texte du lien', 'URL arrivée', "Page d'arrivée", 'Type', 'Sur toutes les pages')
         + ligne(2, NOUVELLE, 'n', 'Pages voisines, en bas', 'planche charcuterie apero', SOEUR, 's', 'Contextuel', 'non'))
ANALYSE = {'synthese': 'Semaine calme : aucune donnée Search Console.', 'chiffres': [{'libelle': 'clics', 'valeur': '9999', 'comparaison': ''}],
           'recommandations': [{'action': 'Créer les sous-pages À terre', 'pourquoi': 'architecture validée'}], 'limites': ['GA4 absent']}
VEILLE = {'synthese': 'Les concurrents publient des guides de présentation.',
          'concurrents': [{'domaine': 'exemple.fr', 'observations': 'guides saisonniers', 'url': 'https://exemple.fr/guides'}, {'domaine': 'sans-source.fr', 'observations': 'x'}],
          'sujets': [{'sujet': 'plateau apéro chic pour Noël', 'pourquoi': 'recherches de fin d’année', 'sources': ['https://exemple.fr/noel', 'javascript:alert(1)'], 'route': NOUVELLE},
                     {'sujet': 'location de vaisselle', 'pourquoi': 'souvent demandé', 'sources': [], 'route': '/location/'}],
          'questions': [{'question': 'Combien de pièces par personne ?', 'source': 'https://exemple.fr/faq'}], 'recommandations': ['Soigner la présentation']}
PROMESSES = 'Promesses autorisées : commande 24 h/24, 7 j/7 ; livraison de Monaco à Saint-Tropez.'


def phrase(n, debut):
    racine = ''.join(ch for ch in debut if ch.isalpha())[:4]
    return (debut + ' ' + ' '.join(f'mot{racine}' + 'abcdefghij'[i % 10] + 'abcdefghij'[i // 10 % 10] + 'abcdefghij'[i // 100] for i in range(n - len(debut.split())))).strip()


def bonne_page(**autres):
    return {'h1': 'Plateau apéro chic pour vos réceptions', 'title': 'Plateau apéro chic livré | La Belle Table, Côte d’Azur',
            'description': 'Plateau apéro chic composé pièce par pièce et livré de Monaco à Saint-Tropez : commandez en ligne 24 h/24 ou demandez un devis pour votre réception.',
            'chapo': phrase(45, 'Le plateau apéro chic se partage'), 'pourquoi': 'mot-clé en tête',
            'textes': [{'titre': 'En détail', 'texte': phrase(360, 'Un plateau apéro chic') + f' [Plateaux et apéritifs]({PILIER})'}],
            'faq': [{'question': f'Question {i} ?', 'reponse': phrase(40, f'Réponse{i} claire')} for i in range(3)], **autres}



def setUpModule():
    # Le vrai mode « travailler maintenant » (.runtime) ne doit pas changer les créneaux des dates fictives des tests.
    global _sans_force, _dossier_force
    from coordination import creneaux
    _dossier_force = TemporaryDirectory()
    _sans_force = patch.object(creneaux, 'FORCE', Path(_dossier_force.name) / 'travailler-maintenant.json')
    _sans_force.start()


def tearDownModule():
    _sans_force.stop();_dossier_force.cleanup()


class AgenceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name);self.d = d;src = d / 'donnees';(src / 'architecture').mkdir(parents=True)
        (src / 'LBT_plan_du_site_data.xlsx').write_bytes(classeur({'Pages': PAGES, 'Mots-clés intégrés': MOTS, 'Liens': LIENS, 'Haut de gamme': HAUT}))
        (src / 'architecture/site-architecture.json').write_text(json.dumps(ARCHI, ensure_ascii=False));(src / 'architecture/SITE-ARCHITECTURE.md').write_text(MD)
        for garde in (patch.multiple(c, ARCHIVE=d / 'archive', ROOT=d, BASE=d / 'cerveau.sqlite'), patch.object(a, 'LECONS', d / 'lessons.sqlite'), patch.object(a, 'PRIVE', d / 'agence')):
            garde.start();self.addCleanup(garde.stop)
        self.base = d / 'cerveau.sqlite';c.importer_dossier(src, self.base)
        r.decider('consigne', 'promesses_autorisees', {'texte': PROMESSES}, 'test', self.base);r.construire(self.base)

    def faire(self, nom, reponse):
        """Une étape d'agent simulée : réservée, puis sa réponse reçue comme le ferait le worker."""
        e = a.prochaine_etape();self.assertEqual(e['nom'], nom)
        ident = a.commencer_etape(e)
        if nom == 'analyse':
            donnees = ar.donnees_analyse(e['semaine']);contenu, alertes = ar.lire_analyse(reponse, json.dumps(donnees, ensure_ascii=False, default=str))
            ar.enregistrer(e['semaine'], 'analyse', contenu, donnees, alertes);a.avancer_cycle(e['semaine'], 'analyse')
        elif nom == 'veille':
            donnees = ar.donnees_veille(e['semaine'])
            contenu, alertes = ar.lire_veille(reponse, {x['route'] for x in donnees['sujets_que_l_agence_peut_produire']})
            ar.enregistrer(e['semaine'], 'veille', contenu, donnees, alertes);a.avancer_cycle(e['semaine'], 'veille')
        elif nom == 'planning':
            a.creer_sujets(e['semaine'], a.lire_planning(reponse, a.candidats_avec_fiche()))
        elif nom == 'rebrief':
            a.recevoir_brief(e['sujet'], reponse)
        elif nom == 'redaction':
            a.recevoir_page(e['sujet'], reponse)
        else:
            a.recevoir_verdict(e['sujet'], reponse)
        a.finir_etape(ident, 'fait', tokens=1000)
        return e

    def rapports(self):
        a.ouvrir_cycle('2026-11-16')
        self.faire('analyse', ANALYSE);self.faire('veille', VEILLE)

    def planning(self):
        self.rapports()
        return self.faire('planning', {'sujets': [{'route': NOUVELLE, 'pourquoi': '720 recherches, porte À terre', 'intention': 'recevoir avec élégance', 'angle': 'réception chic',
                                                   'plan': ['Composer', 'Présenter'], 'points': ['livraison de Monaco à Saint-Tropez'], 'liens': [PILIER, '/cgv/', '/inconnue/'], 'bouton': 'Commander'},
                                                  {'route': '/hors-candidats/', 'pourquoi': 'x', 'intention': 'x', 'angle': 'x', 'plan': [], 'points': [], 'liens': [], 'bouton': 'x'}]})

    def test_candidats_et_maillage_dans_l_architecture(self):
        self.assertEqual([x['route'] for x in a.candidats()], [NOUVELLE])  # le pilier /buffets/ de la vision n'est pas créable seul
        self.assertEqual(a.candidats()[0]['gabarit'], 'ContentPage')
        self.assertEqual(set(a.liens_permis(NOUVELLE)), {PILIER, SOEUR})  # jamais une page légale ni une page non construite
        liens = {(l['depart'], l['arrivee'], l['emplacement']) for l in a.maillage(NOUVELLE, 'ContentPage')}
        self.assertEqual(liens, {(NOUVELLE, PILIER, 'Fil d’Ariane + bloc « Pages liées » ↑'), (PILIER, NOUVELLE, 'Bloc « Par occasion / par besoin » (liste de liens)'),
                                 (NOUVELLE, SOEUR, 'Bloc « Pages liées » ↔ sœur'), (SOEUR, NOUVELLE, 'Bloc « Pages liées » ↔ sœur')})  # plateau-apero : optionnelle, pas publiée

    def test_planning_borne_aux_candidates_et_aux_liens_permis(self):
        self.planning()
        with a.connecter() as db:
            sujets = [dict(x) for x in db.execute('SELECT * FROM agence_sujet')]
        self.assertEqual([(s['route'], s['statut']) for s in sujets], [(NOUVELLE, 'a_rediger')])  # route hors candidates écartée
        self.assertEqual(json.loads(sujets[0]['brief'])['liens'], [PILIER])  # liens non permis retirés
        self.assertIsNone(a.ouvrir_cycle('2026-11-16'))  # un seul cycle par semaine
        consigne = a.consigne_planning('2026-11-16', a.candidats_avec_fiche())
        self.assertIn(PROMESSES, consigne);self.assertIn('Choisis exactement 2 pages', consigne);self.assertIn('<planning.json>', consigne)
        with self.assertRaises(ValueError):
            a.lire_planning({'sujets': [{'route': '/inconnue/'}]}, a.candidats_avec_fiche())

    def test_cycle_complet_jusqu_au_plan_du_site(self):
        self.planning()
        self.faire('redaction', bonne_page(chapo='Trop court.'))
        s = a.sujet(a.prochaine_etape()['sujet'])
        self.assertIn('## Page à relire', a.consigne_relecture(s, a.fiche(NOUVELLE), a.controles(NOUVELLE, json.loads(s['page']))))
        self.assertTrue(any('chapô' in x for x in a.controles(NOUVELLE, json.loads(s['page']))))
        self.faire('relecture', {'verdict': 'NEEDS_REVISION', 'findings': ['chapô trop court']})
        s = a.sujet(s['id']);self.assertEqual((s['statut'], s['corrections']), ('a_corriger', 1))
        self.assertIn('chapô trop court', a.consigne_redaction(s, a.fiche(NOUVELLE)))
        self.faire('redaction', bonne_page())
        self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        self.assertIsNone(a.prochaine_etape())
        [carte] = a.a_valider();self.assertEqual(carte['controles'], [])
        self.assertIn(datetime.fromisoformat(carte['creneau']).weekday(), a.JOURS_PUBLICATION)
        a.valider(carte['id'])
        page = next(p for p in plan_site.export()['pages'] if p['route'] == NOUVELLE)
        self.assertEqual((page['gabarit'], page['title'], page['au_lancement']), ('ContentPage', bonne_page()['title'], True))
        self.assertEqual(page['contenu']['textes'][0]['titre'], 'En détail')
        self.assertIn({'depart': PILIER, 'arrivee': NOUVELLE, 'ancre': 'plateau apéro chic', 'emplacement': 'Bloc « Par occasion / par besoin » (liste de liens)', 'portee': 'contenu'},
                      plan_site.export()['liens'])
        self.assertEqual(a.candidats(), [])  # créée : plus candidate
        with self.assertRaises(ValueError):
            a.valider(carte['id'])

    def test_relecture_bornee_puis_refus_motive_et_lecon(self):
        self.planning()
        for _ in range(a.MAX_CORRECTIONS + 1):
            self.faire('redaction', bonne_page())
            self.faire('relecture', {'verdict': 'NEEDS_REVISION', 'findings': ['angle trop proche du pilier']})
        [carte] = a.a_valider();self.assertEqual(carte['verdict']['findings'], ['angle trop proche du pilier'])  # vous tranchez
        with self.assertRaises(ValueError):
            a.refuser(carte['id'], 'non')
        self.assertEqual(a.refuser(carte['id'], 'Trop commercial, parlez de la présentation'), 'a_reprendre')
        s = a.sujet(carte['id']);self.assertIn('Trop commercial', a.consigne_redaction(s, a.fiche(NOUVELLE)))
        origines = sorted(l['origin'] for l in lessons.listing(a.LECONS, 'proposed'))
        self.assertEqual(origines, ['qa', 'qa', 'qa', 'result'])  # trois relectures en défaut, puis votre refus motivé
        for n in range(a.MAX_REPRISES):
            self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
            self.assertEqual(a.refuser(carte['id'], f'Encore non, essai {n}'), 'a_reprendre' if n < a.MAX_REPRISES - 1 else 'refuse')
        self.assertIsNone(a.prochaine_etape())

    def test_rapports_de_l_analyste_et_de_la_veille(self):
        a.ouvrir_cycle('2026-11-16')
        self.assertEqual([e['nom'] for e in a.etapes_a_faire()], ['analyse'])
        donnees = ar.donnees_analyse('2026-11-16')
        self.assertEqual(donnees['search_console']['etat']['lignes'], 0)  # rien d'inventé quand rien n'est branché
        self.assertIn('Aucun : premier rapport.', ar.consigne_analyse('2026-11-16', donnees))
        self.faire('analyse', ANALYSE)
        self.assertEqual(ar.rapport('2026-11-16', 'analyse')['alertes'], ['chiffre absent des données : 9999'])
        self.assertEqual(a.etapes_a_faire()[0]['creneau'], 'nuit')  # la veille attend la nuit
        consigne = ar.consigne_veille('2026-11-16', ar.donnees_veille('2026-11-16'))
        self.assertIn('Cinq recherches au plus', consigne);self.assertIn(NOUVELLE, consigne);self.assertIn('Aucun : première veille.', consigne)
        self.faire('veille', VEILLE)
        v = ar.rapport('2026-11-16', 'veille')
        self.assertEqual([x['domaine'] for x in v['contenu']['concurrents']], ['exemple.fr'])  # sans URL : écartée
        self.assertEqual(v['contenu']['sujets'][0]['sources'], ['https://exemple.fr/noel'])  # seules les URL https
        self.assertEqual([(s['route'], s['hors_architecture']) for s in v['contenu']['sujets']], [(NOUVELLE, False), ('', True)])
        self.assertIn('observation sans URL écartée : sans-source.fr', v['alertes'])
        consigne = a.consigne_planning('2026-11-16', a.candidats_avec_fiche())
        self.assertIn("Rapport de l'analyste", consigne);self.assertIn('plateau apéro chic pour Noël', consigne)
        # La semaine suivante, la veille relit son rapport précédent.
        a.avancer_cycle('2026-11-16', 'planning');a.ouvrir_cycle('2026-11-23');self.faire('analyse', ANALYSE)
        self.assertIn('Les concurrents publient des guides', ar.consigne_veille('2026-11-23', ar.donnees_veille('2026-11-23')))

    def test_rapport_en_echec_n_arrete_pas_la_semaine(self):
        a.ouvrir_cycle('2026-11-16')
        for _ in range(a.MAX_ESSAIS):
            a.finir_etape(a.commencer_etape(a.prochaine_etape()), 'echec', erreur='réseau')
        self.assertEqual(a.prochaine_etape()['nom'], 'veille')
        self.assertEqual(a.vue()['cycles'][0]['erreur'], 'Nina, analyste SEO : réseau')
        self.assertEqual(ar.pour_planning('2026-11-16')["Rapport de l'analyste"], 'absent cette semaine (étape en échec ou pas encore faite)')

    def test_calendrier_de_l_agence(self):
        from datetime import date
        instant = datetime(2026, 11, 10, 16, 0, tzinfo=a.PARIS)
        self.assertEqual(a.prochaine_ouverture(instant), datetime(2026, 11, 15, 19, 0, tzinfo=a.PARIS))
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        self.assertEqual(a.prochaine_ouverture(instant), datetime(2026, 11, 22, 19, 0, tzinfo=a.PARIS))  # cycle du 16 ouvert d'avance
        [carte] = a.a_valider();a.valider(carte['id'], '2026-11-17T09:00:00+01:00')
        jours = a.calendrier(date(2026, 11, 16), instant=instant)
        elements = [(j.isoformat(), x['genre'], x['titre'], x.get('libelle') or x.get('etat')) for j, l in jours.items() for x in l]
        self.assertIn(('2026-11-17', 'page', bonne_page()['h1'], 'Prête à publier'), elements)  # à son créneau, le H1, pas le titre brut
        # Comme noctua : les étapes du cycle prévues, une carte chacune (analyse dimanche 19 h ; veille et planning la nuit).
        self.assertIn(('2026-11-22', 'tache', 'Analyse des statistiques', 'prévu'), elements)
        self.assertEqual([x['titre'] for x in jours[date(2026, 11, 22)] if x['genre'] == 'tache'], ['Analyse des statistiques'])
        self.assertEqual(a.strategie(date(2026, 11, 16))['sujets'][0]['route'], NOUVELLE)
        # Une page pas encore validée prend le premier mardi ou jeudi libre de la semaine que le cycle prépare.
        self.assertEqual(a.creneaux_des_pages(instant=instant)[0]['creneau'], datetime(2026, 11, 17, 9, 0, tzinfo=a.PARIS))

    def test_projet_paperclip_distinct_des_missions(self):
        projets = [{'id': 'INBOX', 'name': a.PROJET}]
        with patch.object(sv, 'api', return_value=projets), patch.object(sv, 'entreprise', return_value='C'), patch.object(m, 'config', return_value={'inbox_project_id': 'INBOX'}):
            with self.assertRaises(ValueError):
                sv.projet()

    def test_accueil_seo(self):
        from coordination import accueil_seo
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        d = accueil_seo.donnees()
        self.assertFalse(d['search_console']['branchee'])  # rien d'inventé sans Search Console
        self.assertEqual((d['site']['creees_par_l_agence'], d['agence']['bilan']['a_valider']), (0, 1))
        self.assertEqual(d['agence']['rapports']['analyse']['contenu']['synthese'], ANALYSE['synthese'])
        [carte] = a.a_valider();a.valider(carte['id'], '2099-01-06T09:00:00+01:00')
        d = accueil_seo.donnees()
        self.assertEqual(d['site']['creees_par_l_agence'], 1)
        self.assertEqual([(x['etat'], x['titre']) for x in d['agence']['prochaines']], [('programmee', bonne_page()['h1'])])

    def test_recommandation_retenue_pour_le_planning_et_lecon_du_relecteur(self):
        self.planning()
        self.assertEqual(ar.semaines(), ['2026-11-16']);self.assertEqual(ar.a_lire(), 1)
        ar.marquer_lu('2026-11-16');self.assertEqual(ar.a_lire(), 0)
        self.assertTrue(ar.retenir('2026-11-16', 0))
        self.assertIn('Créer les sous-pages À terre', json.dumps(ar.pour_planning('2026-11-16'), ensure_ascii=False))
        self.assertFalse(ar.retenir('2026-11-16', 0))  # un second clic la retire
        with self.assertRaises(ValueError):
            ar.retenir('2026-11-16', 9)
        self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'NEEDS_REVISION', 'findings': ['chapô trop générique']})
        [lecon] = lessons.listing(a.LECONS, 'proposed')  # comme agent_erreurs dans noctua
        self.assertIn('chapô trop générique', lecon['error']);self.assertEqual((lecon['origin'], lecon['roles']), ('qa', ['WRITER']))

    def test_statistiques_de_l_agence(self):
        from coordination import accueil_seo
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        s = accueil_seo.statistiques()
        self.assertEqual([e['nom'] for e in s['agence']['par_etape']], ['analyse', 'veille', 'planning', 'redaction', 'relecture'])
        self.assertEqual(s['agence']['tokens'], 5000);self.assertIsNone(s['agence']['sans_correction'])
        [carte] = a.a_valider();a.valider(carte['id'])
        self.assertEqual(accueil_seo.statistiques()['agence']['sans_correction'], 100)

    def test_corbeille_comme_noctua(self):
        from datetime import timedelta, timezone
        from coordination import corbeille
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'NEEDS_REVISION', 'findings': ['chapô trop long']})
        self.faire('redaction', bonne_page(h1='Plateau apéro chic, seconde version'));self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        [carte] = a.a_valider();a.refuser(carte['id'], 'Ton trop commercial')
        e = {x['motif']: x for x in corbeille.elements()}
        self.assertEqual(set(e), {'relecteur', 'refuse'})
        self.assertEqual((e['refuse']['h1'], e['refuse']['raison']), ('Plateau apéro chic, seconde version', 'Ton trop commercial'))
        self.assertTrue(e['refuse']['suppression'])  # analysée (leçon proposée) : supprimée 24 h après
        # Restaurer : la version revient dans « À valider », telle quelle.
        corbeille.restaurer(e['relecteur']['id'])
        s = a.sujet(carte['id'])
        self.assertEqual((s['statut'], json.loads(s['page'])['h1']), ('a_valider', bonne_page()['h1']))
        # Sans analyse : supprimée seulement si le disque est presque plein.
        ident = corbeille.mettre(s, 'refuse', 'x', 'en_attente')
        with self.assertRaises(ValueError):
            corbeille.supprimer(ident, libre_go=100)
        corbeille.supprimer(ident, libre_go=2)
        # Purge du battement : 24 h après l'analyse.
        self.assertEqual(corbeille.purger(datetime.now(timezone.utc) + timedelta(hours=1)), 0)
        self.assertEqual(corbeille.purger(datetime.now(timezone.utc) + timedelta(hours=25)), 1)
        # « Ne pas faire cette page » : la page part à la corbeille, sans analyse requise.
        a.abandonner(carte['id'])
        [x] = corbeille.elements();self.assertEqual((x['motif'], x['analyse']), ('abandonne', 'non_requise'))
        corbeille.restaurer(x['id']);self.assertEqual(a.sujet(carte['id'])['statut'], 'a_valider')

    def test_demander_une_modification_comme_noctua(self):
        from coordination import corbeille
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        [carte] = a.a_valider();avant = lessons.pending_count(a.LECONS)
        with self.assertRaises(ValueError):
            a.modifier(carte['id'], 'x')
        self.assertIsNone(a.modifier(carte['id'], 'Raccourcir le chapô'))
        s = a.sujet(carte['id'])
        self.assertEqual(s['statut'], 'a_modifier')
        self.assertEqual((lessons.pending_count(a.LECONS), corbeille.nombre()), (avant, 0))  # pas un refus : ni leçon tirée, ni corbeille
        self.assertEqual(a.etapes_a_faire()[0]['creneau'], 'nuit')
        self.assertIn('Demande de modification de l\'utilisateur (ce n\'est pas un refus)', a.consigne_redaction(s, a.fiche(NOUVELLE)))
        self.assertIn('Raccourcir le chapô', a.consigne_redaction(s, a.fiche(NOUVELLE)))
        self.faire('redaction', bonne_page(h1='Plateau apéro chic, version retouchée'));self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        [carte] = a.a_valider();self.assertEqual(carte['page']['h1'], 'Plateau apéro chic, version retouchée')
        # « L'angle et le texte », tout de suite, en règle : Nina revoit le brief en journée, puis le rédacteur réécrit.
        lecon = a.modifier(carte['id'], 'Viser plutôt les réceptions en entreprise', 'tout', immediat=True, en_regle=True)
        self.assertEqual([l['id'] for l in lessons.listing(a.LECONS, 'approved')], [lecon])
        [e] = a.etapes_a_faire();self.assertEqual((e['nom'], e['creneau']), ('rebrief', 'jour'))
        self.assertIn('Viser plutôt les réceptions en entreprise', a.consigne_rebrief(a.sujet(carte['id']), a.fiche(NOUVELLE)))
        self.faire('rebrief', {'sujets': [{'route': NOUVELLE, 'pourquoi': 'demande', 'intention': 'réception d’entreprise', 'angle': 'entreprise',
                                            'plan': ['Pour vos équipes'], 'points': ['livraison'], 'liens': [PILIER], 'bouton': 'Demander un devis'}]})
        s = a.sujet(carte['id'])
        self.assertEqual((s['statut'], json.loads(s['brief'])['angle']), ('a_modifier', 'entreprise'))

    def test_echecs_techniques_bornes(self):
        self.planning()
        for _ in range(a.MAX_ESSAIS):
            e = a.prochaine_etape();a.finir_etape(a.commencer_etape(e), 'echec', erreur='réseau')
        self.assertEqual(a.sujet(e['sujet'])['statut'], 'echec');self.assertIsNone(a.prochaine_etape())

    def test_reponses_entre_balises(self):
        self.assertEqual(a.bloc_json(['avant', 'x <page.json>```json\n{"h1": "a"}\n```</page.json>'], 'page.json'), {'h1': 'a'})
        with self.assertRaises(ValueError):
            a.bloc_json(['rien'], 'page.json')
        self.assertEqual(a.lire_verdict({'verdict': 'PASS', 'findings': ['un défaut']})['verdict'], 'NEEDS_REVISION')  # PASS avec défaut : incohérent

    def test_superviseur_du_dimanche(self):
        lances = []

        class Proc:
            pid = 999999

        def lancer(args, **_):
            lances.append(args);return Proc()
        calme = {'fenetres': {'cinq_heures': {'pct': 10}, 'semaine': {'pct': 30}}}
        with patch.object(sv, 'reconcilier'), patch.object(sv, 'missions_actives', return_value=False), patch.object(sv.quota_codex, 'actuel', return_value=calme), \
                patch.object(sv.lifecycle, 'maintenance', return_value=False):
            self.assertEqual(sv.planifier(datetime(2026, 11, 10, 22, 0, tzinfo=a.PARIS), lancer)['statut'], 'rien')  # mardi : pas de cycle
            self.assertEqual(sv.planifier(datetime(2026, 11, 15, 18, 55, tzinfo=a.PARIS), lancer)['statut'], 'rien')  # dimanche avant 19 h
            fait = sv.planifier(datetime(2026, 11, 15, 19, 5, tzinfo=a.PARIS), lancer)
            self.assertEqual((fait['cycle_ouvert'], fait['nom']), ('2026-11-16', 'analyse'))  # comme noctua : l'analyse à 19 h
            with a.connecter() as db:
                db.execute("UPDATE agence_etape SET statut='fait'");db.execute("UPDATE agence_cycle SET statut='a_veiller'")
            lances.clear()
            self.assertEqual(sv.planifier(datetime(2026, 11, 15, 21, 0, tzinfo=a.PARIS), lancer)['statut'], 'attente_nuit')  # la veille attend la nuit
            self.assertEqual(lances, [])
            fait = sv.planifier(datetime(2026, 11, 16, 0, 10, tzinfo=a.PARIS), lancer)
            self.assertEqual(fait['nom'], 'veille')
            self.assertTrue(lances[0][1].endswith('ops/executer-agence.py'))
            self.assertEqual(sv.planifier(datetime(2026, 11, 16, 0, 11, tzinfo=a.PARIS), lancer)['statut'], 'occupee')  # un agent à la fois
            with a.connecter() as db:
                db.execute("UPDATE agence_etape SET debut='2026-01-01T00:00:00+00:00'")
            sv.surveiller()  # processus disparu : échec, relancé ensuite
            with patch.object(sv.quota_codex, 'actuel', return_value={'fenetres': {'cinq_heures': {'pct': 95}, 'semaine': {'pct': 91}}}):
                self.assertEqual(sv.planifier(datetime(2026, 11, 16, 0, 12, tzinfo=a.PARIS), lancer)['statut'], 'quota')  # semaine au-delà du seuil
            with patch.object(sv, 'missions_actives', return_value=True):
                self.assertEqual(sv.planifier(datetime(2026, 11, 16, 0, 12, tzinfo=a.PARIS), lancer)['statut'], 'mission_en_cours')
            self.assertEqual(sv.planifier(datetime(2026, 11, 16, 0, 13, tzinfo=a.PARIS), lancer)['nom'], 'veille')
        with a.connecter() as db:
            self.assertEqual([x['essai'] for x in db.execute("SELECT essai FROM agence_etape WHERE nom='veille' ORDER BY debut")], [1, 2])

    def test_decision_passe_d_abord_par_paperclip(self):
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        [carte] = a.a_valider();a._maj(carte['id'], statut='a_valider', issue_id='ISS', interaction_id='INT')
        appels = []

        def api(methode, chemin, donnees=None):
            appels.append((methode, chemin, donnees))
            return [{'id': 'INT', 'status': 'pending'}] if methode == 'GET' else {}
        with patch.object(sv, 'api', side_effect=api):
            with self.assertRaises(ValueError):
                sv.decider(carte['id'], 'refuser', '')
            self.assertIn('reprend', sv.decider(carte['id'], 'refuser', 'Trop long'))
        self.assertIn(('POST', '/issues/ISS/interactions/INT/reject', {'reason': 'Trop long'}), appels)
        self.assertEqual(a.sujet(carte['id'])['statut'], 'a_reprendre')

    def test_validation_native_relue_depuis_paperclip(self):
        self.planning();self.faire('redaction', bonne_page());self.faire('relecture', {'verdict': 'PASS', 'findings': []})
        [carte] = a.a_valider();a._maj(carte['id'], statut='a_valider', issue_id='ISS', interaction_id='INT')
        with patch.object(sv, 'api', return_value=[{'id': 'INT', 'status': 'accepted'}]):
            sv.reconcilier()
        self.assertEqual(a.sujet(carte['id'])['statut'], 'valide')

    def test_apercu_avec_la_page_proposee(self):
        self.planning();self.faire('redaction', bonne_page())
        ident = a.sujet(a.prochaine_etape()['sujet'])['id']
        garde = patch.object(apercu_site, 'DOSSIER', a.PRIVE / 'apercus');garde.start();self.addCleanup(garde.stop)
        plan = apercu_site.plan_avec(ident)
        page = next(p for p in plan['pages'] if p['route'] == NOUVELLE)
        self.assertEqual((page['h1'], page['au_lancement'], page['porte']), (bonne_page()['h1'], True, 'À terre'))
        self.assertIn(PILIER, {l['depart'] for l in plan['liens'] if l['arrivee'] == NOUVELLE})
        sortie = a.PRIVE / 'apercus' / ident / NOUVELLE.strip('/');sortie.mkdir(parents=True)
        (sortie / 'index.html').write_text('<a href="/devis/">d</a><link href="/agence/apercu/x/_astro/a.css"><a href="//cdn">c</a>')
        cible, est_html = apercu_site.fichier(ident, NOUVELLE.strip('/'))
        self.assertTrue(est_html)
        self.assertEqual(apercu_site.html(ident, cible), f'<a href="/agence/apercu/{ident}/devis/">d</a><link href="/agence/apercu/x/_astro/a.css"><a href="//cdn">c</a>')
        self.assertIsNone(apercu_site.fichier(ident, '../../cerveau.sqlite'))
        self.assertIsNone(apercu_site.fichier('../x', ''))
        construits = []

        def executer(commande, **options):
            construits.append(commande);(Path(commande[commande.index('--outDir') + 1]) / 'index.html').parent.mkdir(parents=True, exist_ok=True)
            (Path(commande[commande.index('--outDir') + 1]) / 'index.html').write_text('ok')
            return subprocess.CompletedProcess(commande, 0, '', '')
        with patch.object(apercu_site, '_copier_source'), patch.object(apercu_site, 'SOURCE', self.d / 'source'), \
                patch.object(apercu_site, 'empreinte_source', return_value='site-v1') as source:
            (self.d / 'source').mkdir()
            apercu_site.assurer(ident, executer=executer);apercu_site.assurer(ident, executer=executer)
            self.assertEqual(len(construits), 1)  # reconstruit seulement si la page ou le site change
            source.return_value = 'site-v2';apercu_site.assurer(ident, executer=executer)
            self.assertEqual(len(construits), 2)  # le site a évolué (mise en page…) : l'aperçu suit
            self.assertIn(f'/agence/apercu/{ident}/', construits[0])
            self.assertIn(NOUVELLE, (self.d / 'source/seo/plan.json').read_text())


class CreneauxTests(unittest.TestCase):
    def test_regle_de_la_nuit_comme_noctua(self):
        from coordination import creneaux as cr
        h = lambda j, hh, mm=0: datetime(2026, 11, j, hh, mm, tzinfo=a.PARIS)
        sans = {'fenetres': {}}
        self.assertEqual(cr.autorises(h(17, 15), sans), ('jour',))  # de jour : rien de gourmand
        self.assertEqual(cr.autorises(h(17, 1), sans), cr.CRENEAUX)  # 1 h : la fenêtre ouverte finit à 6 h
        self.assertEqual(cr.autorises(h(17, 3, 30), sans), ('jour', 'nuit_suite'))  # finirait à 8 h 30 : seulement la suite
        self.assertEqual(cr.autorises(h(17, 4, 30), sans), ())  # finirait à 9 h 30 : la matinée serait entamée
        fenetre = {'fenetres': {'cinq_heures': {'pct': 40, 'reprise': h(17, 7).timestamp()}}}
        self.assertEqual(cr.autorises(h(17, 5), fenetre), cr.CRENEAUX)  # fenêtre déjà ouverte, finie à 7 h
        self.assertEqual(cr.autorises(h(17, 6, 30), fenetre), ())  # moins de 40 min avant sa fin
        # Échéance lundi midi : depuis le dimanche soir, la nuit suffit ; le lundi à 10 h, il faut le faire tout de suite.
        self.assertTrue(cr.peut_lancer('nuit', h(16, 12), h(16, 0, 30), sans))
        self.assertFalse(cr.peut_lancer('nuit', h(23, 12), h(17, 15), sans))
        self.assertTrue(cr.peut_lancer('nuit', h(16, 12), h(16, 10), sans))  # ne peut plus attendre : journée
        jour95 = {'fenetres': {'cinq_heures': {'pct': 95}, 'semaine': {'pct': 30}}}
        self.assertTrue(cr.quota_atteint(h(17, 15), jour95));self.assertFalse(cr.quota_atteint(h(17, 1), jour95))  # la nuit, 5 h jusqu'à 100 %


class AgenceFrontTests(unittest.TestCase):
    def test_onglet_et_validation_sans_cerveau(self):
        from tests.test_front import FrontTests
        t = FrontTests('test_pages_affichees_avec_les_donnees_reelles_et_echappees');t.setUp()
        try:
            self.assertEqual(t.client.get('/cerveau?vue=agence').status_code, 303)  # l'agence a sa page
            for page in ('/agence', '/rapport', '/statistiques', '/coulisses/statistiques', '/lecons', '/corbeille', '/reglages'):
                self.assertEqual(t.client.get(page).status_code, 200, page)
            self.assertEqual(t.client.get('/a-valider').status_code, 200)
            self.assertEqual(t.client.post('/agence/lancer').status_code, 403)  # sans origine : refusé
            self.assertEqual(t.client.get('/agence/apercu/zzz/').status_code, 409)
        finally:
            t.doCleanups()


if __name__ == '__main__':
    unittest.main()
