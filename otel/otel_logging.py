import logging
import os

from opentelemetry import _logs
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource


class _MessageOnlyFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        exc_info = record.exc_info
        exc_text = record.exc_text
        stack_info = record.stack_info
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        try:
            return super().format(record)
        finally:
            record.exc_info = exc_info
            record.exc_text = exc_text
            record.stack_info = stack_info


def setup_otel_logging() -> None:
    service_name = os.getenv("OTEL_SERVICE_NAME", "python-service")
    resource = Resource.create({"service.name": service_name})

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if not any(isinstance(handler, LoggingHandler) for handler in root.handlers):
        provider = LoggerProvider(resource=resource)
        _logs.set_logger_provider(provider)

        exporter = OTLPLogExporter()
        provider.add_log_record_processor(BatchLogRecordProcessor(exporter))

        handler = LoggingHandler(level=logging.NOTSET, logger_provider=provider)
        root.addHandler(handler)

    if not any(getattr(handler, "_exception_wrapper_console", False) for handler in root.handlers):
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(_MessageOnlyFormatter("%(message)s"))
        console_handler._exception_wrapper_console = True
        root.addHandler(console_handler)
