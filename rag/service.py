"""API de démonstration : loopback + token HTTP. PAS multi-tenant, PAS production."""
from __future__ import annotations
import os
import secrets
from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field
from rag.common import COLLECTION, clients, embed
from qdrant_client import models as m
from rag.policy import validate_vectors
from observability.tracing import traced, attributes, trace_id
from uuid import UUID

app = FastAPI(title='RAG demo', docs_url=None, redoc_url=None)


class Query(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    limit: int = Field(default=4, ge=1, le=8)


@app.get('/health')
def health():
    return {'status': 'alive', 'purpose': 'demo-only'}


@app.post('/search')
def search(q: Query, response: Response, x_internal_token: str | None = Header(default=None),
           traceparent: str | None = Header(default=None), x_brief_id: str | None = Header(default=None)):
    metadata = {'openinference.span.kind': 'CHAIN'}
    if x_brief_id:
        try:
            metadata['brief.id'] = str(UUID(x_brief_id))
        except ValueError:
            pass
    with traced('rag.search', metadata, traceparent=traceparent) as span:
        response.headers['X-Trace-Id'] = trace_id(span)
        return search_authorized(q, x_internal_token, span)


def search_authorized(q, x_internal_token, span):
    token = os.environ.get('RAG_TOKEN')
    if not token or not x_internal_token or not secrets.compare_digest(token, x_internal_token):
        attributes(span, {'http.status_code': 401})
        raise HTTPException(status_code=401, detail='Unauthorized')
    client, ollama = clients()
    vector = embed(ollama, [q.query])[0]
    validate_vectors([vector], 1)
    with traced('qdrant.retrieve', {'openinference.span.kind': 'RETRIEVER'}) as retrieval:
        matches = client.query_points(
            collection_name=COLLECTION + '_active', query=vector,
            query_filter=m.Filter(must=[m.FieldCondition(
                key='classification', match=m.MatchValue(value='demo_public'))]),
            limit=q.limit, with_payload=True)
        attributes(retrieval, {'rag.result_count': len(matches.points),
                              'rag.document_ids': sorted({x.payload.get('doc_id', '') for x in matches.points})})
    return {'results': [
        {'score': float(x.score), 'source': x.payload.get('source'),
         'text': x.payload.get('text'), 'chunk': x.payload.get('chunk'),
         'doc_id': x.payload.get('doc_id'), 'version': x.payload.get('version'),
         'content_hash': x.payload.get('content_hash')}
        for x in matches.points
    ]}
