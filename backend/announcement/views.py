from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Announcement, AnnouncementRead
from .serializers import AnnouncementSerializer
from utils.jwt_heapers import JWTAuthenticationFromCookie
from utils.permissions import CsrfExemptMixin, RolePermissionFactory
from utils.is_authenticated import is_authenticated_cookie
from django.db import transaction
from django.utils import timezone
from utils.push_notification import send_notification


class AnnouncementCreateAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        is_authenticated, user = is_authenticated_cookie(request)
        serializer = AnnouncementSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        ann = serializer.save(author=request.user)
        if "target_classes" in request.data:
            ann.target_classes.set(request.data.get("target_classes") or [])
        if "target_users" in request.data:
            ann.target_users.set(request.data.get("target_users") or [])
        # send_notification(user.id, ann, AnnouncementSerializer)
        send_notification(10, ann, AnnouncementSerializer)
        return Response(
            AnnouncementSerializer(ann).data, status=status.HTTP_201_CREATED
        )


class AnnouncementRetrieveAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [
        RolePermissionFactory(["admin", "staff", "teacher", "student", "parent"]),
        CsrfExemptMixin,
    ]

    def get(self, request, pk):
        try:
            ann = Announcement.objects.get(pk=pk, is_deleted=False, is_archived=False)
        except Announcement.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        AnnouncementRead.objects.get_or_create(announcement=ann, user=request.user)
        return Response(AnnouncementSerializer(ann).data)


class AnnouncementListAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [
        RolePermissionFactory(["admin", "staff", "teacher", "student", "parent"]),
        CsrfExemptMixin,
    ]

    def get(self, request):
        archived = str(request.query_params.get("archived", "false")).lower() in (
            "1",
            "true",
            "yes",
        )
        qs = Announcement.objects.filter(is_deleted=False, is_archived=archived)
        data = AnnouncementSerializer(qs, many=True).data
        for ann in qs:
            AnnouncementRead.objects.get_or_create(announcement=ann, user=request.user)
        return Response(data)


class AnnouncementUpdateAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def patch(self, request, pk):
        try:
            ann = Announcement.objects.get(pk=pk, is_deleted=False, is_archived=False)
        except Announcement.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AnnouncementSerializer(ann, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(author=request.user)
        if "target_classes" in request.data:
            ann.target_classes.set(request.data.get("target_classes") or [])
        if "target_users" in request.data:
            ann.target_users.set(request.data.get("target_users") or [])
        return Response(AnnouncementSerializer(ann).data)


class AnnouncementDeleteAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def delete(self, request, pk):
        try:
            ann = Announcement.objects.get(pk=pk)
        except Announcement.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        if ann.is_deleted:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        ann.is_deleted = True
        ann.save()
        return Response({"detail": "Deleted."}, status=status.HTTP_200_OK)


class AnnouncementBulkCreateAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        items = request.data
        if not isinstance(items, list) or not items:
            return Response(
                {"detail": "Send non-empty list."}, status=status.HTTP_400_BAD_REQUEST
            )

        created, failed = [], {}
        with transaction.atomic():
            for idx, item in enumerate(items):
                serializer = AnnouncementSerializer(data=item)
                if not serializer.is_valid():
                    failed[idx] = serializer.errors
                    continue
                ann = serializer.save(author=request.user)
                if "target_classes" in item:
                    ann.target_classes.set(item.get("target_classes") or [])
                if "target_users" in item:
                    ann.target_users.set(item.get("target_users") or [])
                created.append(ann.id)

        status_code = (
            status.HTTP_201_CREATED if created else status.HTTP_400_BAD_REQUEST
        )
        return Response({"created": created, "failed": failed}, status=status_code)


class AnnouncementBulkUpdateAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def patch(self, request):
        ids = request.data.get("ids") or []
        data = request.data.get("data") or {}
        if not isinstance(ids, (list, tuple)) or not data:
            return Response(
                {"detail": "Provide 'ids' and 'data'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        qs = Announcement.objects.filter(id__in=ids, is_deleted=False)
        updated, failed = [], {}
        with transaction.atomic():
            for ann in qs.select_for_update():
                serializer = AnnouncementSerializer(ann, data=data, partial=True)
                try:
                    serializer.is_valid(raise_exception=True)
                    serializer.save(author=request.user)
                    updated.append(ann.id)
                except Exception as e:
                    failed[ann.id] = str(e)
        return Response({"updated": updated, "failed": failed})


class AnnouncementBulkDeleteAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        ids = request.data.get("ids") or []
        if not isinstance(ids, (list, tuple)) or not ids:
            return Response(
                {"detail": "Provide 'ids' list."}, status=status.HTTP_400_BAD_REQUEST
            )
        qs = Announcement.objects.filter(id__in=ids, is_deleted=False)
        found = list(qs.values_list("id", flat=True))
        if not found:
            return Response(
                {"detail": "No matching announcements."},
                status=status.HTTP_404_NOT_FOUND,
            )
        qs.update(is_deleted=True)
        not_found = [i for i in ids if i not in found]
        return Response({"deleted": found, "not_found": not_found})


class AnnouncementArchiveAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request, pk):
        try:
            ann = Announcement.objects.get(pk=pk, is_deleted=False)
        except Announcement.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        ann.is_archived = True
        ann.save()
        return Response({"detail": "Archived."})


class AnnouncementUnarchiveAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request, pk):
        try:
            ann = Announcement.objects.get(pk=pk, is_deleted=False)
        except Announcement.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        ann.is_archived = False
        ann.save()
        return Response({"detail": "Unarchived."})


class AnnouncementBulkArchiveAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        ids = request.data.get("ids") or []
        if not isinstance(ids, (list, tuple)) or not ids:
            return Response(
                {"detail": "Provide 'ids' list."}, status=status.HTTP_400_BAD_REQUEST
            )
        qs = Announcement.objects.filter(id__in=ids, is_deleted=False)
        found = list(qs.values_list("id", flat=True))
        if not found:
            return Response(
                {"detail": "No matching announcements."},
                status=status.HTTP_404_NOT_FOUND,
            )
        qs.update(is_archived=True)
        not_found = [i for i in ids if i not in found]
        return Response({"archived": found, "not_found": not_found})


class AnnouncementBulkUnarchiveAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        ids = request.data.get("ids") or []
        if not isinstance(ids, (list, tuple)) or not ids:
            return Response(
                {"detail": "Provide 'ids' list."}, status=status.HTTP_400_BAD_REQUEST
            )
        qs = Announcement.objects.filter(id__in=ids, is_deleted=False)
        found = list(qs.values_list("id", flat=True))
        if not found:
            return Response(
                {"detail": "No matching announcements."},
                status=status.HTTP_404_NOT_FOUND,
            )
        qs.update(is_archived=False)
        not_found = [i for i in ids if i not in found]
        return Response({"unarchived": found, "not_found": not_found})
