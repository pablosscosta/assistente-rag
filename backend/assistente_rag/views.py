from django.http import HttpRequest, JsonResponse


def health(request: HttpRequest) -> JsonResponse:
    """For the hosting's health check. It does not touch the database, so the checks do not
    keep the free database awake."""
    return JsonResponse({"status": "ok"})
