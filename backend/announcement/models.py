from django.db import models
from django.conf import settings
from classroom.models import Class
from django.utils import timezone


class Announcement(models.Model):
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    VISIBILITY_CHOICES = [
        ("all", "All Users"),
        ("students", "Students Only"),
        ("teachers", "Teachers Only"),
        ("staff", "Staff Only"),
        ("custom", "Custom Group/Class"),
    ]

    title = models.CharField(max_length=255)
    content = models.TextField()
    priority = models.CharField(
        max_length=10, choices=PRIORITY_CHOICES, default="normal"
    )
    visibility = models.CharField(
        max_length=20, choices=VISIBILITY_CHOICES, default="all"
    )

    # If custom → link to classes, groups, etc.
    target_classes = models.ManyToManyField(Class, blank=True)
    target_users = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True)

    attachments = models.FileField(upload_to="announcements/", blank=True, null=True)

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="announcements_made",
    )

    is_archived = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField(blank=True, null=True)

    def is_expired(self):
        return self.expires_at is not None and timezone.now() > self.expires_at

    def __str__(self):
        return f"{self.title} ({self.priority})"


class AnnouncementRead(models.Model):
    announcement = models.ForeignKey(
        Announcement, on_delete=models.SET_NULL, null=True, related_name="reads"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("announcement", "user")

    def __str__(self):
        announcement_title = self.announcement.title if self.announcement else "Deleted"
        user_name = str(self.user) if self.user else "Deleted User"
        return f"{user_name} read {announcement_title}"
