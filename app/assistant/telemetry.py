"""Traces da aplicação, exportados por OTLP/HTTP para o Collector.

A aplicação instrumenta uma vez, em padrão aberto; o destino é decisão do
Collector (otel/otel-collector.yaml), que também redige CPF e salário antes
de exportar para o Jaeger. Captura de conteúdo é política de ambiente, numa
configuração só: em production nenhum conteúdo vai ao trace; em development
pergunta, mensagens ao modelo e resposta vão, para o suporte investigar.
"""

import json

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from . import config


def capture_content() -> bool:
    return config.APP_ENV == "development"


def set_content(span, key: str, value) -> None:
    """Atributo de conteúdo só existe em development."""
    if capture_content():
        span.set_attribute(key, value)


def setup() -> None:
    resource = Resource.create({"service.name": config.OTEL_SERVICE_NAME,
                                "deployment.environment.name": config.APP_ENV})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=f"{config.OTEL_EXPORTER_OTLP_ENDPOINT}/v1/traces")
    provider.add_span_processor(BatchSpanProcessor(exporter, schedule_delay_millis=1000))
    trace.set_tracer_provider(provider)


tracer = trace.get_tracer("assistant")


def messages_attribute(messages: list[dict]) -> str:
    return json.dumps(messages, ensure_ascii=False)
