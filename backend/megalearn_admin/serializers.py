from rest_framework import serializers
from account.models import User, School
from megalearn_admin.models import Plan


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name"]


class SchoolSerializer(serializers.ModelSerializer):
    class Meta:
        model = School
        fields = ["id", "name", "schema_name", "owner"]


class PlanSerializer(serializers.ModelSerializer):
    plan = serializers.CharField()

    class Meta:
        model = Plan
        fields = "__all__"

    def validate_plan(self, value):
        if value not in ["basic", "standard", "premium"]:
            raise serializers.ValidationError(
                ["Plan must be: basic, standard, or premium"]
            )
        return value
