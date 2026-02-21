from django.db import models
from django.utils import timezone
from django.contrib.postgres.fields import ArrayField
from django.contrib.auth import get_user_model
from datetime import timedelta, datetime

User = get_user_model()


class AttendanceType(models.Model):
    ROLE_CHOICES = [
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("parent", "Parent"),
        ("staff", "Staff"),
        ("admin", "Admin"),
        ("superadmin", "Super Admin"),
    ]

    DAYS_OF_WEEK = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
    ]

    name = models.CharField(max_length=100)  # e.g. Morning, Exam, Library
    description = models.TextField(blank=True)
    valid_days = ArrayField(models.IntegerField(choices=DAYS_OF_WEEK), default=list)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_all = models.BooleanField(default=False)
    allowed_users = ArrayField(models.IntegerField(), default=list)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, null=True, blank=True)
    grace_time = models.DurationField(default=timedelta(minutes=15))
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class AttendanceRecord(models.Model):
    STATUS_CHOICES = [
        ("present", "Present"),
        ("late", "Late"),
        ("absent", "Absent"),
        ("special", "Special Case"),
    ]

    attendance_type = models.ForeignKey(
        AttendanceType, on_delete=models.CASCADE, related_name="records"
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, blank=True)
    special_note = models.TextField(blank=True, null=True)

    class Meta:
        unique_together = ("attendance_type", "user")

    def save(self, *args, **kwargs):
        if not self.status:  # auto-determine only if not pre-set
            now = self.timestamp
            start_dt = datetime.combine(now.date(), self.attendance_type.start_time)
            end_dt = datetime.combine(now.date(), self.attendance_type.end_time)
            grace_limit = start_dt + self.attendance_type.grace_time

            if start_dt <= now <= end_dt:
                if now <= grace_limit:
                    self.status = "present"
                else:
                    self.status = "late"
            else:
                self.status = "absent"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user} - {self.attendance_type} ({self.status})"
