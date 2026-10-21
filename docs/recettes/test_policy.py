import tempfile
import unittest
from pathlib import Path
from rag.policy import documents, validate_vectors

DOC = '---\ndoc_id: DEMO-001\nclassification: demo_public\nversion: 1.0\n---\nContenu fictif.'

class PolicyTests(unittest.TestCase):
    def test_document_and_removal(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'presentation.md'
            p.write_text(DOC)
            self.assertEqual(len(documents(Path(d))), 1)
            p.unlink()
            with self.assertRaises(ValueError): documents(Path(d))

    def test_classification_and_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'presentation.md'
            p.write_text(DOC.replace('demo_public', 'restricted'))
            with self.assertRaises(ValueError): documents(Path(d))
            p.unlink()
            (Path(d) / 'client.md').write_text(DOC)
            with self.assertRaises(ValueError): documents(Path(d))

    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / 'source.txt'
            target.write_text(DOC)
            (Path(d) / 'presentation.md').symlink_to(target)
            with self.assertRaises(ValueError): documents(Path(d))

    def test_vectors(self):
        self.assertEqual(validate_vectors([[1., 2.]], 1), 2)
        for bad in ([[float('nan')]], [[0.]], [[]], [[1.], [1., 2.]]):
            with self.assertRaises(ValueError): validate_vectors(bad, len(bad))
        with self.assertRaises(ValueError): validate_vectors([[1.]], 2)

if __name__ == '__main__': unittest.main()
