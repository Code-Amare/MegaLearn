# core/middleware/tenant_logger.py
import logging

logger = logging.getLogger("tenant_debug")


class TenantLoggerMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        pass
        # host = request.get_host()
        # tenant = getattr(request, "tenant", None)
        # schema = getattr(tenant, "schema_name", None) if tenant else None
        # urlconf = getattr(request, "urlconf", None)
        # logger.warning(
        #     f"[TENANT-DBG] host={host!r} schema={schema!r} urlconf={urlconf!r}"
        # )
        # return self.get_response(request)
