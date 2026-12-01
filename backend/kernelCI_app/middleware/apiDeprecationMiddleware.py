"""Mark the unversioned /api/ routes as deprecated. /api/v2/ is the successor."""

from kernelCI_app.helpers.errorHandling import NOT_FOUND_SINCE, version_number


class ApiDeprecationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path
        number = None
        if path.startswith("/api/v"):
            token = path[len("/api/v") :].split("/", 1)[0]
            number = version_number(f"v{token}")
        if path.startswith("/api/") and (number is None or number < NOT_FOUND_SINCE):
            response["Deprecation"] = "true"
            successor = f"/api/v{NOT_FOUND_SINCE}/" + path[len("/api/") :]
            query = request.META.get("QUERY_STRING")
            if query:
                successor = f"{successor}?{query}"
            response["Link"] = f'<{successor}>; rel="successor-version"'
        return response
