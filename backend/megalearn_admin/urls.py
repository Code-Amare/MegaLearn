from django.urls import path
from .views import (
    TenantAPIView,
    LoginSuperAdminView,
    LogoutSuperAdminView,
    SchoolView,
    PlanView,
    PlanDetailView,
)

urlpatterns = [
    path("", TenantAPIView.as_view(), name="tenant"),
    path("login/", LoginSuperAdminView.as_view(), name="superadmin_login"),
    path("logout/", LogoutSuperAdminView.as_view(), name="superadmin_logout"),
    path("schools/", SchoolView.as_view(), name="school_list_create"),
    path("schools/<int:school_id>/", SchoolView.as_view(), name="school_detail"),
    path("plan/", PlanView.as_view(), name="plan_list_create"),
    path("plan/<int:plan_id>/", PlanDetailView.as_view(), name="plan_detail"),
]
