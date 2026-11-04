import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import dossier as d,missions as m
from rag import catalogues

EXTRAITS=[{'doc_id':'LBT-MENU','text':'Plateaux de fromages et charcuterie.','url':'https://exemple.test/menu','chunk':0,'sha256':'a','version':1}]


def preparer_dossier(tmp):
    folder=Path(tmp)/'mission';(folder/'profils').mkdir(parents=True);(folder/'execution').mkdir()
    for role in ['WRITER','QA','CMO','RESEARCH']:(folder/'profils'/(role+'.md')).write_text('Profil '+role)
    (folder/'brief.md').write_text('# Résumé\n\nRésume les offres.')
    (folder/'CONTEXTE.md').write_text('La Belle Table livre à bord.')
    (folder/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'LBT-MENU','title':'Menu','url':'https://exemple.test/menu','path':'sources/LBT-MENU.md'}]}))
    (folder/'execution/cadrage.json').write_text(json.dumps({'type':'analyse','summary':'Résumer','deliverables':['Note'],'source_ids':['LBT-MENU']}))
    (folder/'execution/livrable.md').write_text('# Note\n\nDeux offres.')
    return folder


class DossierTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.folder=preparer_dossier(tmp.name);self.tmp=Path(tmp.name)
        self.job={'issue_id':'c','identifier':'LAB-1','version':1,'context':'lbt','knowledge_binding':{'collection':'x'}}
        spec=importlib.util.spec_from_file_location('executer_dossier',Path(__file__).resolve().parents[1]/'ops/executer-mission.py')
        self.w=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.w)

    def consignes(self,job,stage,extraits=EXTRAITS,**kw):
        plan={'type':'analyse','summary':'Résumer','deliverables':['Note'],'source_ids':['LBT-MENU']}
        with patch.object(m,'JOBS',self.tmp/'jobs'),patch.object(m,'work',return_value=self.folder),patch.object(m,'plan',return_value=plan),patch.object(m,'config',return_value={'contexts':{}}),patch.object(self.w,'production_role',return_value='WRITER'),patch.object(self.w.capabilities,'guidance',return_value=''),patch.object(self.w.professions,'guidance',return_value=''),patch.object(self.w.dialogue,'transcript',return_value=''),patch.object(self.w,'clients',return_value=(object(),object())),patch.object(catalogues,'retrieve_ranked',return_value=extraits,**kw) as recherche:
            self.recherche=recherche;return self.w.instructions(job,stage)

    def test_production_recoit_son_dossier_sans_relire(self):
        texte=self.consignes(self.job,'WRITER')
        for repere in ['Dossier préparé','Résume les offres.','La Belle Table livre à bord.','LBT-MENU · Menu','Plateaux de fromages','· https://exemple.test/menu','Viser trois commandes']:self.assertIn(repere,texte)
        self.assertNotIn('Lire brief.md',texte)
        self.assertEqual(self.recherche.call_args.args[6],['LBT-MENU']);self.assertEqual(self.recherche.call_args.args[7],14)
        self.assertEqual(self.job['context_pack']['WRITER'],{'mode':'cible','extraits':1,'documents':1,'caracteres':self.job['context_pack']['WRITER']['caracteres'],'entiers':[],'fournis':['LBT-MENU']})

    def test_cadrage_n_ouvre_aucune_source(self):
        texte=self.consignes(self.job,'CMO')
        self.assertIn('Ne lister ni ouvrir aucun fichier',texte);self.assertIn('Ne lancer aucune commande',texte);self.assertIn('<cadrage.json>',texte);self.assertIn('devient une hypothèse',texte);self.assertNotIn('Viser trois commandes',texte)
        self.assertIn('Viser trois commandes',self.consignes(self.job,'WRITER'))

    def test_cadrage_lu_dans_la_reponse(self):
        run={'resultJson':{'stdout':'\n'.join(json.dumps(e) for e in [{'type':'item.completed','item':{'type':'agent_message','text':'Je regarde.'}},
            {'type':'item.completed','item':{'type':'agent_message','text':'<cadrage.md>\n# Cadrage\nTexte\n</cadrage.md>\n<cadrage.json>\n```json\n{"type":"analyse"}\n```\n</cadrage.json>'}}])}}
        texte=self.w.message_final(run);self.assertTrue(texte.startswith('<cadrage.md>'))
        self.assertTrue(self.w.cadrage_depuis_message(texte,self.folder))
        self.assertEqual((self.folder/'execution/cadrage.md').read_text(),'# Cadrage\nTexte\n');self.assertEqual(json.loads((self.folder/'execution/cadrage.json').read_text()),{'type':'analyse'})
        self.assertFalse(self.w.cadrage_depuis_message('Sans balise.',self.folder))
        with self.assertRaises(ValueError):self.w.cadrage_depuis_message('<cadrage.md>x</cadrage.md><cadrage.json>[1]</cadrage.json>',self.folder)
        self.assertEqual(self.w.message_final({}),'')

    def test_sources_courtes_donnees_en_entier_a_la_production_et_au_controle(self):
        (self.folder/'sources').mkdir(exist_ok=True);(self.folder/'sources/LBT-MENU.md').write_text('Plateau de légumes, 2 personnes, 36 €.')
        texte=self.consignes(self.job,'WRITER')
        self.assertIn('Sources choisies au cadrage, en entier',texte);self.assertIn('Plateau de légumes, 2 personnes, 36 €.',texte)
        self.assertFalse(self.recherche.called);self.assertEqual(self.job['context_pack']['WRITER']['entiers'],['LBT-MENU'])
        (self.folder/'execution/livrable.md').write_text('Prix 36 € (LBT-MENU).')
        controle=self.consignes(self.job,'QA')
        self.assertIn('Sources citées, en entier',controle);self.assertIn('Plateau de légumes',controle);self.assertIn('ne pas les rouvrir',controle)
        self.assertEqual(self.job['context_pack']['couverture'],{'citees':['LBT-MENU'],'fournies':['LBT-MENU'],'taux':100})

    def test_document_long_reste_a_la_recherche(self):
        (self.folder/'sources').mkdir(exist_ok=True);(self.folder/'sources/LBT-MENU.md').write_text('x'*5000)
        self.assertEqual(d.documents_entiers(self.folder,['LBT-MENU']),[])
        texte=self.consignes(self.job,'WRITER');self.assertTrue(self.recherche.called);self.assertNotIn('en entier',texte.split('Dossier préparé')[1].split('Règles')[0] if 'Règles' in texte else '')

    def test_production_et_controle_rendus_dans_la_reponse(self):
        textes=['Je lis.','<livrable.md>\nRécap\n</livrable.md>\n<visuel-1.html>\n<h1>T</h1>\n</visuel-1.html>\n<visuel-3.html>x</visuel-3.html>\n<autre.md>non</autre.md>']
        ecrits=self.w.ecrire_blocs(textes,self.folder,{'livrable.md','visuel-1.html','corrections.md'})
        self.assertEqual(ecrits,{'livrable.md','visuel-1.html'});self.assertEqual((self.folder/'execution/livrable.md').read_text(),'Récap\n')
        self.assertFalse((self.folder/'execution/visuel-3.html').exists());self.assertFalse((self.folder/'execution/autre.md').exists())
        self.w.ecrire_blocs(['<verdict-qa.json>{"verdict":"PASS"}</verdict-qa.json>','<verdict-qa.json>{"verdict":"NEEDS_REVISION"}</verdict-qa.json>'],self.folder,{'verdict-qa.json'})
        self.assertEqual(json.loads((self.folder/'execution/verdict-qa.json').read_text()),{'verdict':'NEEDS_REVISION'})
        with self.assertRaises(ValueError):self.w.ecrire_blocs(['<verdict-qa.json>[1]</verdict-qa.json>'],self.folder,{'verdict-qa.json'})
        with patch.object(m,'plan',return_value={'visuels':2,'type':'analyse'}):
            self.assertEqual(self.w.fichiers_attendus({},'WRITER_REVISION'),{'livrable.md','corrections.md','visuel-1.html','visuel-2.html','web-references-writer_revision.json'})
        with patch.object(m,'plan',return_value={'visuels':0,'rendus':['carte'],'type':'analyse'}):
            self.assertIn('carte.json',self.w.fichiers_attendus({},'WRITER_REPRISE_1'))
        self.assertEqual(self.w.fichiers_attendus({},'QA_RECHECK'),{'controle-qualite.md','verdict-qa.json','web-references-qa_recheck.json'})
        texte=self.consignes(self.job,'WRITER');self.assertIn('## Format de réponse',texte);self.assertIn('<livrable.md>',texte);self.assertNotIn('Produire uniquement execution/livrable.md',texte)
        self.assertIn('<verdict-qa.json>',self.consignes(self.job,'QA'))

    def test_cadrage_recoit_l_index_et_les_sources_de_l_activite_sans_recherche(self):
        (self.folder/'sources').mkdir(exist_ok=True);(self.folder/'sources/LBT-MENU.md').write_text('Menu de La Belle Table | traiteur\nPlateau de légumes 36 €.')
        (self.folder/'sources/CONC.md').write_text('Concurrent - plateaux\n'+'x'*500)
        (self.folder/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'CONC','brand':'Concurrent','url':'https://c.test','path':'sources/CONC.md'},{'doc_id':'LBT-MENU','brand':'La Belle Table','url':'https://exemple.test/menu','path':'sources/LBT-MENU.md'}]}))
        with patch.object(m,'config',return_value={'contexts':{'lbt':{'name':'La Belle Table'}}}):
            index=d.index_sources(self.folder,'La Belle Table')
        self.assertEqual([x['doc_id'] for x in index],['LBT-MENU','CONC']);self.assertEqual(index[0]['titre'],'Menu de La Belle Table');self.assertTrue(index[0]['propre'])
        self.assertIn('LBT-MENU · La Belle Table (activité concernée) · Menu de La Belle Table',d.sources_disponibles(self.folder,'La Belle Table'))
        self.assertEqual(d.titre_source('Traiteur Bordeaux Canon Plateaux top of page Accueil'),'Traiteur Bordeaux Canon Plateaux')

    def test_panne_de_recherche_retombe_sur_la_lecture_complete(self):
        texte=self.consignes(self.job,'WRITER',side_effect=OSError('Qdrant absent'))
        self.assertIn('Lire brief.md',texte);self.assertNotIn('Dossier préparé',texte)
        self.assertEqual(self.job['context_pack']['WRITER'],{'mode':'complet','raison':'OSError'})

    def test_aucun_extrait_ou_politique_complete_lisent_les_sources(self):
        self.assertIn('Lire brief.md',self.consignes(self.job,'WRITER',extraits=[]))
        with patch.object(d,'politique',return_value={'mode':'complet'}):
            self.assertIn('Lire brief.md',self.consignes(self.job,'CMO'))

    def test_controle_na_pas_de_plafond_de_lecture_et_recoit_le_releve(self):
        (self.folder/'execution/livrable.md').write_text('Offre [LBT-MENU](https://exemple.test/menu), voir https://inconnu.test/page.')
        texte=self.consignes(self.job,'QA')
        self.assertNotIn('Viser trois commandes',texte);self.assertIn('sans plafond de commandes',texte)
        self.assertIn('Sources du dossier citées : LBT-MENU.',texte)
        self.assertIn('https://inconnu.test/page',texte.split('Relevé du superviseur')[1]);self.assertNotIn('https://exemple.test/menu',texte.split('Relevé du superviseur')[1].split('Empreinte')[0])

    def test_releve_sans_citation_le_dit(self):
        texte=self.consignes(self.job,'QA')
        self.assertIn('Sources du dossier citées : aucune.',texte)

    def test_controle_recoit_le_livrable_et_son_empreinte_et_peut_verifier(self):
        texte=self.consignes(self.job,'QA')
        self.assertIn('Deux offres.',texte);self.assertIn(m.sha(self.folder/'execution/livrable.md'),texte)
        self.assertIn('Ouvrir chaque source à vérifier, sans limite',texte);self.assertNotIn('Recalculer les empreintes',texte)
        self.recherche.assert_not_called()

    def test_reprise_donne_la_version_refusee_et_controle_le_changement(self):
        job={**self.job,'reprises':[{'numero':1,'phase':'rework','motif':'Plus court'}]}
        texte=self.consignes(job,'WRITER_REPRISE_1')
        self.assertIn('Deux offres.',texte);self.assertIn('Plus court',texte);self.assertEqual(self.recherche.call_args.args[7],6)
        archive=self.folder/'execution/reprise-1';archive.mkdir();(archive/'livrable.md').write_text('# Note\n\nDeux offres.')
        (self.folder/'execution/livrable.md').write_text('# Note\n\nTrois offres.')
        controle=self.consignes(job,'QA_REPRISE_1')
        self.recherche.assert_not_called();self.assertIn('-Deux offres.',controle);self.assertIn('+Trois offres.',controle);self.assertIn('Concentrer le contrôle',controle)
        (self.folder/'execution/livrable.md').write_text('Tout change. '*2000)
        self.assertIn('largement réécrite',self.consignes(job,'QA_REPRISE_1'))

    def test_correction_donne_les_defauts(self):
        (self.folder/'execution/verdict-qa.json').write_text(json.dumps({'findings':['Chiffre sans source']}))
        self.assertIn('Chiffre sans source',self.consignes(self.job,'WRITER_REVISION'))

    def test_les_extraits_ne_donnent_aucune_permission(self):
        self.assertIn('sans aucune permission',self.consignes(self.job,'WRITER'))

    def test_politique_invalide_refusee(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/'p.json';f.write_text('{"mode":"cible"}')
            with patch.object(d,'POLITIQUE',f),self.assertRaises(ValueError):d.politique()


class RechercheClasseeTests(unittest.TestCase):
    def test_classe_sur_tout_le_corpus_et_ignore_les_pieces_hors_catalogue(self):
        lignes=[{'doc_id':'A','classification':'public','sha256':'a'},{'doc_id':'B','classification':'public','sha256':'b'}]
        def point(doc,score):return type('P',(),{'score':score,'payload':{'doc_id':doc,'text':doc+str(score),'chunk':0,'sha256':'s','url':'','version':1}})()
        class Q:
            demandes=[]
            def query_points(self,collection,query,query_filter,limit,with_payload):
                doc=query_filter.must[0].match.value;Q.demandes.append((doc,limit))
                return type('R',(),{'points':{'A':[point('A',.9),point('A',.2)],'B':[point('B',.5)]}[doc]})()
        with patch.object(catalogues,'bound',return_value=('m',lignes)),patch.object(catalogues,'expected_points',return_value={}),patch.object(catalogues,'verify_index'),patch.object(catalogues,'embed',return_value=[[0.1]]),patch.object(catalogues,'validate_vectors'),patch.object(catalogues,'check_point',side_effect=lambda payload,expected:(payload['doc_id'],)):
            job={'knowledge_binding':{'collection':'c'}}
            resultat=catalogues.retrieve_ranked('r',{},job,'q',Q(),object(),None,2)
            self.assertEqual([x['text'] for x in resultat],['A0.9','B0.5'])
            self.assertEqual(catalogues.retrieve_ranked('r',{},job,'q',Q(),object(),['CTX-apport'],5),[])
            self.assertEqual(len(catalogues.retrieve_ranked('r',{},job,'q',Q(),object(),['A','CTX-apport'],5)),2)
