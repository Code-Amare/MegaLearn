# classes/models.py
from django.db import models


class Class(models.Model):
    name = models.CharField(max_length=50, unique=True)
    section = models.CharField(
        max_length=10, blank=True, null=True
    )  # optional: like A, B, C
    grade = models.PositiveSmallIntegerField()  # e.g., 1, 2, 10, 12
    is_active = models.BooleanField(default=True)  # soft delete / active flag
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Class"
        verbose_name_plural = "Classes"
        ordering = ["grade", "name", "section"]

    def __str__(self):
        if self.section:
            return f"{self.grade} {self.name} - {self.section}"
        return f"{self.grade} {self.name}"
