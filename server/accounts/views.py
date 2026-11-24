"""Plain Django views used outside the Ninja API."""

from django.http import HttpRequest, JsonResponse


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    """Answer a failed CSRF check with JSON instead of Django's HTML page."""
    return JsonResponse({"error": "csrf_failed"}, status=403)
