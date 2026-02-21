from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .tasks import repeat_task, say_later
from datetime import timedelta
from django.utils import timezone
from .models import AttendanceRecord, AttendanceType
from .serializers import AttendanceRecordSerializer, AttendanceTypeSerializer
from .tasks import finalize_attendance
from django.core import signing
from admins.models import Card
from django.contrib.auth import get_user_model
from django.db import transaction


User = get_user_model()


class AttendanceTypeView(APIView):
    def get(self, request):
        attendance_type = AttendanceType.objects.all()
        if not attendance_type:
            return Response(
                {"detail": "No attendance types found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AttendanceTypeSerializer(attendance_type, many=True)

        return Response(
            {"attendance": serializer.data},
            status=status.HTTP_200_OK,
        )

    def post(self, request):

        serializer = AttendanceTypeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    "detail": "Attendance type created successfully.",
                    "attendance": serializer.data,
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(
            {
                "detail": "Invalid input, please check all required fields.",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class AttendanceRecoredView(APIView):
    def post(self, request, type_id):
        try:
            attendance_type = AttendanceType.objects.get(id=type_id)
        except AttendanceType.DoesNotExist:
            return Response(
                {"detail": "Invalid attendance type id."},
                status=status.HTTP_404_NOT_FOUND,
            )

        qr_code = request.query_params.get("qr_code")

        if not qr_code:
            return Response(
                {"detail": "The 'qr_code' query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            qr_decode = signing.loads(qr_code)
        except signing.BadSignature:
            return Response(
                {"detail": "The QR code is invalid or has been tampered with."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            card = Card.objects.get(sn=qr_decode.sn)
        except Card.DoesNotExist:
            return Response(
                {"detail": "No card found matching the provided QR code."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if card.is_deleted:
            return Response(
                {"detail": "This card has been deactivated and cannot be used."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if card.is_expired():
            return Response(
                {"detail": "This card has expired and is no longer valid."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            user = User.objects.get(
                id=qr_decode.user_id, tenant=request.user.tenant, is_deleted=False
            )
        except User.DoesNotExist:
            return Response(
                {"detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        
        with transaction:
            att_recored = AttendanceRecord.objects.create(
                
            )
