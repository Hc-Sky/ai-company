import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from coordination import sante_site as s


class Reponse:
    def __init__(self, sortie, code=0):
        self.stdout, self.stderr, self.returncode = sortie, '', code


def faux_executer(args, **_k):
    """GitHub et git simulés : un passage réussi sur master, une PR, les clés Cloudflare absentes ; copie locale modifiée."""
    a = ' '.join(args)
    if 'run list' in a:
        return Reponse(json.dumps([{'databaseId': 1, 'status': 'completed', 'conclusion': 'success', 'displayTitle': 'Fusion', 'createdAt': '2026-11-17T10:00:00Z', 'url': 'u'}]))
    if 'run view' in a:
        return Reponse(json.dumps({'jobs': [{'name': 'qualite', 'conclusion': 'success'}, {'name': 'production', 'conclusion': 'success'}, {'name': 'autre', 'conclusion': 'success'}]}))
    if 'pr list' in a:
        return Reponse(json.dumps([{'number': 25, 'title': 'Bump', 'url': 'p', 'createdAt': ''}]))
    if 'secret list' in a:
        return Reponse(json.dumps([{'name': 'AUTRE'}]))
    if 'rev-parse' in a:
        return Reponse('master\n')
    if 'status' in a:
        return Reponse(' M seo/plan.json\n')
    if 'rev-list' in a:
        return Reponse('2\n')
    if 'log' in a:
        return Reponse('abc123|Un commit|2026-11-17T10:00:00+01:00\n')
    return Reponse('', 1)


class SanteSiteTests(unittest.TestCase):
    def test_depot_et_cache(self):
        with TemporaryDirectory() as d:
            cache = Path(d) / 'sante.json'
            r = s.depot(executer=faux_executer, cache=cache)
            self.assertEqual([e['cle'] for e in r['github']['etapes']], ['qualite', 'production'])
            self.assertFalse(r['github']['cloudflare']);self.assertEqual(r['github']['prs'][0]['number'], 25)
            self.assertEqual((r['local']['branche'], r['local']['retard'], r['local']['modifies']), ('master', 2, ['seo/plan.json']))
            self.assertEqual(r['erreurs'], [])
            # Dans les 10 minutes : relu depuis le cache, sans appeler GitHub.
            self.assertEqual(s.depot(executer=lambda *a, **k: self.fail('appel inattendu'), cache=cache)['lu_le'], r['lu_le'])

    def test_github_indisponible(self):
        r = s.lire_depot(executer=lambda args, **k: Reponse('', 1) if 'gh' in args[0] else faux_executer(args))
        self.assertIsNone(r['github']);self.assertTrue(r['erreurs'][0].startswith('GitHub'))
        self.assertEqual(r['local']['branche'], 'master')

    def test_gh_absent(self):
        def executer(args, **k):
            if 'gh' in args[0]:raise FileNotFoundError(2, 'No such file or directory', args[0])
            return faux_executer(args)
        r = s.lire_depot(executer=executer)
        self.assertEqual(r['erreurs'][0], 'GitHub : outil gh absent sur cette machine (accès GitHub non configuré)')

    def test_analytics(self):
        with TemporaryDirectory() as d:
            base = Path(d) / 'c.sqlite'
            with sqlite3.connect(base) as db:
                db.execute('CREATE TABLE ga4_page(date TEXT, page TEXT, route TEXT, canal TEXT, sessions INTEGER, sessions_engagees INTEGER, conversions REAL, recupere_le TEXT)')
                db.executemany('INSERT INTO ga4_page VALUES(?,?,?,?,?,?,?,?)', [('2026-11-15', '/', '/', 'Organic Search', 10, 6, 1, ''), ('2026-11-16', '/devis/', '/devis/', 'Direct', 5, 4, 2, '')])
            from datetime import date
            v = s.analytics(base, date(2026, 11, 17))
            self.assertEqual((v['sessions'], v['taux_engagement'], v['conversions']), (15, 67, 3))
            self.assertEqual(v['canaux'][0], {'nom': 'Organic Search', 'sessions': 10})
            self.assertFalse(s.analytics(base, date(2027, 1, 1))['donnees'])


if __name__ == '__main__':
    unittest.main()
