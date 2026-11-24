import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau as c, referentiel as r
from tests.test_cerveau import classeur


def ligne(n, *cellules):
    return f'<row r="{n}">' + ''.join(f'<c r="{chr(65 + i)}{n}" t="inlineStr"><is><t>{v}</t></is></c>' for i, v in enumerate(cellules) if v != '') + '</row>'


PAGES = (ligne(1, 'URL', 'Mot-clé principal', 'Volume/mois', 'KD', 'Niveau', 'Porte', 'Silo', 'Phase', 'Page parente', 'Nb sous-pages', 'Nb mots-clés intégrés', 'Pages voisines', 'H1 proposé', 'Bouton principal')
         + ligne(2, '/', 'Accueil', '40500', '', 'Accueil', '', 'Accueil', '', '', '3', '0', '', 'La table', 'Rendez-vous')
         + ligne(3, '/plateaux-aperitifs/', 'plateau apéritif', '1900', '15', 'Pilier', 'À terre', 'Plateaux et apéritifs', 'Phase 1', '/', '', '', '', 'Plateaux', 'Commander')
         + ligne(4, '/plateaux-aperitifs/vieux/planche-charcuterie-apero/', 'planche charcuterie apero', '320', '12', 'Sous-page', 'À terre', 'Plateaux et apéritifs', 'Phase 1', '/plateaux-aperitifs/', '', '', '', '', '')
         + ligne(5, '/buffets/', 'buffet traiteur', '2400', '30', 'Pilier', 'À terre', 'Buffets', 'Phase 2', '/', '', '', '', '', ''))
MOTS = ligne(1, 'Mot-clé', 'Volume/mois', 'KD', "Page qui l'accueille (URL)", 'Page', 'Placement', 'URL sans page propre') + ligne(2, 'Plateau Apéro', '880', '20', '/plateaux-aperitifs/', 'p', 'H2', '')
LIENS = (ligne(1, 'URL départ', 'Page de départ', 'Emplacement', 'Texte du lien', 'URL arrivée', "Page d'arrivée", 'Type', 'Sur toutes les pages')
         + ligne(2, '/buffets/', 'b', 'Bouton principal', 'Commander', '@shop', 'boutique', 'Bouton', 'non')
         + ligne(3, '/', 'a', 'Menu, en haut', 'buffets', '/buffets/', 'b', 'Menu', 'oui'))
HAUT = ligne(1, 'Mot-clé', 'Volume/mois', 'KD', 'Source', 'Décision')
ARCHI = {'site': 'x', 'generated': '2026-11-03', 'scope': 's', 'global': {'header': [{'label': 'Logo', 'to': '/'}], 'footer': {'legal': ['/cgv/']}, 'breadcrumb': '', 'commander': ''},
         'pages': [{'route': '/', 'title': 'Accueil', 'type': 'home', 'template': 'HomePage', 'parent': None, 'silo': None, 'links': [{'to': '/plateaux-aperitifs/', 'where': 'Occasions', 'anchor': 'Plateaux'}], 'incoming': 0},
                   {'route': '/plateaux-aperitifs/', 'title': 'Plateaux et apéritifs', 'type': 'pillar', 'template': 'PillarPage', 'parent': '/', 'silo': 'plateaux', 'links': [], 'incoming': 1},
                   {'route': '/plateaux-aperitifs/planche-charcuterie-apero/', 'title': 'Planche charcuterie apero', 'type': 'page', 'template': 'ContentPage', 'parent': '/plateaux-aperitifs/', 'silo': 'plateaux', 'links': [], 'incoming': 0},
                   {'route': '/plateaux-aperitifs/plateau-apero/', 'title': 'Plateau apéro', 'type': 'page', 'template': 'ContentPage', 'parent': '/plateaux-aperitifs/', 'silo': 'plateaux', 'links': [], 'incoming': 0, 'optional': True},
                   {'route': '/cgv/', 'title': 'CGV', 'type': 'static', 'template': 'Legal', 'parent': '/', 'silo': None, 'links': [], 'incoming': 0}]}
MD = '# Architecture\n\n## 1. Règles générales\n\n- **Une route = une page statique**.\n- Texte d’ancre = titre de la page cible.\n\n## 3. Gabarits\n\n| Gabarit | Pages | Blocs |\n| --- | --- | --- |\n| HomePage | 1 | Hero · FAQ |\n'


