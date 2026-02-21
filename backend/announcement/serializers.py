from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from .models import Announcement
from account.models import User
from classroom.models import Class  # adjust import according to your app structure


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"
        read_only_fields = [
            "author",
            "created_at",
            "updated_at",
            "is_archived",
            "is_deleted",
        ]

    def validate(self, attrs):
        visibility = attrs.get("visibility")
        target_classes = attrs.get("target_classes")
        target_users = attrs.get("target_users")

        if visibility == "custom":
            if not target_classes and not target_users:
                raise ValidationError(
                    "Custom visibility requires at least one target class or user."
                )
        else:
            # Clear targets if visibility is not custom
            attrs["target_classes"] = []
            attrs["target_users"] = []
        return attrs
