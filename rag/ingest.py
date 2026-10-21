"""Reconstruit intégralement l'index puis bascule son alias atomiquement."""
import uuid
from qdrant_client import models as m
from rag.common import KNOWLEDGE, COLLECTION, ROOT, clients, embed, chunks
from rag.policy import documents, validate_vectors


def main():
    docs = documents(KNOWLEDGE)  # Tout valider avant tout appel aux services.
    q, ollama = clients()
    alias = COLLECTION + '_active'
    generation = COLLECTION + '_' + uuid.uuid4().hex
    points = []
    dimension = None
    for path, text, meta, digest in docs:
        rows = list(chunks(text))
        vectors = embed(ollama, rows)
        dimension = validate_vectors(vectors, len(rows), dimension)
        for i, (row, vector) in enumerate(zip(rows, vectors)):
            points.append(m.PointStruct(id=str(uuid.uuid4()), vector=vector, payload={
                'source': str(path.relative_to(ROOT)), 'text': row, 'chunk': i,
                'content_hash': digest, 'classification': meta['classification'],
                'doc_id': meta['doc_id'], 'version': meta['version'],
            }))
    q.create_collection(generation, vectors_config=m.VectorParams(size=dimension, distance=m.Distance.COSINE))
    # Sur échec, ne pas supprimer la génération: une réponse réseau perdue peut
    # masquer une bascule réussie. L'ancien index est conservé pour retour arrière.
    q.upsert(generation, points=points, wait=True)
    if q.count(generation, exact=True).count != len(points):
        raise RuntimeError('Index incomplet; alias inchangé')
    actions = []
    if any(x.alias_name == alias for x in q.get_aliases().aliases):
        actions.append(m.DeleteAliasOperation(delete_alias=m.DeleteAlias(alias_name=alias)))
    actions.append(m.CreateAliasOperation(create_alias=m.CreateAlias(collection_name=generation, alias_name=alias)))
    q.update_collection_aliases(change_aliases_operations=actions)
    print(f'OK: {len(docs)} documents, {len(points)} fragments; alias {alias}')


if __name__ == '__main__':
    main()
