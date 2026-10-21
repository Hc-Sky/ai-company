import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('atelier', Path(__file__).resolve().parents[1] / 'ops/agent-ollama.py')
atelier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atelier)


class LocalAgentTests(unittest.TestCase):
    def test_incomplete_generation_rejected(self):
        original = atelier.request
        try:
            atelier.request = lambda *a, **k: {'done': True, 'done_reason': 'length', 'message': {'content': 'incomplet'}}
            with self.assertRaises(RuntimeError):
                atelier.generate('test')
        finally:
            atelier.request = original

    def test_oversized_brief_rejected(self):
        with self.assertRaises(ValueError):
            atelier.prompt_for({'description': 'x' * 12001}, [])

    def test_redirects_never_forward_auth(self):
        self.assertIsNone(atelier.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.com'))


if __name__ == '__main__':
    unittest.main()
