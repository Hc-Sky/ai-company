import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import missions as m,pdf,tableau


class PdfTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.tmp=Path(tmp.name)
        self.dossier=self.tmp/'mission';(self.dossier/'execution').mkdir(parents=True)
        (self.dossier/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'LBT-SITE','url':'https://exemple.test/site'},{'doc_id':'LBT-MENU','url':'https://exemple.test/menu'}]}))
        (self.dossier/'execution/livrable.md').write_text(LIVRABLE)
        self.job={'issue_id':'11111111-1111-4111-8111-111111111111','identifier':'LAB-7','version':1,'status':'APPROVED','metier_selection':{'id':'propositions'},'reviewed_report_sha256':m.sha(self.dossier/'execution/livrable.md')}
        for garde in [patch.object(m,'work',return_value=self.dossier),patch.object(m,'PRIVATE',self.tmp/'prive'),patch.object(m,'JOBS',self.tmp/'jobs')]:
            garde.start();self.addCleanup(garde.stop)
        (self.tmp/'jobs').mkdir()

    def test_la_note_interne_et_les_citations_ne_partent_pas(self):
        texte,restantes=pdf.partie_client(LIVRABLE,self.dossier)
        self.assertEqual(restantes,[])
        for absent in ['Note interne','LBT-SITE','LBT-MENU','exemple.test','Détail des sources']:self.assertNotIn(absent,texte)
        for present in ['Votre séminaire','livraison sur la Côte d’Azur','[à confirmer]']:self.assertIn(present,texte)

    def test_une_citation_inconnue_empeche_le_pdf(self):
        self.assertTrue(pdf.partie_client('# Proposition\n\nVoir https://ailleurs.test/page.',self.dossier)[1])
        self.assertEqual(pdf.partie_client('# Proposition\n\nFait cité LBT-SITE ici.',self.dossier)[1],['LBT-SITE'])
        (self.dossier/'execution/livrable.md').write_text('# Proposition\n\nVoir https://ailleurs.test/page.');self.job['reviewed_report_sha256']=m.sha(self.dossier/'execution/livrable.md')
        with self.assertRaisesRegex(ValueError,'citations internes'):pdf.fabriquer(self.job,'La Belle Table')

    def test_seule_une_proposition_validee_dans_sa_version_relue(self):
        self.assertTrue(pdf.eligible(self.job))
        for autre in [{'status':'AWAITING_RESULT'},{'reviewed_report_sha256':'0'*64}]:
            self.assertFalse(pdf.eligible({**self.job,**autre}))
            self.assertIsNone(pdf.etat({**self.job,**autre}))
        # Une autre mission validée devient un rapport interne, plus une proposition client.
        for autre in [{'metier_selection':{'id':'contenus'}},{'metier_selection':None}]:
            self.assertTrue(pdf.eligible({**self.job,**autre}));self.assertEqual(pdf.etat({**self.job,**autre})['genre'],'rapport')
        self.assertFalse(pdf.eligible(None))
        with self.assertRaises(ValueError):pdf.fabriquer({**self.job,'status':'AWAITING_RESULT'},'La Belle Table')

    def test_html_sans_script_ni_ressource_externe_et_echappe(self):
        html=pdf._html('# Titre\n\n<script>alert(1)</script> [à confirmer]','La Belle <Table>',1)
        self.assertNotIn('<script>',html);self.assertIn("default-src 'none'",html);self.assertIn('La Belle &lt;Table&gt;',html)
        self.assertIn('Projet à compléter',html);self.assertIn('<mark>[à confirmer]</mark>',html)
        self.assertNotIn('Projet à compléter',pdf._html('# Titre\n\nTout est fixé.','La Belle Table',0))

    def test_controle_du_fichier(self):
        fichier=self.tmp/'x.pdf'
        fichier.write_bytes(b'%PDF-1.4 /Type /Page /Type /Pages');self.assertEqual(pdf.controler(fichier),1)
        fichier.write_bytes(b'pas un pdf')
        with self.assertRaises(ValueError):pdf.controler(fichier)
        fichier.write_bytes(b'%PDF-1.4')
        with self.assertRaises(ValueError):pdf.controler(fichier)

    @unittest.skipUnless(pdf.CHROME.is_file(),'Chrome absent')
    def test_fabrication_reelle_reprise_et_nom(self):
        recu=pdf.fabriquer(self.job,'La Belle Table')
        self.assertGreaterEqual(recu['pages'],1);self.assertEqual(recu['a_confirmer'],1)
        self.assertTrue(pdf.chemin(self.job).read_bytes().startswith(b'%PDF'))
        self.assertEqual(pdf.etat(self.job),{'genre':'proposition','pret':True,'pages':recu['pages'],'a_confirmer':1})
        self.assertEqual(pdf.nom_fichier(self.job),'projet-proposition-lab-7.pdf')
        self.assertEqual(pdf.fabriquer(self.job,'La Belle Table')['at'],recu['at'])


LIVRABLE='''# Proposition

## Votre séminaire

La Belle Table propose une livraison sur la Côte d’Azur [LBT-SITE](https://exemple.test/site) (LBT-MENU, https://exemple.test/menu).

| Élément | Valeur |
|---|---|
| Prix | [à confirmer] |

# Note interne

## Détail des sources

- Livraison : LBT-SITE, https://exemple.test/site
'''

if __name__=='__main__':unittest.main()
