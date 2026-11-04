import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import metiers,missions as m,visuels as v

BON='<h1 class="v-titre">Plateaux</h1><table class="v-matrice"><tr><th>Critère</th><th>A</th></tr><tr><th>Prix</th><td class="v-inconnu" colspan="1">Inconnu</td></tr></table><div class="v-barre" style="--v:70"><span>Part</span><b>70</b></div><p class="v-source">Sources : LBT-MENU</p>'


class NettoyageTests(unittest.TestCase):
    def test_garde_le_permis_et_extrait_le_texte(self):
        corps,texte=v.nettoyer(BON)
        self.assertIn('class="v-matrice"',corps);self.assertIn('style="--v:70"',corps)
        self.assertIn('Plateaux',texte);self.assertIn('Inconnu',texte)

    def test_echappe_le_texte(self):
        self.assertIn('&lt;script&gt;',v.nettoyer('<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>')[0])

    def test_refuse_ce_qui_peut_agir_ou_charger(self):
        for mauvais in ['<script>alert(1)</script><p>a</p>','<img src="file:///etc/passwd"><p>a</p>','<a href="https://x.test">a</a>','<p onclick="x()">a</p>','<style>body{}</style><p>a</p>','<meta http-equiv="refresh" content="0;url=file:///etc"><p>a</p>','<iframe></iframe><p>a</p>','<svg onload="x()"></svg><p>a</p>','<!-- note --><p>a</p>','<p style="background:url(file:///x)">a</p>','<p style="--v:1;color:red">a</p>','<p class="x&quot;y">a</p>','<td colspan="999">a</td>','<p></p>','<p>'+'x'*40000+'</p>']:
            with self.assertRaises(v.VisuelRefuse,msg=mauvais):v.nettoyer(mauvais)

    def test_page_sans_ressource_ni_script_a_la_capture(self):
        page=v._page(v.nettoyer(BON)[0])
        self.assertIn('thead th',page);self.assertIn("default-src 'none'",page);self.assertNotIn('<script',page)
        self.assertIn('nonce-abc',v._page('x','abc'))


class CadrageTests(unittest.TestCase):
    def test_prevus_et_consignes(self):
        self.assertEqual(v.prevus({'visuels':2}),2)
        for mauvais in [{},{'visuels':9},{'visuels':'1'},{'visuels':True},None]:self.assertEqual(v.prevus(mauvais),0)
        self.assertEqual(v.prevus({'metier':'studio-visuel','visuels':0}),1);self.assertEqual(v.prevus({'metier':'studio-visuel','visuels':2}),2);self.assertEqual(v.prevus({'metier':'contenus'}),0)
        self.assertIn('Champ visuels',v.consignes('CMO'))
        self.assertEqual(v.consignes('WRITER',{'visuels':0}),'');self.assertEqual(v.consignes('QA',{'visuels':1}),'')
        for role in ['WRITER','RESEARCH']:self.assertIn('<visuel-1.html> (jusqu’à <visuel-2.html>)',v.consignes(role,{'visuels':2}))
        # LAB-140 : une analyse avec schéma garde un livrable complet ; seul le Studio visuel répond par un récap.
        analyse=v.consignes('WRITER',{'visuels':1,'metier':'seo'});self.assertIn('livrable.md reste complet',analyse);self.assertNotIn('150 mots',analyse);self.assertNotIn('LIVRABLE',analyse)
        self.assertIn('récap de 150 mots au plus',v.consignes('WRITER',{'visuels':0,'metier':'studio-visuel'}))

    def test_champ_du_plan(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            for sous in ['profils','execution']:(d/sous).mkdir()
            (d/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'DOC'}]}))
            job={'issue_id':'i','version':1,'phase':'p'};metiers.lier(job,d)
            def plan(**c):
                (d/'execution/cadrage.json').write_text(json.dumps({'type':'contenu','summary':'S','deliverables':['L'],'source_ids':['DOC'],'team':m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False,**c}))
                with patch.object(m,'work',return_value=d),patch.object(m,'config',return_value={}):return m.plan(job)
            self.assertEqual(plan(visuels=1)['visuels'],1);self.assertNotIn('visuels',plan())
            for mauvais in [9,'1',True,-1]:
                with self.assertRaises(ValueError):plan(visuels=mauvais)
            # Rendus choisis au cadrage : seuls ceux du catalogue passent.
            self.assertEqual(plan(rendus=['carte'],visuels=0)['rendus'],['carte'])
            for mauvais in [['image'],'carte',['carte','carte']]:
                with self.assertRaises(ValueError):plan(rendus=mauvais)


class FabricationTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.d=Path(tmp.name);(self.d/'execution').mkdir();self.job={}

    def test_rien_si_rien_de_prevu(self):
        v.fabriquer(self.job,self.d,{'visuels':0});self.assertNotIn('visuels',self.job)

    def test_erreurs_transmises_sans_couper_la_mission(self):
        (self.d/'execution/visuel-2.html').write_text('<script>x</script>')
        v.fabriquer(self.job,self.d,{'visuels':2})
        self.assertEqual(self.job['visuels']['images'],[]);self.assertEqual([e['nom'] for e in self.job['visuels']['erreurs']],['visuel-1.html','visuel-2.html'])
        self.assertIn('leur absence du visuel n’est pas un défaut',v.releve(self.job));self.assertIn('corriger aussi le visuel, rendu dans son bloc <visuel-N.html>',v.consignes('WRITER',{'visuels':1}))
        self.assertIn('fichier absent',v.releve(self.job));self.assertIn('est un défaut',v.releve(self.job));self.assertEqual(len(v.erreurs(self.job)),2)

    def test_image_alteree_jamais_montree(self):
        (self.d/'execution/visuel-1.png').write_bytes(b'modifie')
        self.job['visuels']={'images':[{'nom':'visuel-1.png','largeur':1200,'hauteur':500,'sha256':'0'*64}],'erreurs':[],'textes':{}}
        self.assertEqual(v.affichables(self.job,self.d),[]);self.assertIsNone(v.chemin_image(self.job,self.d,'visuel-1.png'))
        self.assertIsNone(v.chemin_image(self.job,self.d,'../secret.png'))

    @unittest.skipUnless(v.CHROME.is_file(),'Chrome absent')
    def test_rendu_reel_trop_haut_refuse_et_reprise(self):
        (self.d/'execution/visuel-1.html').write_text(BON);(self.d/'execution/visuel-2.html').write_text('<p>ligne</p>'*400)
        v.fabriquer(self.job,self.d,{'visuels':2})
        image=self.job['visuels']['images'][0];self.assertEqual(image['nom'],'visuel-1.png');self.assertGreater(image['hauteur'],100)
        self.assertEqual(v.affichables(self.job,self.d)[0]['nom'],'visuel-1.png')
        self.assertIn('hauteur non conforme',self.job['visuels']['erreurs'][0]['erreur'])
        self.assertIn('Plateaux',v.releve(self.job))
        v.fabriquer(self.job,self.d,{'visuels':1});self.assertEqual(self.job['visuels']['erreurs'],[]);self.assertFalse((self.d/'execution/visuel-2.png').exists())


class CorrectionTests(unittest.TestCase):
    def test_la_correction_autorise_le_visuel(self):
        source=Path(v.__file__).parents[1].joinpath('ops/executer-mission.py').read_text()
        self.assertIn('si le défaut les concerne, les visuels dans leurs blocs <visuel-N.html>',source)


class ControleTests(unittest.TestCase):
    def test_le_controle_recoit_le_texte_du_visuel(self):
        spec=importlib.util.spec_from_file_location('executer_visuels',v.__file__.replace('coordination/visuels.py','ops/executer-mission.py'))
        w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
        with TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'execution').mkdir();(d/'execution/livrable.md').write_text('Récap');(d/'sources-manifest.json').write_text(json.dumps({'documents':[]}))
            job={'visuels':{'images':[{'nom':'visuel-1.png','largeur':1200,'hauteur':500,'sha256':'x'}],'erreurs':[],'textes':{'visuel-1.png':'Plateaux · 70'}}}
            self.assertIn('Plateaux · 70',w.bloc_controle(job,d,'QA'))


if __name__=='__main__':unittest.main()
