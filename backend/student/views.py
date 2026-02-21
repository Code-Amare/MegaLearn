from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from utils.permissions import (
    CsrfExemptMixin,
    RolePermissionFactory,
    IsNotRestricted,
)
from account.serializers import UserSerializer
from utils.jwt_heapers import JWTAuthenticationFromCookie


class StudentDashboardView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [
        IsNotRestricted,
        RolePermissionFactory(["student"]),
    ]

    def get(self, request):

        student = request.user

        serialized_data = UserSerializer(student).data
        dashboard = {}
        if student.is_restricted:
            dashboard["dashboard"] = {"detial": "You are restricted to use this site."}

        return Response(
            {"student": serialized_data, "dashboard": dashboard},
            status=status.HTTP_200_OK,
        )

