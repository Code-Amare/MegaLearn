from django.urls import path
from django.contrib import admin
from .views import (
    CompleteRegistrationView,
    SendVerificationEmailView,
    CreateAccountView,
    LoginViaEmailView,
    LoginView,
    LogoutView,
    RefreshTokenView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("send-verification-email/", SendVerificationEmailView.as_view()),
    path("token/refresh/", RefreshTokenView.as_view()),
    path("logout/", LogoutView.as_view()),
    path("login/", LoginView.as_view()),
    path("token/refresh/", RefreshTokenView.as_view()),
    path("login-email/", LoginViaEmailView.as_view()),
    path("create/", CreateAccountView.as_view()),
    path("complete-registration/", CompleteRegistrationView.as_view()),
]
