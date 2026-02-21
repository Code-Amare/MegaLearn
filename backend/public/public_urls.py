from django.contrib import admin
from django.urls import path, include
from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("superadmin/", include("megalearn_admin.urls"), name="megalearn_admin_app"),
    path("api/account/", include("account.public_urls")),
]
