import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path


def backup_module():
    spec=importlib.util.spec_from_file_location('assistant_backup',Path(__file__).resolve().parents[1]/'ops/sauvegarder-restaurer-lab.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


class BackupAssistantTests(unittest.TestCase):
    def setUp(self):
        self.b=backup_module()
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.src=Path(temp.name)/'assistant';self.target=Path(temp.name)/'capture/assistant'
        (self.src/'context-inputs/dossier/logs').mkdir(parents=True)

    def live_database(self):
        db=sqlite3.connect(self.src/'conversations.sqlite');self.addCleanup(db.close)
        db.execute('PRAGMA journal_mode=WAL');db.execute('CREATE TABLE workspaces(id TEXT)')
        db.execute("INSERT INTO workspaces VALUES('dossier')");db.commit()
        return db

    def test_capture_includes_uncheckpointed_rows_and_private_inputs(self):
        self.live_database()
        self.assertTrue((self.src/'conversations.sqlite-wal').exists())
        # Les noms exclus du code source restent des pièces à conserver ici.
        (self.src/'context-inputs/dossier/logs/.env').write_text('piece')
        summary=self.b.capture_assistant(self.src,self.target)
        self.assertEqual(summary,{'databases':{'conversations.sqlite':{'workspaces':1}},'files':2})
        self.assertFalse((self.target/'conversations.sqlite-wal').exists())
        self.assertEqual((self.target/'context-inputs/dossier/logs/.env').read_text(),'piece')
        self.assertEqual(self.b.verify_assistant(self.target,summary)['files'],2)

    def test_restore_check_refuses_missing_piece_and_changed_counts(self):
        db=self.live_database()
        (self.src/'context-inputs/dossier/piece.md').write_text('piece')
        summary=self.b.capture_assistant(self.src,self.target)
        (self.target/'context-inputs/dossier/piece.md').unlink()
        with self.assertRaises(RuntimeError):self.b.verify_assistant(self.target,summary)
        db.execute("INSERT INTO workspaces VALUES('autre')");db.commit()
        (self.src/'context-inputs/dossier/piece.md').write_text('piece')
        other=Path(str(self.target)+'-2');self.b.capture_assistant(self.src,other)
        with self.assertRaises(RuntimeError):self.b.verify_assistant(other,summary)

    def test_symlink_is_refused_and_old_archive_stays_readable(self):
        (self.src/'context-inputs/dossier/lien').symlink_to(self.src/'absent')
        with self.assertRaises(ValueError):self.b.capture_assistant(self.src,self.target)
        self.assertIsNone(self.b.verify_assistant(self.target,None))


if __name__=='__main__':unittest.main()
