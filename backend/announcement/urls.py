from django.urls import path
from .views import (
    AnnouncementListAPIView,
    AnnouncementCreateAPIView,
    AnnouncementRetrieveAPIView,
    AnnouncementUpdateAPIView,
    AnnouncementDeleteAPIView,
    AnnouncementBulkCreateAPIView,
    AnnouncementBulkUpdateAPIView,
    AnnouncementBulkDeleteAPIView,
    AnnouncementArchiveAPIView,
    AnnouncementUnarchiveAPIView,
    AnnouncementBulkArchiveAPIView,
    AnnouncementBulkUnarchiveAPIView,
)

urlpatterns = [
    path("", AnnouncementListAPIView.as_view(), name="announcement-list"),
    path("create/", AnnouncementCreateAPIView.as_view(), name="announcement-create"),

    path("bulk/create/", AnnouncementBulkCreateAPIView.as_view(), name="announcement-bulk-create"),
    path("bulk/update/", AnnouncementBulkUpdateAPIView.as_view(), name="announcement-bulk-update"),
    path("bulk/delete/", AnnouncementBulkDeleteAPIView.as_view(), name="announcement-bulk-delete"),
    path("bulk/archive/", AnnouncementBulkArchiveAPIView.as_view(), name="announcement-bulk-archive"),
    path("bulk/unarchive/", AnnouncementBulkUnarchiveAPIView.as_view(), name="announcement-bulk-unarchive"),

    path("<int:pk>/", AnnouncementRetrieveAPIView.as_view(), name="announcement-detail"),
    path("<int:pk>/edit/", AnnouncementUpdateAPIView.as_view(), name="announcement-update"),
    path("<int:pk>/delete/", AnnouncementDeleteAPIView.as_view(), name="announcement-delete"),
    path("<int:pk>/archive/", AnnouncementArchiveAPIView.as_view(), name="announcement-archive"),
    path("<int:pk>/unarchive/", AnnouncementUnarchiveAPIView.as_view(), name="announcement-unarchive"),
]
