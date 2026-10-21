import unittest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from observability import tracing


class TraceSafetyTests(unittest.TestCase):
    def setUp(self):
        self.old = tracing._provider
        self.exporter = InMemorySpanExporter()
        self.provider = TracerProvider()
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        tracing._provider = self.provider

    def tearDown(self):
        tracing._provider = self.old
        self.provider.shutdown()

    def test_prompt_and_exception_message_not_exported(self):
        secret = 'SECRET_SENTINEL_NEVER_EXPORT'
        with self.assertRaises(RuntimeError):
            with tracing.traced('safe', {'input.value': secret, 'authorization': secret}):
                raise RuntimeError(secret)
        span = self.exporter.get_finished_spans()[0]
        self.assertNotIn(secret, span.to_json())
        self.assertEqual(span.attributes['error.type'], 'RuntimeError')
        self.assertEqual(span.status.status_code.name, 'ERROR')
        self.assertEqual(len(span.events), 0)

    def test_parent_crosses_service_boundary(self):
        with tracing.traced('root') as root:
            headers = tracing.carrier()
            tid = tracing.trace_id(root)
        with tracing.traced('service', traceparent=headers['traceparent']) as child:
            self.assertEqual(tracing.trace_id(child), tid)
            self.assertEqual(child.parent.span_id, root.get_span_context().span_id)


if __name__ == '__main__':
    unittest.main()
