"""Données métier de l'Atelier ajoutées depuis la première sauvegarde (octobre 2026) : cerveau SEO, agence SEO, back-office
du site, Google, réglages Supabase et Cloudflare Access, dossiers de La Belle Table hors du projet.

Utilisé par ops/sauvegarder-restaurer-lab.py : `capturer` copie ces données dans l'archive (bases SQLite par l'API de
sauvegarde en ligne, cohérente même pendant une écriture), `verifier` contrôle les bases restaurées (intégrité, nombre de
lignes des tables clés). Ce qui se reconstruit seul n'est pas copié : copie du site et dépendances de l'agence (`source`),
aperçus construits (`apercus`). La clé de chiffrement des sauvegardes n'entre jamais dans l'archive.
"""
import fnmatch
import os
import shutil
import sqlite3
from pathlib import Path

from coordination import chemins

# (chemin relatif à la racine du projet, motifs exclus)
DOSSIERS = [
    ('.runtime/cerveau', []),
    ('.runtime/agence-seo', ['source', 'apercus']),
    ('.runtime/site', ['apercus']),
    ('.runtime/google', []),
    ('.runtime/lbt', []),
    ('.runtime/bilans', []),
    ('.runtime/analyses', []),
    ('.runtime/mesures', []),
]
FICHIERS = ['.runtime/quota-codex.json', '.env.supabase', '.env.acces']
# Dossiers de La Belle Table hors du projet (relatifs au dossier personnel) : catalogue, photos, notes Obsidian.
EXTERNES = [chemins.relatif_maison(chemins.DONNEES), chemins.relatif_maison(chemins.OBSIDIAN)]
JAMAIS = {'backup-master.key'}  # la clé reste à part de l'archive qu'elle chiffre
SQLITE = ('.sqlite', '.db', '.sqlite3')
# Tables dont le nombre de lignes est vérifié après restauration (si elles existent dans la base).
TABLES_CLES = ('decision', 'decision_historique', 'ref_page', 'ref_produit', 'contenu_page', 'redaction_page', 'nina_echange',
               'agence_cycle', 'agence_sujet', 'gsc_ligne', 'ga4_page')


def _exclu(rel, motifs):
    premier = rel.parts[0] if rel.parts else ''
    return premier in motifs or rel.name in JAMAIS or any(fnmatch.fnmatch(rel.name, m) for m in motifs)


def _copier_sqlite(src, dst):
    """Copie cohérente (pages WAL validées comprises) d'une base en service ; lecture seule sur la source."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(src.as_uri() + '?mode=ro', uri=True)
    copie = sqlite3.connect(dst)
    try:
        source.backup(copie)
    finally:
        copie.close();source.close()


def _comptes(base):
    db = sqlite3.connect(base.as_uri() + '?mode=ro', uri=True)
    try:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        return {t: db.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in TABLES_CLES if t in tables}
    finally:
        db.close()


def capturer(racine, maison, dest):
    """Copie les données métier dans dest/metier ; rend l'inventaire (fichiers, octets, bases et leurs comptes)."""
    racine, maison, cible = Path(racine).resolve(), Path(maison).resolve(), Path(dest).resolve() / 'metier'
    inventaire = {'fichiers': 0, 'octets': 0, 'bases': {}, 'absents': []}

    def copier(src, rel_archive):
        dst = cible / rel_archive
        if src.suffix in SQLITE:
            _copier_sqlite(src, dst)
            inventaire['bases'][str(rel_archive)] = _comptes(dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True);shutil.copy2(src, dst)
        os.chmod(dst, 0o600)
        inventaire['fichiers'] += 1;inventaire['octets'] += dst.stat().st_size

    for rel, motifs in DOSSIERS:
        base = racine / rel
        if not base.is_dir():
            inventaire['absents'].append(rel);continue
        for src in sorted(base.rglob('*')):
            r = src.relative_to(base)
            if src.is_symlink() or not src.is_file() or any(_exclu(Path(*r.parts[:i + 1]), motifs) for i in range(len(r.parts))):
                continue
            if src.name.endswith(('-wal', '-shm', '-journal')):
                continue  # repris dans la copie cohérente de la base
            copier(src, Path('projet') / rel / r)
    for rel in FICHIERS:
        src = racine / rel
        if src.is_file() and not src.is_symlink():
            copier(src, Path('projet') / rel)
        else:
            inventaire['absents'].append(rel)
    for rel in EXTERNES:
        base = maison / rel
        if not base.is_dir():
            inventaire['absents'].append('~/' + rel);continue
        for src in sorted(base.rglob('*')):
            if src.is_file() and not src.is_symlink() and src.name != '.DS_Store':
                copier(src, Path('maison') / rel / src.relative_to(base))
    return inventaire


def verifier(data, inventaire):
    """Bases restaurées intactes et complètes : intégrité SQLite et mêmes nombres de lignes qu'à la capture."""
    resultat = {}
    for rel, attendus in inventaire['bases'].items():
        base = Path(data).resolve() / 'metier' / rel
        db = sqlite3.connect(base.as_uri() + '?mode=ro&immutable=1', uri=True)
        try:
            integrite = db.execute('PRAGMA integrity_check').fetchone()[0]
        finally:
            db.close()
        if integrite != 'ok':
            raise RuntimeError(f'Base restaurée abîmée : {rel}')
        if _comptes(base) != attendus:
            raise RuntimeError(f'Comptages différents après restauration : {rel}')
        resultat[rel] = attendus
    return {'bases_verifiees': len(resultat), 'fichiers': inventaire['fichiers'], 'octets': inventaire['octets'], 'absents': inventaire['absents']}
