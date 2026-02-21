from django.urls import path
from .views import AttendanceTypeView


urlpatterns = [
    path("type/", AttendanceTypeView.as_view()),
]
