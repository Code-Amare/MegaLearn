from django.urls import path, include
from .views import (
    SendVerificationEmailView,
    LoginViaEmailView,
    LoginView,
    LogoutView,
    TwoFactorAuthentication,
    VerifyTwoFactorAuthentication,
    RefreshTokenView,
)
from django.conf.urls.static import static
from django.conf import settings

urlpatterns = [
    path("api/account/send-verification-email/", SendVerificationEmailView.as_view()),
    path("api/account/logout/", LogoutView.as_view()),
    path("api/account/login/", LoginView.as_view()),
    path("api/account/login-email/", LoginViaEmailView.as_view()),
    path("api/account/two-factor-authentication/", TwoFactorAuthentication.as_view()),
    path(
        "api/account/two-factor-verification/", VerifyTwoFactorAuthentication.as_view()
    ),
    path("api/account/token/refresh/", RefreshTokenView.as_view()),
    path("api/announcement/", include("announcement.urls")),
    path("api/school/", include("school.urls")),
    path("api/attendance/", include("attendance.urls")),
    path("api/student/", include("student.urls")),
    path("api/admin/", include("admins.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