class OutilsTests(unittest.TestCase):
    def test_cle_et_route(self):
        self.assertEqual(r.cle('Planche  Apéro’s'), r.cle('planche apero s'))
        self.assertEqual(r.route('https://www.labelle-table.com/Contact-Us'), '/contact-us/');self.assertEqual(r.route('/'), '/')
        self.assertEqual(r.route('@shop'), r.BOUTIQUE);self.assertEqual(r.nombre('1 300'), 1300);self.assertIsNone(r.nombre('n/a'))


class ConstructionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name);src = d / 'donnees';(src / 'architecture').mkdir(parents=True)
        (src / 'LBT_plan_du_site_data.xlsx').write_bytes(classeur({'Pages': PAGES, 'Mots-clés intégrés': MOTS, 'Liens': LIENS, 'Haut de gamme': HAUT}))
        (src / 'architecture/site-architecture.json').write_text(json.dumps(ARCHI, ensure_ascii=False));(src / 'architecture/SITE-ARCHITECTURE.md').write_text(MD)
        (src / 'KeywordOverview_mesures_MCP_echantillon.csv').write_text('base,keyword,search_volume,kd,date_capture,source,note\nfr,plateau apéritif,2400,15,2026-10-28,MCP,\nfr,plateau apéro,880,20,2026-10-28,MCP,\n')
        patcher = patch.multiple(c, ARCHIVE=d / 'archive', ROOT=d);patcher.start();self.addCleanup(patcher.stop)
        self.base = d / 'cerveau.sqlite';c.importer_dossier(src, self.base);self.bilan = r.construire(self.base)
        self.db = sqlite3.connect(self.base)

    def test_reference_json_et_vision_du_classeur(self):
        pages = dict(self.db.execute('SELECT route, statut FROM ref_page').fetchall())
        self.assertEqual(pages['/buffets/'], 'vision');self.assertEqual(pages['/cgv/'], 'a_construire')
        # Page déplacée : la route du JSON l'emporte, les données SEO du classeur la suivent.
        self.assertNotIn('/plateaux-aperitifs/vieux/planche-charcuterie-apero/', pages)
        self.assertEqual(self.db.execute("SELECT mot_cle, ancienne_route FROM ref_page WHERE route='/plateaux-aperitifs/planche-charcuterie-apero/'").fetchone(),
                         ('planche charcuterie apero', '/plateaux-aperitifs/vieux/planche-charcuterie-apero/'))
        self.assertEqual(dict(self.db.execute('SELECT id, statut FROM ref_silo').fetchall()), {'plateaux': 'a_construire', 'buffets': 'vision'})

    def test_mots_cles_conflits_et_rapprochement(self):
        self.assertEqual(self.db.execute("SELECT volume, source_retenue FROM ref_mot_cle WHERE cle='plateau aperitif'").fetchone(), (2400, 'Keyword Overview'))
        conflit = self.db.execute("SELECT valeurs FROM ref_conflit WHERE cle='plateau aperitif' AND champ='volume'").fetchone()[0]
        self.assertIn('Classeur : 1900', conflit);self.assertIn('Keyword Overview : 2400', conflit)
        # Page du JSON sans données du classeur : son titre « Plateau apéro » retrouve le mot-clé « Plateau Apéro ».
        self.assertEqual(self.db.execute("SELECT mot_cle, volume FROM ref_page WHERE route='/plateaux-aperitifs/plateau-apero/'").fetchone(), ('Plateau Apéro', 880))

    def test_liens_regles_et_sources_absentes(self):
        liens = self.db.execute('SELECT depart, arrivee, portee, source FROM ref_lien').fetchall()
        self.assertIn(('/buffets/', r.BOUTIQUE, 'contenu', 'classeur'), liens)  # @shop devient la boutique externe
        self.assertIn(('*', '/cgv/', 'global', 'architecture'), liens)
        self.assertEqual(self.bilan['anomalies'], {})
        self.assertEqual(self.db.execute('SELECT count(*) FROM ref_regle').fetchone()[0], 2);self.assertEqual(self.db.execute('SELECT nom FROM ref_gabarit').fetchall(), [('HomePage',)])
        self.assertIn('domaines_comparaison_metrics_fr.csv', self.bilan['sources_absentes'])
        # Chaque ligne du référentiel remonte à la couche brute.
        prov = json.loads(self.db.execute("SELECT provenance FROM ref_page WHERE route='/buffets/'").fetchone()[0])[0]
        fid, onglet, numero = prov[1:].split(':')
        self.assertTrue(self.db.execute('SELECT 1 FROM ligne_brute WHERE fichier_id=? AND onglet=? AND numero=?', (int(fid), onglet, int(numero))).fetchone())

    def test_variante_decidee(self):
        r.decider('variante', 'apero plateau', {'route': '/plateaux-aperitifs/', 'note': 'même recherche'}, chemin=self.base)
        r.decider('variante', 'zzz', {'route': '/inconnue/'}, chemin=self.base);r.construire(self.base)
        lignes = sqlite3.connect(self.base).execute("SELECT cle, route, emplacement, source FROM ref_placement WHERE source='Décision'").fetchall()
        self.assertEqual(lignes, [('apero plateau', '/plateaux-aperitifs/', 'variante du mot-clé principal', 'Décision')])  # route inconnue ignorée

    def test_consigne_decidee_rejoint_les_regles(self):
        r.decider('consigne', 'orthographe', {'texte': 'Écrire « apéro » avec son accent.'}, chemin=self.base);r.construire(self.base)
        ligne = self.db.execute("SELECT section, texte, provenance FROM ref_regle WHERE provenance LIKE 'decision:consigne:%'").fetchone()
        self.assertEqual(tuple(ligne[:2]), (r.SECTION_DECISIONS, 'Écrire « apéro » avec son accent.'));self.assertTrue(ligne[2].startswith('decision:consigne:orthographe:'))

    def test_contenus_decides_priment_et_survivent(self):
        r.decider('h1', '/plateaux-aperitifs/planche-charcuterie-apero/', 'Planche charcuterie apéro à partager', chemin=self.base)
        r.decider('h1', '/plateaux-aperitifs/', 'Plateaux apéritifs livrés', chemin=self.base)  # remplace le H1 du classeur
        r.decider('title', '/plateaux-aperitifs/', 'Plateaux apéritifs | La Belle Table', chemin=self.base)
        r.decider('titre', '/cgv/', 'Conditions générales de vente', chemin=self.base);r.decider('titre', '/buffets/', 'Buffets', chemin=self.base)
        r.decider('publication', '/cgv/', 'plus_tard', chemin=self.base)
        r.decider('publication', '/', 'demain', chemin=self.base);r.decider('h1', '/inconnue/', 'X', chemin=self.base)
        bilan = r.construire(self.base);db = sqlite3.connect(self.base)
        self.assertEqual(db.execute("SELECT h1, title FROM ref_page WHERE route='/plateaux-aperitifs/'").fetchone(), ('Plateaux apéritifs livrés', 'Plateaux apéritifs | La Belle Table'))
        self.assertEqual(db.execute("SELECT h1 FROM ref_page WHERE route='/plateaux-aperitifs/planche-charcuterie-apero/'").fetchone()[0], 'Planche charcuterie apéro à partager')
        self.assertEqual(db.execute("SELECT publication FROM ref_page WHERE route='/cgv/'").fetchone()[0], 'plus_tard')
        self.assertIsNone(db.execute("SELECT publication FROM ref_page WHERE route='/'").fetchone()[0])
        self.assertTrue(json.loads(db.execute("SELECT provenance FROM ref_page WHERE route='/plateaux-aperitifs/'").fetchone()[0])[-1].startswith('decision:title:'))
        self.assertEqual(db.execute("SELECT titre FROM ref_page WHERE route='/cgv/'").fetchone()[0], 'Conditions générales de vente')
        self.assertEqual(db.execute("SELECT ancre FROM ref_lien WHERE arrivee='/buffets/'").fetchall(), [('buffets',)])  # ancre propre au menu : inchangée
        self.assertEqual(bilan['contenus'], {'titre': 2, 'h1': 2, 'title': 1, 'publication': 1})
        self.assertEqual(bilan['anomalies'], {'décision de contenu invalide': 1, 'décision sur une page inconnue': 1})

    def test_titre_corrige_corrige_les_ancres_qui_le_reprenaient(self):
        db = sqlite3.connect(':memory:');db.row_factory = sqlite3.Row
        db.executescript("CREATE TABLE ref_page(route TEXT PRIMARY KEY, titre TEXT, h1 TEXT, title TEXT, description TEXT, publication TEXT, provenance TEXT);"
                         "CREATE TABLE ref_lien(depart TEXT, arrivee TEXT, ancre TEXT);CREATE TABLE ref_anomalie(genre TEXT, cle TEXT, detail TEXT);" + r.TABLE_DECISION)
        db.execute("INSERT INTO ref_page(route, titre, provenance) VALUES('/planche-apero-bar/', 'Planche apero bar', '[]')")
        db.executemany('INSERT INTO ref_lien VALUES(?,?,?)', [('/a/', '/planche-apero-bar/', 'Planche apero bar'), ('/b/', '/planche-apero-bar/', 'Bar'), ('*', '/planche-apero-bar/', None)])
        db.execute("INSERT INTO decision(genre, cle, valeur, decide_le) VALUES('titre', '/planche-apero-bar/', '\"Planche apéro bar\"', '2026-11-10')")
        bilan = {};r._contenus(db, bilan)
        self.assertEqual(bilan['contenus'], {'titre': 1})
        self.assertEqual(db.execute('SELECT titre FROM ref_page').fetchone()[0], 'Planche apéro bar')
        self.assertEqual(sorted(tuple(x) for x in db.execute('SELECT depart, ancre FROM ref_lien')), [('*', None), ('/a/', 'Planche apéro bar'), ('/b/', 'Bar')])

    def test_reconstruction_identique(self):
        avant = self.db.execute('SELECT count(*) FROM ref_page').fetchone()[0];r.construire(self.base)
        self.assertEqual(sqlite3.connect(self.base).execute('SELECT count(*) FROM ref_page').fetchone()[0], avant)


