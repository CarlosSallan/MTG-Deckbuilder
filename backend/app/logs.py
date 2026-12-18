import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

from app import usage
from app.errors import error_response

request_id = ContextVar("request_id", default=None)

logger = logging.getLogger("deckforge")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "request_id": request_id.get(),
        }

        line.update(getattr(record, "data", {}))
        if record.exc_info:
            line["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(line)


def setup_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)

    # quitamos los handlers de mas
    for name in ["uvicorn", "uvicorn.error", "uvicorn.access"]:
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.access").disabled = True


async def log_requests(request, call_next):
    request_id.set(uuid.uuid4().hex)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error")
        response = error_response(500, "Internal server error", request_id.get())

    data = {
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "ms": round((time.perf_counter() - start) * 1000, 1),
    }
    
    logger.info("Request", extra={"data": data})
    usage.add(request, response.status_code, data["ms"])
    response.headers["X-Request-ID"] = request_id.get()
    return response
