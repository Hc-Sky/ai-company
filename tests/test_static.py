"""Tests statiques hors ligne ; ils ne prouvent PAS l'intégration avec les services."""
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class KitStaticTests(unittest.TestCase):
    def test_event_schema_parsable(self):
        d = json.loads((ROOT / 'schemas/task-event.json').read_text())
        self.assertIn('agent_id', d['required'])
        self.assertIn('event_id', d['required'])
        self.assertFalse(d['additionalProperties'])

    def test_agent_profiles_are_present(self):
        for agent in ('CEO', 'CMO', 'WRITER', 'QA'):
            text = (ROOT / 'agents' / f'{agent}.md').read_text()
            self.assertIn('Mission', text)

    def test_only_fictional_knowledge(self):
        docs = list((ROOT / 'knowledge' / 'company').glob('*.md'))
        self.assertGreaterEqual(len(docs), 2)
        for doc in docs:
            self.assertIn('demo_public', doc.read_text())

    def test_dotenv_secret_not_shipped(self):
        # Le fichier existe sur le laboratoire installé ; seul son suivi par Git est interdit.
        tracked = subprocess.run(['git', '-C', str(ROOT), 'ls-files', 'infra/.env'], capture_output=True, text=True, check=True)
        self.assertEqual(tracked.stdout, '')
        self.assertTrue((ROOT / 'infra' / '.env.example').exists())

    def test_private_folders_are_excluded_by_the_shared_gitignore(self):
        ignored = (ROOT / '.gitignore').read_text().splitlines()
        for folder in ('.runtime/', 'backups/', '/projects/missions/', '/projects/campaign-demo/', '/projects/benchmark-la-belle-table/'):
            self.assertIn(folder, ignored)


if __name__ == '__main__':
    unittest.main()
