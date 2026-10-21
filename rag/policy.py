"""Politique volontairement limitée aux deux documents fictifs du laboratoire."""
import hashlib
import math

ALLOWED = {'presentation.md': 'DEMO-001', 'charte.md': 'DEMO-002'}


def documents(folder):
    if folder.is_symlink():
        raise ValueError('Dossier symbolique interdit')
    result = []
    for path in sorted(folder.glob('*.md')):
        if path.name not in ALLOWED or path.is_symlink():
            raise ValueError('Document non autorisé: ' + path.name)
        raw = path.read_text(encoding='utf-8')
        parts = raw.split('---', 2)
        if len(parts) != 3 or parts[0].strip():
            raise ValueError('Métadonnées absentes: ' + path.name)
        meta = {}
        for line in parts[1].splitlines():
            if not line.strip():
                continue
            key, sep, value = line.partition(':')
            if not sep or key.strip() in meta:
                raise ValueError('Métadonnées invalides: ' + path.name)
            meta[key.strip()] = value.strip()
        if meta.get('classification') != 'demo_public' or meta.get('doc_id') != ALLOWED[path.name]:
            raise ValueError('Classification ou identifiant interdit: ' + path.name)
        if not meta.get('version') or not parts[2].strip():
            raise ValueError('Version ou contenu absent: ' + path.name)
        result.append((path, parts[2].strip(), meta, hashlib.sha256(raw.encode()).hexdigest()))
    if not result:
        raise ValueError('Aucun document autorisé')
    return result


def validate_vectors(vectors, count, dimension=None):
    if len(vectors) != count or not vectors:
        raise ValueError('Nombre de vecteurs invalide')
    size = dimension or len(vectors[0])
    if not size:
        raise ValueError('Vecteur vide')
    for vector in vectors:
        if len(vector) != size or not all(math.isfinite(x) for x in vector) or not any(vector):
            raise ValueError('Vecteur invalide')
    return size
