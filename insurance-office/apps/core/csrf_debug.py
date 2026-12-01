"""Development-only helper to inspect the current browser session's CSRF token."""
from django.conf import settings
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.http import require_GET


@require_GET
def csrf_debug_token(request):
    # This endpoint deliberately does not exist in production.
    if not settings.DEBUG:
        return JsonResponse({"error": "not found"}, status=404)
    token = get_token(request)  # ensures matching csrftoken cookie is issued by CsrfViewMiddleware
    response = JsonResponse({"csrfToken": token, "note": "Development only; use with this browser's csrftoken cookie."})
    response["Cache-Control"] = "private, no-store, no-cache, max-age=0"
    response["Pragma"] = "no-cache"
    response["Vary"] = "Cookie"
    return response
