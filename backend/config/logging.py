import json
import logging
import traceback
from pathlib import Path


class RequestErrorFormatter(logging.Formatter):
    def format(self, record):
        request = getattr(record, "request", None)
        match = getattr(request, "resolver_match", None)
        entry = {
            "severity": "ERROR" if record.levelno >= logging.ERROR else "WARNING",
            "event": "django_request_error" if record.name == "django.request" else "backend_error",
            "status": getattr(record, "status_code", None),
            "view": getattr(match, "view_name", None),
        }
        if record.exc_info:
            exception_type, _, tb = record.exc_info
            entry["exception"] = exception_type.__name__
            entry["frames"] = [
                {"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
                for frame in traceback.extract_tb(tb)
            ]
        return json.dumps(entry)
