"""Recette réelle RAG → génération locale, sans publication ou réveil d'agent."""
import importlib.util
import json
from pathlib import Path
import sys
import urllib.request
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from observability.tracing import traced, carrier, trace_id, flush


def main():
    spec = importlib.util.spec_from_file_location('atelier', ROOT / 'ops/agent-ollama.py')
    atelier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(atelier)
    brief = str(uuid4())
    with traced('recette.brief', {'brief.id': brief, 'test.scenario': 'PHOENIX-001',
                                'openinference.span.kind': 'CHAIN'}) as span:
        headers = {**carrier(), 'Content-Type': 'application/json',
                   'X-Internal-Token': (ROOT / '.runtime/rag-token').read_text().strip(),
                   'X-Brief-Id': brief}
        req = urllib.request.Request('http://127.0.0.1:8008/search',
            data=json.dumps({'query': 'Quels principes de ton et de prudence pour la société fictive ?', 'limit': 2}).encode(),
            headers=headers)
        with urllib.request.urlopen(req, timeout=120) as r:
            context = json.load(r)
            rag_trace = r.headers['X-Trace-Id']
        assert rag_trace == trace_id(span)
        docs = sorted({x['doc_id'] for x in context['results']})
        assert set(docs) == {'DEMO-001', 'DEMO-002'}
        prompt = 'À partir des seules sources suivantes, écris trois règles de rédaction prudente. '
        prompt += 'Aucune publication.\n' + json.dumps(context['results'], ensure_ascii=False)
        text, metrics = atelier.generate(prompt, {'brief.id': brief})
        assert metrics['trace_id'] == trace_id(span)
        result = {'test_id': 'PHOENIX-001', 'brief_id': brief, 'trace_id': trace_id(span),
                  'doc_ids': docs, 'metrics': metrics, 'publication_authorized': False,
                  'codex_calls': 0, 'status': 'GENERATED_PENDING_TRACE_VERIFICATION'}
        out = ROOT / 'outputs/observability'
        out.mkdir(exist_ok=True, parents=True)
        (out / (brief + '.md')).write_text(text + '\n')
    flush()
    (ROOT / 'docs/recettes/phoenix-001.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
