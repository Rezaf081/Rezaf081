from django.db import connection
from django.http import HttpResponse
from django.views.decorators.http import require_GET

@require_GET
def healthz(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return HttpResponse("ok", content_type="text/plain")
    except Exception:
        return HttpResponse("unavailable", status=503, content_type="text/plain")
