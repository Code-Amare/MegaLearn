from django.db import models
from django.contrib.auth import get_user_model
from datetime import timezone


User = get_user_model()


class Event(models.Model):
    VISIBILITY_CHOICES = [
        ("all", "All Users"),
        ("students", "Students Only"),
        ("teachers", "Teachers Only"),
        ("staff", "Staff Only"),
        ("custom", "Custom Group/Class"),
    ]

    title = models.CharField(max_length=255)
    description = models.TextField()
    location = models.CharField(max_length=255, blank=True, null=True)

    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

    visibility = models.CharField(
        max_length=20, choices=VISIBILITY_CHOICES, default="all"
    )
    target_classes = models.ManyToManyField("Class", blank=True)
    target_users = models.ManyToManyField(User, blank=True)

    attachments = models.FileField(upload_to="events/", blank=True, null=True)

    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="events_created",
    )

    # Attendance control
    requires_attendance = models.BooleanField(default=False)
    attendance_start_time = models.DateTimeField(blank=True, null=True)
    attendance_end_time = models.DateTimeField(blank=True, null=True)
    late_after_minutes = models.PositiveIntegerField(default=0)  # grace period

    is_cancelled = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def is_past(self):
        return timezone.now() > self.end_time

    def __str__(self):
        return f"{self.title} ({self.start_time.date()})"


class EventAttendance(models.Model):
    STATUS_CHOICES = [
        ("on_time", "On Time"),
        ("late", "Late"),
        ("absent", "Absent"),
    ]
    METHOD_CHOICES = [
        ("qr", "QR Code"),
        ("biometric", "Biometric"),
        ("manual", "Manual Entry"),
    ]

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="attendances"
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    check_in_time = models.DateTimeField(auto_now_add=True)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default="manual")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="on_time")

    class Meta:
        unique_together = ("event", "user")

    def save(self, *args, **kwargs):
        if self.event.requires_attendance:
            start = self.event.attendance_start_time
            end = self.event.attendance_end_time
            late = self.event.late_after_minutes

            if self.check_in_time <= start:
                self.status = "on_time"
            elif late and self.check_in_time <= (
                start + timezone.timedelta(minutes=late)
            ):
                self.status = "late"
            elif self.check_in_time > end:
                self.status = "absent"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user} - {self.get_status_display()} for {self.event.title}"
