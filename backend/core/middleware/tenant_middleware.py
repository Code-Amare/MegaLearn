from django.conf import settings
from django.db import connection
from account.models import Domain  # your tenant domain model


class SimpleTenantMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(":")[0]

        try:
            domain = Domain.objects.get(domain=host)
            tenant = domain.tenant
            if tenant.schema_name == "public":
                request.urlconf = settings.PUBLIC_SCHEMA_URLCONF
                connection.set_schema_to_public()
            else:
                request.urlconf = settings.TENANT_URLCONF
                connection.set_schema(tenant.schema_name)

        except Domain.DoesNotExist:
            connection.set_schema("public")
            request.urlconf = settings.ROOT_URLCONF

        return self.get_response(request)