if __name__ == '__main__':
    unittest.main()


CATALOGUE = (ligne(1, 'LA BELLE TABLE | Carte entreprises') + ligne(3, 'Format 38 × 28 × 5,5 cm • 5 à 6 convives')
             + ligne(5, 'Plateau', 'Prix HT', 'Prix TTC', 'Poids net / pièces', 'Convives', 'Composition proposée')
             + ligne(6, 'Le Jardin à Partager', '59', '64.9', 'Environ 1,75 kg', '5 à 6', 'Carottes  multicolores, radis.')
             + ligne(7, 'L’Apéritif du Marché', '79', '86.9', 'Environ 1,73 kg', '5 à 6', 'Mortadelle.'))
COMMISSIONS = ligne(1, 'Plateau', 'Prix HT', 'Commission HT') + ligne(2, 'Le Jardin à Partager', '59', '8.85')


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name);src = d / 'donnees';(src / 'architecture').mkdir(parents=True)
        (src / 'LBT_plan_du_site_data.xlsx').write_bytes(classeur({'Pages': PAGES, 'Mots-clés intégrés': MOTS, 'Liens': LIENS, 'Haut de gamme': HAUT}))
        (src / 'architecture/site-architecture.json').write_text(json.dumps(ARCHI, ensure_ascii=False));(src / 'architecture/SITE-ARCHITECTURE.md').write_text(MD)
        (src / 'catalogue').mkdir();(src / 'catalogue' / r.CATALOGUE).write_bytes(classeur({'Catalogue': CATALOGUE, 'Commissions': COMMISSIONS}))
        patcher = patch.multiple(c, ARCHIVE=d / 'archive', ROOT=d);patcher.start();self.addCleanup(patcher.stop)
        self.base = d / 'cerveau.sqlite';c.importer_dossier(src, self.base)
        r.decider('photo_produit', 'le-jardin-a-partager', {'photo': 'catalogue/photos/Legumes.png'}, chemin=self.base)
        r.decider('photo_produit', 'plateau-disparu', {'photo': 'x.png'}, chemin=self.base)
        self.bilan = r.construire(self.base);self.db = sqlite3.connect(self.base)

    def test_plateaux_lus_sous_l_entete_avec_format_et_provenance(self):
        self.assertEqual(self.bilan['produits'], 2)
        jardin = self.db.execute("SELECT nom, prix_ttc, prix_ht, quantite, convives, format, composition, photo, provenance FROM ref_produit WHERE id='le-jardin-a-partager'").fetchone()
        self.assertEqual(jardin[:8], ('Le Jardin à Partager', 64.9, 59.0, 'Environ 1,75 kg', '5 à 6', 'Format 38 × 28 × 5,5 cm • 5 à 6 convives', 'Carottes multicolores, radis.', 'catalogue/photos/Legumes.png'))
        fid, onglet, numero = jardin[8].split()[0][1:].split(':')
        self.assertEqual((onglet, numero), ('Catalogue', '6'))
        self.assertIn('decision:photo_produit:', jardin[8])
        self.assertTrue(self.db.execute("SELECT 1 FROM ref_produit WHERE id='l-aperitif-du-marche'").fetchone())

    def test_commissions_hors_referentiel_et_anomalies(self):
        # L'onglet « Commissions » reste dans la couche brute, jamais dans le référentiel.
        self.assertTrue(self.db.execute("SELECT 1 FROM ligne_brute WHERE onglet='Commissions'").fetchone())
        self.assertNotIn('8.85', json.dumps(self.db.execute('SELECT * FROM ref_produit').fetchall()))
        anomalies = set(self.db.execute("SELECT genre, cle FROM ref_anomalie WHERE genre LIKE '%photo%'").fetchall())
        self.assertEqual(anomalies, {('photo pour un produit inconnu', 'plateau-disparu'), ('produit sans photo', 'l-aperitif-du-marche')})

    def test_fiches_produit_sur_decision(self):
        self.assertEqual(self.bilan['fiches_produit'], 0)
        r.decider('fiches_produit', 'catalogue', {'parent': '/plateaux-aperitifs/', 'gabarit': 'ProductPage'}, chemin=self.base)
        r.decider('description', '/plateaux-aperitifs/l-aperitif-du-marche/', 'Description validée.', chemin=self.base)
        bilan = r.construire(self.base);db = sqlite3.connect(self.base);db.row_factory = sqlite3.Row
        self.assertEqual(bilan['fiches_produit'], 2)
        p = db.execute("SELECT * FROM ref_page WHERE route='/plateaux-aperitifs/le-jardin-a-partager/'").fetchone()
        self.assertEqual((p['titre'], p['h1'], p['gabarit'], p['parent'], p['silo'], p['statut'], p['type']),
                         ('Le Jardin à Partager', 'Le Jardin à Partager', 'ProductPage', '/plateaux-aperitifs/', None, 'a_construire', 'product'))
        self.assertLessEqual(len(p['title']), 60);self.assertLessEqual(len(p['description']), 160)
        self.assertNotIn('€', p['description']);self.assertIn('pour 5 à 6 convives', p['description']);self.assertIn('Carottes multicolores', p['description']);self.assertNotIn('59', p['description'])
        # Une décision « description » prime sur la description tirée du catalogue.
        self.assertEqual(db.execute("SELECT description FROM ref_page WHERE route='/plateaux-aperitifs/l-aperitif-du-marche/'").fetchone()[0], 'Description validée.')
        self.assertEqual(db.execute("SELECT count(*) FROM ref_lien WHERE depart='/plateaux-aperitifs/' AND emplacement=?", (r.EMPLACEMENT_FICHES,)).fetchone()[0], 2)
        self.assertFalse(db.execute("SELECT 1 FROM ref_anomalie WHERE cle LIKE '/plateaux-aperitifs/l%'").fetchone())

    def test_fusion_absorbe_la_page_et_ses_liens(self):
        r.decider('fusion', '/plateaux-aperitifs/planche-charcuterie-apero/', {'dans': '/plateaux-aperitifs/'}, chemin=self.base)
        r.decider('fusion', '/boucle-a/', {'dans': '/boucle-b/'}, chemin=self.base);r.decider('fusion', '/boucle-b/', {'dans': '/boucle-a/'}, chemin=self.base)
        bilan = r.construire(self.base);db = sqlite3.connect(self.base)
        self.assertEqual(bilan['fusions'], 1)
        self.assertEqual(db.execute("SELECT statut FROM ref_page WHERE route='/plateaux-aperitifs/planche-charcuterie-apero/'").fetchone()[0], 'fusionnee')
        self.assertFalse(db.execute("SELECT 1 FROM ref_placement WHERE route='/plateaux-aperitifs/planche-charcuterie-apero/'").fetchone())
        self.assertFalse(db.execute("SELECT 1 FROM ref_lien WHERE arrivee='/plateaux-aperitifs/planche-charcuterie-apero/' OR depart='/plateaux-aperitifs/planche-charcuterie-apero/'").fetchone())
        self.assertFalse(db.execute("SELECT 1 FROM ref_lien WHERE depart=arrivee").fetchone())
        self.assertEqual({k for (k,) in db.execute("SELECT cle FROM ref_anomalie WHERE genre='fusion impossible'")}, {'/boucle-a/', '/boucle-b/'})
        from coordination import plan_site, outils_seo
        with patch.object(outils_seo, 'redirections_a_prevoir', return_value=[]):
            routes = {p['route'] for p in plan_site.export(self.base)['pages']}
        self.assertNotIn('/plateaux-aperitifs/planche-charcuterie-apero/', routes);self.assertIn('/plateaux-aperitifs/', routes)

    def test_page_ajoutee_puis_creee(self):
        r.decider('page_ajoutee', '/plateaux-aperitifs/nouvelle/', {'titre': 'Nouvelle', 'parent': '/plateaux-aperitifs/', 'silo': 'plateaux', 'gabarit': 'ContentPage', 'mot_cle': 'mot nouveau'}, chemin=self.base)
        r.decider('page_ajoutee', '/orpheline/', {'titre': 'X', 'parent': '/inconnu/'}, chemin=self.base)
        r.decider('creation', '/plateaux-aperitifs/nouvelle/', {'gabarit': 'ContentPage', 'liens': [{'depart': '/plateaux-aperitifs/', 'arrivee': '/plateaux-aperitifs/nouvelle/', 'ancre': 'Nouvelle', 'emplacement': 'Bloc'}]}, chemin=self.base)
        bilan = r.construire(self.base);db = sqlite3.connect(self.base)
        self.assertEqual((bilan['pages_ajoutees'], bilan['creations']), (1, 1))
        self.assertEqual(db.execute("SELECT statut, mot_cle FROM ref_page WHERE route='/plateaux-aperitifs/nouvelle/'").fetchone(), ('a_construire', 'mot nouveau'))
        self.assertTrue(db.execute("SELECT 1 FROM ref_placement WHERE route='/plateaux-aperitifs/nouvelle/' AND emplacement='principal'").fetchone())
        self.assertTrue(db.execute("SELECT 1 FROM ref_anomalie WHERE genre='page ajoutée impossible' AND cle='/orpheline/'").fetchone())

    def test_catalogue_absent_signale_sans_bloquer(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name);src = d / 'donnees';(src / 'architecture').mkdir(parents=True)
        (src / 'LBT_plan_du_site_data.xlsx').write_bytes(classeur({'Pages': PAGES, 'Mots-clés intégrés': MOTS, 'Liens': LIENS, 'Haut de gamme': HAUT}))
        (src / 'architecture/site-architecture.json').write_text(json.dumps(ARCHI, ensure_ascii=False));(src / 'architecture/SITE-ARCHITECTURE.md').write_text(MD)
        with patch.multiple(c, ARCHIVE=d / 'archive', ROOT=d):
            c.importer_dossier(src, d / 'b.sqlite');bilan = r.construire(d / 'b.sqlite')
        self.assertEqual(bilan['produits'], 0);self.assertIn(r.CATALOGUE, bilan['sources_absentes'])

    def test_outil_fiches_et_export(self):
        from coordination import outils_seo, plan_site, recherche
        cat = outils_seo.catalogue(chemin=self.base)
        self.assertEqual([p['nom'] for p in cat['produits']], ['Le Jardin à Partager', 'L’Apéritif du Marché']);self.assertIn('TTC', cat['remarque'])
        self.assertIn('catalogue', outils_seo.OUTILS)
        recherche.construire_fiches(self.base)
        fiche = self.db.execute("SELECT texte FROM ref_fiche WHERE id='produit:le-jardin-a-partager'").fetchone()[0]
        self.assertIn('64,90 € TTC', fiche);self.assertNotIn('59', fiche)
        with patch.object(outils_seo, 'redirections_a_prevoir', return_value=[]):
            produits = plan_site.export(self.base)['produits']
        self.assertEqual(produits[0]['photo'], 'catalogue/photos/Legumes.png');self.assertNotIn('prix_ht', produits[0])
