import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from coordination import rapport,rendu_article as ra,rendus as r

ARTICLE={'genre':'article','titre_seo':'Plateaux apéritif : combien en prévoir et comment choisir','description':'Fromages, charcuterie, légumes : nos conseils pour choisir et doser vos plateaux apéritif, livrés de Monaco à Saint-Tropez.',
         'slug':'plateaux-aperitif','h1':'Plateaux apéritif : le guide','requete_cible':'plateaux apéritif','silo':'Conseils','page_mere':'/conseils/',
         'chapeau':'Des repères pour vos plateaux apéritif.','corps':'## Combien en prévoir\nTexte.\n\n## Varier\nTexte <script>x</script>.',
         'liens_internes':[{'ancre':'nos plateaux','vers':'/plateaux-traiteur/'},{'ancre':'conseils','vers':'/conseils/'}],'image':{'description':'Plateaux','alt':'Trois plateaux'},'appel_action':{'texte':'Commander','vers':'/plateaux/'},'sources':['LBT-MENU']}


class ValidationTests(unittest.TestCase):
    def test_refuse_les_donnees_inutilisables(self):
        for mauvais in [{'articles':[]},{'articles':[dict(ARTICLE,slug='Plateaux Apéritif')]},{'articles':[ARTICLE,ARTICLE]},{'articles':[dict(ARTICLE,corps='')]},
                        {'articles':[dict(ARTICLE,h1=None)]},{'articles':[dict(ARTICLE,sources=['<x>'])]},{'articles':[dict(ARTICLE,description='x'*400)]}]:
            with self.assertRaises(ra.ArticleRefuse):ra.valider(mauvais)

    def test_controles(self):
        a=ra.valider({'articles':[ARTICLE]})['articles'][0];etats={c['libelle']:c['etat'] for c in ra.controles(a)}
        self.assertEqual(etats['Title'],'ok');self.assertEqual(etats['Requête cible'],'ok');self.assertEqual(etats['Maillage interne'],'ok');self.assertEqual(etats['Longueur'],'attention')
        b=ra.valider({'articles':[dict(ARTICLE,titre_seo='x'*70,corps='# Second H1\nTexte',liens_internes=[])]})['articles'][0];etats={c['libelle']:c['etat'] for c in ra.controles(b)}
        self.assertEqual(etats['Title'],'attention');self.assertEqual(etats['Un seul H1'],'non');self.assertEqual(etats['Maillage interne'],'attention')

    def test_apercus_echappes(self):
        a=ra.valider({'articles':[dict(ARTICLE,h1='<b>H1</b>')]})['articles'][0]
        page=str(ra.page(a,'labelle-table.com','La Belle Table'));serp=str(ra.resultat_google(a,'labelle-table.com'))
        self.assertNotIn('<script>',page);self.assertNotIn('<b>H1</b>',page);self.assertIn('labelle-table.com/plateaux-aperitif/',page);self.assertIn('Plateaux apéritif',serp)
        self.assertTrue(str(ra.resultat_google(dict(a,titre_seo='mot '*30),'x.fr')).count('…'))


class IntegrationTests(unittest.TestCase):
    def test_fabrique_releve_et_rapport(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'execution').mkdir()
            (d/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'LBT-SITE','url':'https://www.labelle-table.com/'}]}))
            (d/'execution/articles.json').write_text(json.dumps({'articles':[ARTICLE]}))
            (d/'execution/livrable.md').write_text('# Travail\n\n## Choix\nTexte.\n\n[[article-1]]\n')
            job={'identifier':'LAB-9','reviewed_report_sha256':'a'*64};r.fabriquer(job,d,{'rendus':['article']})
            self.assertEqual(job['rendus']['erreurs'],[]);self.assertEqual(ra.domaine(d),'labelle-table.com')
            self.assertIn('Combien en prévoir',r.releve(job,d))
            h=rapport.html(job,d,'La Belle Table','x')
            sommaire=h.split('<nav class="sommaire">')[1].split('</nav>')[0]
            self.assertIn('Choix',sommaire);self.assertNotIn('Combien en prévoir',sommaire)  # les intertitres de l'article restent hors sommaire
            self.assertIn('Dans Google',h);self.assertIn('class="site-apercu"',h);self.assertNotIn('<script',h)


if __name__=='__main__':unittest.main()
