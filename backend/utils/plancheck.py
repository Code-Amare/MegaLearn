from rest_framework.permissions import BasePermission


class PlanCheckClass(BasePermission):
    def __init__(self, plan_list):
        self.plan_lsit = plan_list

    def has_permission(self, request, view):
        if request.plan in self.plan_lsit:
            return True
        return False
