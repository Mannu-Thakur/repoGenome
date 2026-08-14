try:
    from opentelemetry import trace, metrics
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.resources import Resource
    OTEL_AVAILABLE = True
except ImportError:
    OTEL_AVAILABLE = False
    trace = None

try:
    from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
except ImportError:
    class DummyMetric:
        def __init__(self, *args, **kwargs): pass
        def labels(self, *args, **kwargs): return self
        def inc(self, *args, **kwargs): pass
        def observe(self, *args, **kwargs): pass
        def set(self, *args, **kwargs): pass
    Counter = Histogram = Gauge = DummyMetric
    generate_latest = lambda: b""
    CONTENT_TYPE_LATEST = "text/plain"

repo_index_jobs_total = Counter('repo_index_jobs_total', 'Total index jobs', ['status'])
repo_index_failures_total = Counter('repo_index_failures_total', 'Failed index jobs')
repo_files_processed_total = Counter('repo_files_processed_total', 'Files processed')
repo_symbols_extracted_total = Counter('repo_symbols_extracted_total', 'Symbols extracted')
repo_graph_nodes_total = Gauge('repo_graph_nodes_total', 'Graph nodes', ['label'])
repo_graph_edges_total = Gauge('repo_graph_edges_total', 'Graph edges', ['type'])
repo_parse_duration_seconds = Histogram('repo_parse_duration_seconds', 'Parse duration', buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0])
repo_graph_build_duration_seconds = Histogram('repo_graph_build_duration_seconds', 'Graph build duration')
repo_embedding_duration_seconds = Histogram('repo_embedding_duration_seconds', 'Embedding duration')
repo_ai_queries_total = Counter('repo_ai_queries_total', 'AI queries', ['query_type', 'provider'])
repo_ai_query_latency_seconds = Histogram('repo_ai_query_latency_seconds', 'AI query latency')
repo_ai_tokens_total = Counter('repo_ai_tokens_total', 'LLM tokens', ['type', 'provider'])
repo_cache_hits_total = Counter('repo_cache_hits_total', 'Cache hits', ['key_prefix'])
repo_cache_misses_total = Counter('repo_cache_misses_total', 'Cache misses', ['key_prefix'])
http_requests_total = Counter('http_requests_total', 'HTTP requests', ['method', 'path', 'status'])
http_request_duration_seconds = Histogram('http_request_duration_seconds', 'HTTP latency', ['method', 'path'])

def setup_telemetry(endpoint: str, service_name: str, enabled: bool = True) -> None:
    if not enabled or not OTEL_AVAILABLE:
        return
        
    resource = Resource.create({"service.name": service_name})
    
    tracer_provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(tracer_provider)
    
    otlp_exporter = OTLPSpanExporter(endpoint=endpoint)
    span_processor = BatchSpanProcessor(otlp_exporter)
    tracer_provider.add_span_processor(span_processor)

def get_tracer(name: str):
    if not OTEL_AVAILABLE or trace is None:
        return None
    return trace.get_tracer(name)
