"""Export du cerveau SEO en coffre Obsidian, en lecture seule : une note par page, par silo et par mot-clé placé, des
[[liens]] entre elles, et la vue graphe colorée par silo. Le coffre est régénéré ; il n'est jamais relu par l'Atelier.

Obsidian réécrit .obsidian/graph.json à la fermeture du coffre : exporter coffre fermé pour garder les couleurs.
"""
import json
from pathlib import Path
import re

from coordination import cerveau, referentiel

DOSSIER = Path.home() / 'Documents/LBT-cerveau-obsidian'
MANIFESTE = '.export-atelier.json'
COULEURS = [0x2A78D6, 0xEB6834, 0x1BAF7A, 0xEDA100, 0xE87BA4, 0x008300, 0x6250D6, 0xE34948]


def _nom(texte):
    """Nom de note sûr pour le système de fichiers et pour les [[liens]]."""
    return re.sub(r'[\\/:*?"<>|#^\[\]]+', ' ', str(texte)).strip()[:120] or 'sans titre'


def _yaml(valeur):
    return json.dumps(valeur, ensure_ascii=False)


def exporter(dossier=None, chemin=None):
    dossier = Path(dossier or DOSSIER)
    dossier.mkdir(parents=True, exist_ok=True)
    manifeste = dossier / MANIFESTE
    # On ne retire que ce que l'export précédent a écrit : les notes personnelles du coffre restent.
    if manifeste.is_file():
        for relatif in json.loads(manifeste.read_text()):
            cible = dossier / relatif
            if cible.is_file() and dossier in cible.resolve().parents:
                cible.unlink()
    ecrits = []

    def ecrire(relatif, contenu):
        cible = dossier / relatif;cible.parent.mkdir(parents=True, exist_ok=True);cible.write_text(contenu);ecrits.append(relatif)
    with cerveau.connecter(chemin or cerveau.BASE) as db:
        silos = {r['id']: dict(r) for r in db.execute('SELECT * FROM ref_silo')}
        pages = [dict(r) for r in db.execute('SELECT * FROM ref_page ORDER BY route')]
        compte = {}
        for p in pages:
            compte[_nom(p['titre'] or p['route'])] = compte.get(_nom(p['titre'] or p['route']), 0) + 1
        nom_page = {p['route']: _nom(p['titre'] or p['route']) + (f" ({p['route'].strip('/')})" if compte[_nom(p['titre'] or p['route'])] > 1 else '') for p in pages}
        nom_page = {r: _nom(n) for r, n in nom_page.items()}
        liens = {}
        for l in db.execute("SELECT depart, arrivee, ancre, emplacement FROM ref_lien WHERE portee='contenu' AND depart != '*'"):
            liens.setdefault(l['depart'], []).append(l)
        mots = {}
        for m in db.execute("SELECT p.route, p.emplacement, k.texte, k.volume, k.kd, k.cle FROM ref_placement p JOIN ref_mot_cle k ON k.cle=p.cle WHERE p.statut='actif' ORDER BY k.volume DESC"):
            mots.setdefault(m['route'], []).append(dict(m))
        for p in pages:
            silo = silos.get(p['silo'], {})
            dossier_silo = _nom(silo.get('nom', 'Sans silo'))
            corps = [f"# {p['titre'] or p['route']}", '', f"`{p['route']}` · {'à construire' if p['statut'] == 'a_construire' else 'vision long terme'}"
                     + (f" · gabarit {p['gabarit']}" if p['gabarit'] else ''), '']
            if p['silo']:
                corps.append(f"Silo : [[Silo - {_nom(silo.get('nom', p['silo']))}]]")
            if p['parent'] in nom_page:
                corps.append(f"Page parente : [[{nom_page[p['parent']]}]]")
            if p['h1']:
                corps.append(f"H1 : {p['h1']}")
            if mots.get(p['route']):
                corps += ['', '## Mots-clés'] + [f"- [[MC - {_nom(m['texte'])}]] · {m['emplacement']} · {m['volume'] if m['volume'] is not None else '—'} recherches/mois" for m in mots[p['route']]]
            sortants = [l for l in liens.get(p['route'], []) if l['arrivee'] in nom_page]
            if sortants:
                corps += ['', '## Liens de contenu'] + [f"- [[{nom_page[l['arrivee']]}]] · « {l['ancre'] or ''} » ({l['emplacement'] or ''})" for l in sortants]
            entete = {'route': p['route'], 'statut': p['statut'], 'type': p['type'], 'silo': silo.get('nom'), 'mot_cle': p['mot_cle'], 'volume': p['volume'], 'kd': p['kd'],
                      'phase': p['phase'], 'tags': ['page', 'statut/' + p['statut']] + (['silo/' + p['silo']] if p['silo'] else [])}
            ecrire(f"Pages/{dossier_silo}/{nom_page[p['route']]}.md", '---\n' + ''.join(f'{k}: {_yaml(v)}\n' for k, v in entete.items()) + '---\n' + '\n'.join(corps) + '\n')
        for sid, s in silos.items():
            membres = [p for p in pages if p['silo'] == sid]
            ecrire(f"Silos/Silo - {_nom(s['nom'])}.md", f"---\nstatut: {_yaml(s['statut'])}\ntags: [\"silo\"]\n---\n# {s['nom']}\n\n" + (f"Pilier : [[{nom_page[s['pilier']]}]]\n\n" if s['pilier'] in nom_page else '')
                   + '\n'.join(f"- [[{nom_page[p['route']]}]]" for p in membres) + '\n')
        for route, liste in mots.items():
            for m in liste:
                relatif = f"Mots-clés/MC - {_nom(m['texte'])}.md"
                if relatif not in ecrits:
                    ecrire(relatif, f"---\nvolume: {_yaml(m['volume'])}\nkd: {_yaml(m['kd'])}\ntags: [\"mot-cle\"]\n---\n# {m['texte']}\n\n" + '\n'.join(
                        f"- [[{nom_page[x['route']]}]] · {x['emplacement']}" for x in db.execute(
                            "SELECT route, emplacement FROM ref_placement WHERE cle=? AND statut='actif'", (m['cle'],)) if x['route'] in nom_page) + '\n')
        regles = [dict(r) for r in db.execute('SELECT section, texte FROM ref_regle ORDER BY id')]
        ecrire('Règles de maillage.md', '# Règles de maillage\n\n' + '\n'.join(f"- {r['texte']}" for r in regles) + '\n')
        a_construire = [s for s in silos.values() if s['statut'] == 'a_construire']
    graphe = {'colorGroups': [{'query': f'tag:#silo/{s["id"]}', 'color': {'a': 1, 'rgb': COULEURS[i]}} for i, s in enumerate(a_construire[:len(COULEURS)])],
              'showTags': False, 'showAttachments': False, 'hideUnresolved': True}
    ecrire('.obsidian/graph.json', json.dumps(graphe, indent=1))
    ecrire('Accueil.md', "# Cerveau SEO de La Belle Table\n\nExport en lecture seule de l'Atelier. Ne pas modifier ici : les changements seraient écrasés au prochain export.\n\n"
           "- Silos : dossier `Silos`\n- Pages : dossier `Pages`, une note par page\n- Mots-clés placés : dossier `Mots-clés`\n- [[Règles de maillage]]\n")
    manifeste.write_text(json.dumps(sorted(ecrits), ensure_ascii=False))
    return {'dossier': str(dossier), 'notes': sum(1 for e in ecrits if e.endswith('.md'))}
