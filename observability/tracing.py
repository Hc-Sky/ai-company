"""OpenTelemetry manuel : endpoint fixe, métadonnées explicitement autorisées."""
from contextlib import contextmanager
import json
from threading import Lock

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.propagate import extract, inject
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

ALLOWED = frozenset({
    'openinference.span.kind', 'llm.model_name', 'llm.provider',
    'llm.token_count.prompt', 'llm.token_count.completion', 'llm.token_count.total',
    'embedding.model_name', 'rag.result_count', 'rag.document_ids',
    'brief.id', 'paperclip.issue_id', 'paperclip.run_id', 'paperclip.agent_id',
    'error.type', 'http.status_code', 'cost.status', 'test.scenario',
})
_provider = None
_lock = Lock()


def provider():
    global _provider
    with _lock:
        if _provider is None:
            _provider = TracerProvider(resource=Resource.create({
                'service.name': 'ai-company-lab', 'openinference.project.name': 'LAB-local',
            }))
            _provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(
                endpoint='http://127.0.0.1:6006/v1/traces', timeout=1),
                max_queue_size=256, max_export_batch_size=64,
                schedule_delay_millis=1000, export_timeout_millis=1500))
    return _provider


def attributes(span, values):
    for key, value in values.items():
        if key in ALLOWED and value is not None:
            span.set_attribute(key, value)
    metadata = {k: v for k, v in values.items() if k in ALLOWED and
                (k.startswith('paperclip.') or k == 'brief.id') and v is not None}
    if metadata:
        span.set_attribute('metadata', json.dumps(metadata))


@contextmanager
def traced(name, values=None, traceparent=None):
    context = extract({'traceparent': traceparent}) if traceparent else None
    with provider().get_tracer('ai-company.manual').start_as_current_span(
            name, context=context, record_exception=False, set_status_on_exception=False) as span:
        attributes(span, values or {})
        try:
            yield span
        except BaseException as exc:
            # Exception messages can contain URLs, tokens or prompt fragments.
            attributes(span, {'error.type': type(exc).__name__})
            span.set_status(Status(StatusCode.ERROR))
            raise
        else:
            if span.status.status_code == StatusCode.UNSET:
                span.set_status(Status(StatusCode.OK))


def carrier():
    headers = {}
    inject(headers)
    return headers


def trace_id(span):
    return format(span.get_span_context().trace_id, '032x')


def flush():
    if _provider is not None:
        return _provider.force_flush(timeout_millis=2000)
    return True
