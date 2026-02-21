from django.db import models
from django.db.models import Q
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.contrib.postgres.fields import ArrayField

User = get_user_model()


class AdminAction(models.Model):
    ACTION_TYPES = [
        ("create_user", "Create User"),
        ("create_student", "Create Student"),
        ("create_bulk_user", "Create Bulk User"),
        ("create_bulk_attendance_recored", "Create Bulk Attendance Recored"),
        ("create_attendance_recored", "Create Attendance Recored"),
        ("create_bulk_card", "Create Bulk Card"),
        ("create_card", "Create Card"),
        ("create_bulk_student", "Create Bulk Student"),
        ("update_user", "Update User"),
        ("delete_user", "Delete User"),
        ("restore_user", "Restore User"),
        ("approve_request", "Approve Request"),
        ("reject_request", "Reject Request"),
        ("manage_fee", "Manage Fee"),
        ("generate_report", "Generate Report"),
        ("manage_inventory", "Manage Inventory"),
        ("password_change", "Password Change"),
    ]

    admin = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="admin_actions",
        limit_choices_to={"role__in": ["admin", "staff"]},
    )
    action_type = models.CharField(max_length=30, choices=ACTION_TYPES)
    target_model = models.CharField(max_length=100, blank=True, null=True)
    target_id = ArrayField(models.IntegerField(), default=list)
    description = models.TextField(blank=True, null=True)
    changed_data = models.JSONField(
        blank=True, null=True
    )  # {"previous": {...}, "now": {...}} for frontend highlighting
    is_undoable = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.admin.email} {self.action_type} on {self.target_model} at {self.timestamp}"


class TemporaryPassword(models.Model):
    user_id = models.IntegerField()
    password = models.CharField(max_length=150)

    def __str__(self):
        return f"User: {self.user}"


class Card(models.Model):
    sn = models.BigIntegerField(unique=True, default=0)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="card_set",
        db_index=True,
    )
    expired_day = models.DateField(db_index=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(is_deleted=False),
                name="unique_active_card_per_user",
            )
        ]

        indexes = [
            models.Index(fields=["user", "expired_day"]),
            models.Index(
                fields=["expired_day"],
                name="card_exp_not_deleted",
                condition=models.Q(is_deleted=False),
            ),
        ]

    def is_expired(self):
        return timezone.now().date() > self.expired_day

    def __str__(self):
        return f"{self.user.full_name} - {self.sn}"


class CardSNCounter(models.Model):
    last_sn = models.BigIntegerField(default=0)

    @classmethod
    def next_sn(cls):
        counter, _ = cls.objects.get_or_create(pk=1)
        counter.last_sn += 1
        counter.save()
        return counter.last_sn
