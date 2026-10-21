from pathlib import Path
import secrets
import subprocess
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'ops/backup-crypto.cjs'


class BackupCryptoTests(unittest.TestCase):
    def test_authenticated_roundtrip_and_rejection_of_corruption(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'key').write_bytes(secrets.token_bytes(32));data=secrets.token_bytes(200000)
            (p/'plain').write_bytes(data)
            def call(mode,src,dst):
                return subprocess.run(['node',str(SCRIPT),mode,str(p/src),str(p/dst),str(p/'key')],capture_output=True)
            self.assertEqual(call('encrypt','plain','sealed').returncode,0)
            self.assertNotIn(data[:100],(p/'sealed').read_bytes())
            self.assertEqual(call('decrypt','sealed','restored').returncode,0)
            self.assertEqual((p/'restored').read_bytes(),data)
            damaged=bytearray((p/'sealed').read_bytes());damaged[-1]^=1;(p/'damaged').write_bytes(damaged)
            self.assertNotEqual(call('decrypt','damaged','rejected').returncode,0)
            self.assertFalse((p/'rejected').exists())
            self.assertFalse((p/'rejected.partial').exists())
            (p/'key').write_bytes(secrets.token_bytes(32))
            self.assertNotEqual(call('decrypt','sealed','wrong-key').returncode,0)
            self.assertFalse((p/'wrong-key').exists())
            self.assertFalse((p/'wrong-key.partial').exists())


if __name__=='__main__':unittest.main()
