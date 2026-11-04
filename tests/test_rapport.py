import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import pdf,rapport,rendus
from tests.test_rendus import COCON

GRAPHIQUES={'graphiques':[{'titre':'Prix par plateau','type':'barres','unite':'€','categories':['Classique','<script>x</script>'],'series':[{'nom':'Prix','valeurs':[24,None]}],'sources':['LBT-MENU']}]}


class RapportTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.d=Path(tmp.name);(self.d/'execution').mkdir()
        (self.d/'execution/livrable.md').write_text('# Architecture proposée\n\n## Périmètre\nSelon LBT-SITE.\n\n## Plan\nTexte <img src=x>.\n')
        (self.d/'execution/cadrage.json').write_text(json.dumps({'summary':'Proposer une architecture.'}))
        (self.d/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'LBT-SITE','brand':'La Belle Table','url':'https://www.labelle-table.com/','retrieved_at':'2026-10-21T18:00:00'},{'doc_id':'AUTRE','url':'https://x.test/'}]}))
        (self.d/'execution/carte.json').write_text(json.dumps(COCON));(self.d/'execution/graphiques.json').write_text(json.dumps(GRAPHIQUES))
        self.job={'identifier':'LAB-9','human_accepted_at':1793750400,'reviewed_report_sha256':'a'*64}
        rendus.fabriquer(self.job,self.d,{'rendus':['carte','graphiques']})

    def test_document_complet_et_sans_script(self):
        h=rapport.html(self.job,self.d,'La Belle Table','Demande longue')
        self.assertIn('<h1>Architecture proposée</h1>',h);self.assertIn('Proposer une architecture.',h)
        for partie in ['Périmètre','Plan','Chiffres et graphiques','Cocon de La Belle Table','Sources','Fiche de la mission']:self.assertIn(partie,h)
        self.assertIn('https://www.labelle-table.com/',h);self.assertNotIn('https://x.test/',h)  # seules les sources citées
        self.assertNotIn('<script',h);self.assertNotIn('<img src=x>',h);self.assertIn("default-src 'none'",h)
        self.assertIn('Plateau végétarien',h);self.assertIn('stroke-dasharray="4 3"',h)  # carte statique, conditionnel en pointillés
        self.assertIn('>inconnu<',h);self.assertIn('LAB-9',h)

    def test_titre_de_repli(self):
        self.assertEqual(rapport.titre_rapport('Texte sans titre','Une demande '+'très '*40)[0][-1],'…')
        self.assertEqual(rapport.titre_rapport('# Titre\nCorps','x'),('Titre','Corps'))

    def test_sommaire_numerote_sans_doublon(self):
        corps,entrees=rapport._ancres('<h3>A</h3><h5>x</h5><h4>B</h4><h5>y</h5><h4>C</h4>')
        self.assertEqual([e['id'] for e in entrees],['section-1','section-2','section-3']);self.assertEqual(corps.count('id="section-2"'),1)


class GenreTests(unittest.TestCase):
    def test_proposition_client_ou_rapport_interne(self):
        self.assertEqual(pdf.genre({'metier_selection':{'id':'propositions'}}),'proposition')
        self.assertEqual(pdf.genre({'metier_selection':{'id':'seo'}}),'rapport');self.assertEqual(pdf.genre({}),'rapport')
        self.assertEqual(pdf.nom_fichier({'identifier':'LAB-9'}),'rapport-lab-9.pdf')

    def test_seule_une_version_validee(self):
        with patch.object(pdf.m,'work',return_value=Path('/nexiste/pas')):
            self.assertFalse(pdf.eligible({'status':'AWAITING_RESULT'}));self.assertFalse(pdf.eligible({'status':'APPROVED','reviewed_report_sha256':'x'}))


if __name__=='__main__':unittest.main()


class PageTests(unittest.TestCase):
    def test_rendus_places_dans_le_texte_de_la_page(self):
        from coordination import missions  # noqa: F401  (ordre d'import du portail)
        from coordination import front,rendu_graphiques as rg
        g=rg.valider(GRAPHIQUES)['graphiques'][0]
        figure={'titre':g['titre'],'type':g['type'],'unite':g['unite'],'note':'','sources':[],'svg':rg.dessiner(g),'legende':[],'table':rg.table(g)}
        d={'id':'x','identifier':'L','visuels':[],'cartes':[],'graphiques':[figure,dict(figure,titre='Second')]}
        gabarit=front.templates.env.from_string('{% from "_macros.html" import livrable_mission %}{{ livrable_mission(d, texte) }}')
        html=gabarit.render(d=d,texte='Avant.\n\n[[graphique-2]]\n\nAprès.\n[[graphique-9]]')
        # Le second graphique est dans le texte, entre ses phrases ; le premier, non placé, reste au-dessus ; le repère inconnu disparaît.
        self.assertLess(html.index('Prix par plateau'),html.index('Avant.'));self.assertLess(html.index('Avant.'),html.index('Second'));self.assertLess(html.index('Second'),html.index('Après.'))
        self.assertNotIn('[[',html)
