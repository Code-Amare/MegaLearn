from django.urls import path
from .views import (
    StudentBulkCreateView,
    StudentCreateView,
    DashboardView,
    GetCardView,
    CreateUserCardView,
)

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("add/", StudentCreateView.as_view(), name="student-add"),
    path("bulk/add/", StudentBulkCreateView.as_view(), name="student-bulk-add"),
    path("card/", GetCardView.as_view(), name="get_card"),
    path("create/card/", CreateUserCardView.as_view(), name="get_card"),
]
