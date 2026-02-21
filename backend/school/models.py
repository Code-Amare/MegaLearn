from django.db import models
from datetime import timedelta
from django.utils import timezone


class Theme(models.Model):

    # Light mode
    purple_light = models.CharField(max_length=7, default="#BFA0E0")
    purple = models.CharField(max_length=7, default="#7851A9")
    purple_dark = models.CharField(max_length=7, default="#4B2A73")
    accent_light = models.CharField(max_length=7, default="#6FE3D3")
    accent = models.CharField(max_length=7, default="#20C997")
    accent_dark = models.CharField(max_length=7, default="#168F71")

    # Dark mode
    d_purple_light = models.CharField(max_length=7, default="#A078C9")
    d_purple = models.CharField(max_length=7, default="#3F1F63")
    d_purple_dark = models.CharField(max_length=7, default="#2C1746")
    d_accent_light = models.CharField(max_length=7, default="#3FC1AD")
    d_accent = models.CharField(max_length=7, default="#12755F")
    d_accent_dark = models.CharField(max_length=7, default="#0D4B3F")

    # Background / surface / text
    background = models.CharField(max_length=7, default="#FFFFFF")
    surface = models.CharField(max_length=7, default="#F5F5F5")
    text_primary = models.CharField(max_length=7, default="#000000")
    text_secondary = models.CharField(max_length=7, default="#555555")

    d_background = models.CharField(max_length=7, default="#121212")
    d_surface = models.CharField(max_length=7, default="#1E1E1E")
    d_text_primary = models.CharField(max_length=7, default="#E0E0E0")
    d_text_secondary = models.CharField(max_length=7, default="#AAAAAA")

    def __str__(self):
        return f"{self.school.name} Theme"


def default_expired_day():
    return timezone.now().date() + timedelta(days=4 * 365)


class Setting(models.Model):
    logo = models.ImageField(upload_to="logo", null=True, blank=True)
    card_logo = models.ImageField(upload_to="logo", null=True, blank=True)
    is_2fa_required = models.BooleanField(default=True)
    expired_day = models.DateField(default=default_expired_day)

    def __str__(self):
        return "setting"
