"""Cerveau SEO, couche brute : chaque fichier source archivé à l'identique, chaque ligne de tableau conservée avec toutes ses cellules.

Rien n'est interprété ici : pas de conversion de nombre, pas de modèle. Les couches suivantes (référentiel, recherche, graphe)
se reconstruisent à partir de cette couche. Base hors Git : .runtime/cerveau/. Voir docs/CERVEAU_SEO.md.
"""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import zipfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DOSSIER = ROOT / '.runtime/cerveau'
BASE = DOSSIER / 'lbt.sqlite'
ARCHIVE = DOSSIER / 'sources'
XLSX = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main', 'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
IGNORES = {'.DS_Store'}

SCHEMA = '''
CREATE TABLE IF NOT EXISTS fichier_source(
  id INTEGER PRIMARY KEY, chemin TEXT NOT NULL, nom TEXT NOT NULL, genre TEXT NOT NULL, taille INTEGER NOT NULL,
  sha256 TEXT NOT NULL UNIQUE, archive TEXT NOT NULL, importe_le TEXT NOT NULL, lot TEXT NOT NULL, remplace INTEGER REFERENCES fichier_source(id));
CREATE TABLE IF NOT EXISTS ligne_brute(
  fichier_id INTEGER NOT NULL REFERENCES fichier_source(id), onglet TEXT NOT NULL, numero INTEGER NOT NULL, cellules TEXT NOT NULL,
  PRIMARY KEY(fichier_id, onglet, numero));
CREATE TABLE IF NOT EXISTS document_brut(
  fichier_id INTEGER NOT NULL REFERENCES fichier_source(id), partie TEXT NOT NULL, texte TEXT NOT NULL, PRIMARY KEY(fichier_id, partie));
CREATE TABLE IF NOT EXISTS rapport_import(
  fichier_id INTEGER NOT NULL REFERENCES fichier_source(id), onglet TEXT NOT NULL, lues INTEGER NOT NULL, stockees INTEGER NOT NULL,
  colonnes INTEGER NOT NULL, remarque TEXT NOT NULL DEFAULT '', PRIMARY KEY(fichier_id, onglet));
'''


class ImportRefuse(ValueError):
    pass


