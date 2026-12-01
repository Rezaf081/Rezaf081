class PrivateNoStoreMiddleware:
    """Prevent browser/proxy caches from retaining authenticated customer/financial pages."""
    private_prefixes = ("/app/", "/admin/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith(self.private_prefixes):
            response["Cache-Control"] = "private, no-store, no-cache, max-age=0, must-revalidate"
            response["Pragma"] = "no-cache"
            response["Vary"] = "Cookie"
        return response
