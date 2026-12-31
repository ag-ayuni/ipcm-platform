from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class StandardPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 500

    def get_paginated_response(self, data):
        return Response({"count": self.page.paginator.count, "page": self.page.number,
                         "pages": self.page.paginator.num_pages, "page_size": self.get_page_size(self.request), "results": data})


def paginate_list(request, items, extra=None):
    """Same response shape as StandardPagination, for lists filtered in Python (computed statuses)."""
    try:
        size = max(1, min(200, int(request.query_params.get("page_size", 25))))
        page = max(1, int(request.query_params.get("page", 1)))
    except ValueError:
        size, page = 25, 1
    count = len(items)
    pages = max(1, -(-count // size))
    page = min(page, pages)
    out = {"count": count, "page": page, "pages": pages, "page_size": size, "results": items[(page - 1) * size: page * size]}
    if extra:
        out.update(extra)
    return Response(out)


def exception_handler(exc, context):
    """Consistent, non-revealing errors (OWASP A10): known problems become 4xx with a plain message,
    anything unexpected is logged server-side with a reference and returned as a generic 500 — never a stack trace."""
    import logging
    import uuid

    from django.core.exceptions import ValidationError as DjangoValidationError
    from django.db import DataError, IntegrityError
    from rest_framework import status
    from rest_framework.response import Response
    from rest_framework.views import set_rollback

    from .datarules import ImportBlocked

    if isinstance(exc, ImportBlocked):
        set_rollback()
        return Response({"detail": exc.message, "report": exc.report}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, (DjangoValidationError, DataError, IntegrityError)):
        set_rollback()  # ATOMIC_REQUESTS: undo anything the failed request wrote
    if isinstance(exc, DjangoValidationError):
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, DataError):
        return Response({"detail": "A value is too long or in the wrong format."}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, IntegrityError):
        return Response({"detail": "This record conflicts with an existing one."}, status=status.HTTP_409_CONFLICT)
    response = drf_exception_handler(exc, context)
    if response is None:
        set_rollback()
        ref = uuid.uuid4().hex[:10]
        logging.getLogger("django.request").exception("Unhandled error ref=%s", ref, exc_info=exc)
        return Response({"detail": f"Something went wrong on our side (ref {ref}). Please try again or contact support."},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    if response.status_code in (401, 403):
        from apps.accounts.security import event
        req = context.get("request")
        if req is not None and response.status_code == 403:
            event("access_denied", req, getattr(req, "user", None), path=req.path)
    if isinstance(response.data, dict) and "detail" in response.data:
        response.data = {"detail": str(response.data["detail"])}
    elif isinstance(response.data, dict):
        msgs = []
        for k, v in response.data.items():
            msgs.extend(str(x) for x in (v if isinstance(v, list) else [v]))
        n = len(response.data)
        lead = f"Please correct {n} field{'s' if n > 1 else ''}: " if n > 1 else ""
        response.data = {"detail": lead + " ".join(msgs), "errors": response.data}
    elif isinstance(response.data, list):
        response.data = {"detail": " ".join(str(x) for x in response.data)}
    return response
