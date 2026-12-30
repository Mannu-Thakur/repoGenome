from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opentelemetry.trace import Tracer

try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.resources import Resource
    OTEL_AVAILABLE = True
except ImportError:
    OTEL_AVAILABLE = False

# Export these names for the application's metrics endpoint.
if TYPE_CHECKING:
    from prometheus_client import Counter, Histogram, Gauge
    from prometheus_client import generate_latest as generate_latest
    from prometheus_client import CONTENT_TYPE_LATEST as CONTENT_TYPE_LATEST
else:
    try:
        from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
    except ImportError:
        class DummyMetric:
            def __init__(self, *args: object, **kwargs: object) -> None: pass
            def labels(self, *args: object, **kwargs: object) -> DummyMetric: return self
            def inc(self, *args: object, **kwargs: object) -> None: pass
            def observe(self, *args: object, **kwargs: object) -> None: pass
            def set(self, *args: object, **kwargs: object) -> None: pass

        Counter = Histogram = Gauge = DummyMetric

        def generate_latest() -> bytes:
            return b""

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

def get_tracer(name: str) -> Tracer | None:
    if not OTEL_AVAILABLE:
        return None
    return trace.get_tracer(name)
