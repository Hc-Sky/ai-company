import io
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from coordination import cerveau as c


def classeur(feuilles):
    """Petit classeur Excel : des cellules omises (vides) et une ligne vide, comme dans les vrais exports."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, 'w') as z:
        noms = ''.join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(feuilles, 1))
        z.writestr('xl/workbook.xml', f'<workbook xmlns="{c.XLSX["m"]}" xmlns:r="{c.XLSX["r"]}"><sheets>{noms}</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(
            f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(feuilles) + 1)) + '</Relationships>')
        z.writestr('xl/sharedStrings.xml', f'<sst xmlns="{c.XLSX["m"]}"><si><t>URL</t></si><si><t>Silo</t></si><si><t>Porte</t></si></sst>')
        for i, contenu in enumerate(feuilles.values(), 1):
            z.writestr(f'xl/worksheets/sheet{i}.xml', f'<worksheet xmlns="{c.XLSX["m"]}"><sheetData>{contenu}</sheetData></worksheet>')
    return tampon.getvalue()


PAGES = ('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c></row>'
         '<row r="2"><c r="A2" t="inlineStr"><is><t>/</t></is></c><c r="C2" t="inlineStr"><is><t>Accueil</t></is></c></row>'
         '<row r="4"><c r="A4" t="inlineStr"><is><t>/plateaux/</t></is></c><c r="B4" t="inlineStr"><is><t>Plateaux</t></is></c><c r="C4"><v>0012</v></c></row>')


class LecteursTests(unittest.TestCase):
    def test_xlsx_garde_chaque_cellule_a_sa_colonne(self):
        # Le 4 novembre, une lecture qui ignorait les cellules vides décalait « Porte » dans « Silo ».
        (nom, lignes), = c.lire_xlsx(classeur({'Pages': PAGES}))
        self.assertEqual(nom, 'Pages')
        self.assertEqual(lignes[1], ['/', '', 'Accueil'])
        self.assertEqual(lignes[2], [])  # ligne 3 vide conservée : la numérotation suit le classeur
        self.assertEqual(lignes[3], ['/plateaux/', 'Plateaux', '0012'])  # aucune conversion de nombre

    def test_csv_detecte_le_separateur(self):
        [(onglet, lignes)], remarque = c.lire_csv('﻿a;b;c\n1;"2;x";3\n'.encode())
        self.assertEqual(lignes, [['a', 'b', 'c'], ['1', '2;x', '3']]);self.assertIn('« ; »', remarque)
        [(_, lignes)], _ = c.lire_csv('mot,volume\n"plateau, apéro",1 300\n'.encode())
        self.assertEqual(lignes[1], ['plateau, apéro', '1 300'])


class ImportTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);self.d = Path(tmp.name)
        self.src = self.d / 'donnees';(self.src / 'semrush').mkdir(parents=True)
        (self.src / 'plan.xlsx').write_bytes(classeur({'Pages': PAGES, 'Liens': PAGES}))
        (self.src / 'semrush/kw.csv').write_text('Keyword;Volume\nplateau apéritif;1900\n')
        (self.src / 'plan.html').write_text('<title>Plan</title>')
        (self.src / '.DS_Store').write_bytes(b'x')
        depot = self.src / 'site';depot.mkdir()
        (depot / 'index.html').write_text('<h1>La Belle Table</h1>')
        for commande in (['init', '-q'], ['add', '.'], ['-c', 'user.email=t@t', '-c', 'user.name=t', 'commit', '-qm', 'x']):
            subprocess.run(['git', '-C', str(depot), *commande], check=True)
        patcher = patch.multiple(c, ARCHIVE=self.d / 'archive', ROOT=self.d);patcher.start();self.addCleanup(patcher.stop)
        self.base = self.d / 'cerveau.sqlite'

    def test_tout_est_stocke_et_archive_a_l_identique(self):
        bilan = c.importer_dossier(self.src, self.base)
        etat = c.resume(self.base)
        self.assertEqual(etat['ecarts'], 0);self.assertEqual(etat['par_genre'], {'xlsx': 1, 'csv': 1, 'html': 2})
        self.assertEqual(bilan['depots'][0]['fichiers'], 1)
        self.assertNotIn('.DS_Store', json.dumps(bilan))
        db = sqlite3.connect(self.base)
        for chemin, archive, signature in db.execute('SELECT chemin, archive, sha256 FROM fichier_source'):
            self.assertEqual(c.empreinte(self.d / archive), signature)
        cellules = json.loads(db.execute("SELECT cellules FROM ligne_brute WHERE onglet='Pages' AND numero=4").fetchone()[0])
        self.assertEqual(cellules, ['/plateaux/', 'Plateaux', '0012'])

    def test_reimport_idempotent_et_nouvelle_version_ajoutee(self):
        c.importer_dossier(self.src, self.base);avant = c.resume(self.base)
        bilan = c.importer_dossier(self.src, self.base)
        self.assertTrue(all(f['etat'] == 'déjà importé' for f in bilan['fichiers']));self.assertEqual(c.resume(self.base)['lignes'], avant['lignes'])
        (self.src / 'semrush/kw.csv').write_text('Keyword;Volume\nplateau apéritif;2400\n')
        c.importer_dossier(self.src, self.base)
        db = sqlite3.connect(self.base)
        versions = db.execute("SELECT id, remplace FROM fichier_source WHERE chemin='semrush/kw.csv' ORDER BY id").fetchall()
        self.assertEqual(len(versions), 2);self.assertEqual(versions[1][1], versions[0][0])  # l'ancienne version reste, la nouvelle la désigne


if __name__ == '__main__':
    unittest.main()
