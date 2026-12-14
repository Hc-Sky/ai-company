"""Données métier dans la sauvegarde : copie cohérente des bases (WAL compris), exclusions, clé jamais copiée, dossiers
hors projet, contrôle des bases restaurées."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from coordination import sauvegarde_metier as m


class DonneesMetier(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name)
        self.racine, self.maison, self.dest = d / 'projet', d / 'maison', d / 'archive'
        cerveau = self.racine / '.runtime/cerveau';cerveau.mkdir(parents=True)
        self.base = sqlite3.connect(cerveau / 'lbt.sqlite');self.base.execute('PRAGMA journal_mode=WAL')
        self.base.execute('CREATE TABLE decision(id INTEGER PRIMARY KEY, genre TEXT)')
        self.base.executemany('INSERT INTO decision(genre) VALUES(?)', [('contenu',), ('titre',), ('publication',)]);self.base.commit()
        self.addCleanup(self.base.close)  # connexion ouverte : les lignes sont encore dans le journal WAL
        (cerveau / 'sources').mkdir();(cerveau / 'sources/fiche.md').write_text('fiche')
        agence = self.racine / '.runtime/agence-seo'
        (agence / 'source/node_modules').mkdir(parents=True);(agence / 'source/node_modules/x.js').write_text('x')
        (agence / 'etapes').mkdir();(agence / 'etapes/e1.json').write_text('{}')
        (self.racine / '.runtime/site/apercus/cle').mkdir(parents=True);(self.racine / '.runtime/site/apercus/cle/index.html').write_text('<html>')
        (self.racine / '.runtime/site/corrections.json').write_text('[]')
        (self.racine / '.runtime/cerveau/backup-master.key').write_bytes(b'k' * 32)
        (self.racine / '.env.supabase').write_text('SUPABASE_URL=x\n')
        self.donnees, self.obsidian = m.EXTERNES  # chemins relatifs au dossier personnel, réglés dans coordination/chemins.py
        (self.maison / self.donnees / 'catalogue').mkdir(parents=True);(self.maison / self.donnees / 'catalogue/plateaux.xlsx').write_bytes(b'xlsx')

    def test_capture_et_verification(self):
        inv = m.capturer(self.racine, self.maison, self.dest)
        cible = self.dest / 'metier'
        self.assertEqual(inv['bases']['projet/.runtime/cerveau/lbt.sqlite'], {'decision': 3})  # lignes du WAL comprises
        self.assertTrue((cible / 'projet/.runtime/cerveau/sources/fiche.md').is_file())
        self.assertTrue((cible / 'projet/.runtime/agence-seo/etapes/e1.json').is_file())
        self.assertFalse((cible / 'projet/.runtime/agence-seo/source').exists())  # copie du site : se reconstruit
        self.assertFalse((cible / 'projet/.runtime/site/apercus').exists())
        self.assertTrue((cible / 'projet/.runtime/site/corrections.json').is_file())
        self.assertEqual(list(cible.rglob('backup-master.key')), [])  # la clé n'entre jamais dans l'archive
        self.assertTrue((cible / 'projet/.env.supabase').is_file())
        self.assertTrue((cible / 'maison' / self.donnees / 'catalogue/plateaux.xlsx').is_file())
        self.assertIn('.env.acces', inv['absents']);self.assertIn('~/' + self.obsidian, inv['absents'])
        self.assertEqual(m.verifier(self.dest, inv)['bases_verifiees'], 1)

    def test_base_alteree_detectee(self):
        inv = m.capturer(self.racine, self.maison, self.dest)
        copie = sqlite3.connect(self.dest / 'metier/projet/.runtime/cerveau/lbt.sqlite');copie.execute('DELETE FROM decision WHERE id=1');copie.commit();copie.close()
        with self.assertRaisesRegex(RuntimeError, 'Comptages différents'):
            m.verifier(self.dest, inv)


if __name__ == '__main__':
    unittest.main()
