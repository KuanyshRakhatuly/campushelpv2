import logging
import time

logger = logging.getLogger("campushelp.requests")


class RequestTimingMiddleware:
    """Пишет в лог время ответа каждого запроса — данные для SLI «задержка» (НФТ-01, SLO-2)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        response = self.get_response(request)
        duration_ms = (time.perf_counter() - started) * 1000
        response["Server-Timing"] = f"app;dur={duration_ms:.1f}"
        logger.info("%s %s %s %.1fms", request.method, request.path, response.status_code, duration_ms)
        return response
