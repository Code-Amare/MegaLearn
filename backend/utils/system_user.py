from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.contrib.auth import get_user_model

User = get_user_model()


def get_system_user(tenant):
    """
    Returns the system user for the given tenant.
    If it doesn't exist, create it.
    Ensures only one system user per tenant.
    System cannot login (unusable password).
    """
    try:
        return User.objects.get(role="system", tenant=tenant)
    except ObjectDoesNotExist:
        with transaction.atomic():
            system_user, created = User.objects.get_or_create(
                role="system",
                tenant=tenant,
                defaults={
                    "email": f"system@{tenant.schema_name}.megalearn.com",
                    "is_active": True,
                },
            )
            if created:
                system_user.set_unusable_password()
                system_user.save()
            return system_user