def connecter(chemin=BASE):
    Path(chemin).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(chemin, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(SCHEMA)
    os.chmod(chemin, 0o600)
    return db


def empreinte(chemin):
    h = sha256()
    with open(chemin, 'rb') as f:
        for bloc in iter(lambda: f.read(1 << 20), b''):
            h.update(bloc)
    return h.hexdigest()


# Lecteurs : chacun rend une liste de (onglet, lignes) où chaque ligne est la liste des cellules, en texte non converti.

def lire_csv(contenu):
    texte = contenu.decode('utf-8-sig')
    echantillon = texte[:20000]
    candidats = []
    for sep in [',', ';', '\t', '|']:
        lignes = list(csv.reader(io.StringIO(texte), delimiter=sep))
        largeurs = {len(l) for l in lignes if l}
        if lignes and len(lignes[0]) > 1:
            # Le bon séparateur donne la même largeur sur presque toutes les lignes.
            regulieres = sum(len(l) == len(lignes[0]) for l in lignes) / max(1, len(lignes))
            candidats.append((regulieres, len(lignes[0]), sep, lignes))
    if not candidats:
        return [('csv', [l for l in csv.reader(io.StringIO(texte))])], 'séparateur unique ou une seule colonne'
    regulieres, _, sep, lignes = max(candidats, key=lambda c: (c[0], c[1]))
    largeurs = sorted({len(l) for l in lignes[1:] if l} - {len(lignes[0])})
    remarque = f'séparateur « {sep} »' + ('' if regulieres == 1 else f', en-tête de {len(lignes[0])} colonnes, autres lignes de ' + ' ou '.join(map(str, largeurs)) + ' (rien n’est retiré)')
    return [('csv', lignes)], remarque


def _colonne(reference):
    n = 0
    for c in re.match(r'[A-Z]+', reference).group():
        n = n * 26 + ord(c) - 64
    return n - 1


def lire_xlsx(contenu):
    """Classeur Excel lu à la main (zip + XML) : chaque cellule à sa vraie colonne, les vides comprises."""
    z = zipfile.ZipFile(io.BytesIO(contenu))
    partages = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')):
            partages.append(''.join(t.text or '' for t in si.iter('{%s}t' % XLSX['m'])))
    classeur = ET.fromstring(z.read('xl/workbook.xml'))
    liens = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    sortie = []
    for feuille in classeur.find('m:sheets', XLSX):
        cible = liens[feuille.get('{%s}id' % XLSX['r'])].lstrip('/')
        cible = cible if cible.startswith('xl/') else 'xl/' + cible
        lignes = []
        for rang in ET.fromstring(z.read(cible)).findall('.//m:sheetData/m:row', XLSX):
            cellules = {}
            for c in rang.findall('m:c', XLSX):
                t, v = c.get('t'), c.find('m:v', XLSX)
                if t == 'inlineStr':
                    valeur = ''.join(e.text or '' for e in c.iter('{%s}t' % XLSX['m']))
                elif v is None:
                    valeur = ''
                elif t == 's':
                    valeur = partages[int(v.text)]
                else:
                    valeur = v.text or ''
                cellules[_colonne(c.get('r'))] = valeur
            numero = int(rang.get('r'))
            # Une ligne vide à l'intérieur de la feuille reste une ligne : la numérotation suit le classeur.
            while len(lignes) < numero - 1:
                lignes.append([])
            lignes.append([cellules.get(i, '') for i in range(max(cellules) + 1)] if cellules else [])
        sortie.append((feuille.get('name'), lignes))
    return sortie


def texte_pdf(chemin):
    """Texte intégral d'un PDF par PDFKit (macOS), conservé pour la provenance ; les PDF ne font pas foi."""
    script = ROOT / 'ops/pdf-texte.swift'
    try:
        return subprocess.run(['swift', str(script), str(chemin)], capture_output=True, text=True, timeout=300, check=True).stdout
    except (subprocess.SubprocessError, OSError) as exc:
        raise ImportRefuse('texte du PDF illisible : ' + type(exc).__name__)


def genre(chemin):
    if chemin.is_dir() and (chemin / '.git').exists():
        return 'depot'
    return {'.csv': 'csv', '.xlsx': 'xlsx', '.pdf': 'pdf', '.html': 'html', '.htm': 'html', '.md': 'texte', '.json': 'json', '.txt': 'texte'}.get(chemin.suffix.lower(), 'autre')


def _archiver(chemin, signature):
    ARCHIVE.mkdir(mode=0o700, parents=True, exist_ok=True)
    cible = ARCHIVE / (signature + chemin.suffix.lower())
    if not cible.exists():
        shutil.copyfile(chemin, cible)
        os.chmod(cible, 0o400)
    return cible


def importer_fichier(db, chemin, racine, lot):
    """Importe un fichier. Rend un résumé ; un fichier déjà importé (même empreinte) n'est pas réimporté."""
    chemin, racine = Path(chemin), Path(racine)
    signature = empreinte(chemin)
    deja = db.execute('SELECT id FROM fichier_source WHERE sha256=?', (signature,)).fetchone()
    relatif = str(chemin.relative_to(racine))
    if deja:
        return {'fichier': relatif, 'etat': 'déjà importé', 'id': deja['id']}
    sorte = genre(chemin)
    contenu = chemin.read_bytes()
    precedent = db.execute('SELECT id FROM fichier_source WHERE chemin=? ORDER BY id DESC LIMIT 1', (relatif,)).fetchone()
    archive = _archiver(chemin, signature)
    curseur = db.execute('INSERT INTO fichier_source(chemin,nom,genre,taille,sha256,archive,importe_le,lot,remplace) VALUES(?,?,?,?,?,?,?,?,?)',
                         (relatif, chemin.name, sorte, len(contenu), signature, str(archive.relative_to(ROOT)), datetime.now(timezone.utc).isoformat(), lot, precedent['id'] if precedent else None))
    fid = curseur.lastrowid
    onglets = []
    if sorte == 'csv':
        lus, remarque = lire_csv(contenu)
        onglets = [(nom, lignes, remarque) for nom, lignes in lus]
    elif sorte == 'xlsx':
        onglets = [(nom, lignes, '') for nom, lignes in lire_xlsx(contenu)]
    elif sorte == 'pdf':
        db.execute('INSERT INTO document_brut VALUES(?,?,?)', (fid, 'texte', texte_pdf(chemin)))
    elif sorte in {'html', 'texte', 'json'}:
        db.execute('INSERT INTO document_brut VALUES(?,?,?)', (fid, 'texte', contenu.decode('utf-8', errors='replace')))
    for nom, lignes, remarque in onglets:
        db.executemany('INSERT INTO ligne_brute VALUES(?,?,?,?)', [(fid, nom, i, json.dumps(l, ensure_ascii=False)) for i, l in enumerate(lignes, 1)])
        stockees = db.execute('SELECT count(*) FROM ligne_brute WHERE fichier_id=? AND onglet=?', (fid, nom)).fetchone()[0]
        db.execute('INSERT INTO rapport_import VALUES(?,?,?,?,?,?)', (fid, nom, len(lignes), stockees, max((len(l) for l in lignes), default=0), remarque))
    return {'fichier': relatif, 'etat': 'importé', 'id': fid, 'genre': sorte, 'onglets': [(n, len(l)) for n, l, _ in onglets]}


def importer_depot(db, depot, racine, lot):
    """Un dépôt Git : chaque fichier suivi est archivé et rattaché au commit courant."""
    depot = Path(depot)
    commit = subprocess.run(['git', '-C', str(depot), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    suivis = subprocess.run(['git', '-C', str(depot), 'ls-files', '-z'], capture_output=True, text=True, check=True).stdout.split('\0')
    resultats = [importer_fichier(db, depot / f, racine, lot + '@' + commit[:12]) for f in suivis if f and (depot / f).is_file()]
    return {'depot': str(depot.relative_to(racine)), 'commit': commit, 'fichiers': len(resultats), 'nouveaux': sum(r['etat'] == 'importé' for r in resultats)}


def importer_dossier(racine, chemin_base=BASE):
    """Importe tout le dossier de données. Rend le bilan ; les écarts lues/stockées font échouer l'import."""
    racine = Path(racine).resolve()
    lot = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    bilan = {'lot': lot, 'fichiers': [], 'depots': []}
    with connecter(chemin_base) as db:
        depots = [p for p in racine.rglob('.git') if p.is_dir()]
        exclus = [d.parent for d in depots]
        for chemin in sorted(racine.rglob('*')):
            if chemin.is_dir() or chemin.name in IGNORES or any(p.startswith('.') for p in chemin.relative_to(racine).parts):
                continue
            if any(e in chemin.parents for e in exclus):
                continue
            bilan['fichiers'].append(importer_fichier(db, chemin, racine, lot))
        for d in exclus:
            bilan['depots'].append(importer_depot(db, d, racine, lot))
        ecarts = db.execute('SELECT f.chemin, r.onglet, r.lues, r.stockees FROM rapport_import r JOIN fichier_source f ON f.id=r.fichier_id WHERE r.lues!=r.stockees').fetchall()
        if ecarts:
            raise ImportRefuse('lignes perdues : ' + '; '.join(f'{e[0]} › {e[1]} ({e[2]} lues, {e[3]} stockées)' for e in ecarts))
    return bilan


def resume(chemin_base=BASE):
    """État de la couche brute, pour le rapport et l'interface."""
    with connecter(chemin_base) as db:
        return {
            'fichiers': db.execute('SELECT count(*) FROM fichier_source').fetchone()[0],
            'par_genre': dict(db.execute('SELECT genre, count(*) FROM fichier_source GROUP BY genre').fetchall()),
            'lignes': db.execute('SELECT count(*) FROM ligne_brute').fetchone()[0],
            'documents': db.execute('SELECT count(*) FROM document_brut').fetchone()[0],
            'ecarts': db.execute('SELECT count(*) FROM rapport_import WHERE lues!=stockees').fetchone()[0],
            'onglets': [dict(r) for r in db.execute('SELECT f.chemin, r.onglet, r.lues, r.stockees, r.colonnes, r.remarque FROM rapport_import r JOIN fichier_source f ON f.id=r.fichier_id ORDER BY f.chemin, r.onglet')],
        }
