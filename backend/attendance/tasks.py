from core.celery import app
from .models import AttendanceRecord
from django.contrib.auth import get_user_model
from utils.system_user import get_system_user
from django.db import transaction
from admins.models import AdminAction

User = get_user_model()


@app.task(bind=True)
def finalize_attendance(tenant, attendance_type):
    system = get_system_user(tenant)

    absent_users = User.objects.filter(
        records__attendance_type=attendance_type, tenant=tenant
    ).exclude(records__status__in=["present", "late", "special"])

    recored_list = []
    for absent_user in absent_users:
        recored_list.append(
            AttendanceRecord(
                attendance_type=attendance_type, user=absent_user, status="absent"
            )
        )

    with transaction.atomic():
        bulk_recoreds = AttendanceRecord.objects.bulk_create(
            recored_list, return_defaults=True
        )

        recored_ids = [recored.id for recored in bulk_recoreds if recored.id]

        AdminAction.objects.create(
            action_type="create_bulk_attendance_recored",
            admin=system,
            target_model="AttendanceRecord",
            target_id=recored_ids,
            description="User are recoreded",
            changed_data={"previous": None, "now": {"status": "absent"}},
            is_undoable=True,
        )
