from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from account.models import School
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from utils.jwt_heapers import JWTAuthenticationFromCookie
from utils.permissions import CsrfExemptMixin
from rest_framework.permissions import IsAuthenticated
from utils.qr_code import generate_qr_data_uri
from utils.card import BACK_CARD_TEMPLATE, FRONT_CARD_TEMPLATE
from weasyprint import HTML
from django.core import signing
from django.http import HttpResponse
from django.conf import settings
from school.models import Setting
import os
import base64
from admins.models import Card, CardSNCounter
from django.utils import timezone


class EventTypeView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def get(self, request):
        event_types = EventType.objects.all()
        if not event_types:
            return Response({"status": False, "message": "No event type found."})

        return Response(
            {"status": True, "event_types": event_types.values("id", "event_types")}
        )

    def post(self, request):
        event_types = request.data.get("event", [])  # get list of event type names
        if not event_types:
            return Response({"status": False, "message": "No event types provided."})

        event_types_list = [EventType(event_type=et) for et in event_types]
        EventType.objects.bulk_create(event_types_list)

        return Response(
            {"status": True, "message": "Event types created successfully."}
        )


class LoginView(APIView):
    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            return Response(
                {"detail": "Email and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request, email=email, password=password)

        if user is None or not user.is_superuser:
            return Response(
                {"detail": "Invalid credentials or not a superadmin."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        response = Response({"detail": "Login successful."}, status=status.HTTP_200_OK)

        # Set HttpOnly cookies
        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            secure=True,  # set False for local development if not using HTTPS
            samesite="Lax",
            max_age=60 * 15,  # 15 minutes
        )
        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            secure=True,
            samesite="Lax",
            max_age=60 * 60 * 24 * 7,  # 7 days
        )

        return response


today = timezone.now().date()


class GetCardView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user
        tenant = user.tenant

        user_card = Card.objects.filter(
            user=user, is_deleted=False, expired_day__gte=today
        )

        if not user_card.exists():
            return Response(
                {"detail": "User doesn't have a card."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user_card.count() > 1:
            return Response(
                {"detail": "User have duplicate valid cards."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_card = user_card.first()
        if not user_card:
            return Response(
                {"detail": "User don't have a valid cards."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        setting = Setting.objects.filter(id=1).first()

        if not setting:
            return Response(
                {"detail": "School setting doesn't exist"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not setting.card_logo:
            return Response(
                {"detail": "Card logo is not set."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # user profile image path
        user_profile_path = os.path.join(settings.MEDIA_ROOT, user.profile_image.name)

        # school logo path
        logo_path = os.path.join(settings.MEDIA_ROOT, setting.card_logo.name)

        with open(user_profile_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        user_profile = f"data:image/png;base64,{b64}"

        with open(logo_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        logo_img = f"data:image/png;base64,{b64}"

        front_html = FRONT_CARD_TEMPLATE.format(
            school_name=user.tenant.name,
            school_logo_src=logo_img,
            school_motto="Always more, always better for our God & Country.",
            role=user.role,
        )

        qr_data = {
            "sn": user_card.sn,
            "user_id": user.id,
        }

        signed_data = signing.dumps(qr_data)

        qr_src = generate_qr_data_uri(signed_data)

        back_html = BACK_CARD_TEMPLATE.format(
            user_name=user.full_name,
            user_id=user.id,
            user_dob=user.date_of_birth,
            user_gender=user.gender,
            qr_code=qr_src,
            user_profile_url=user_profile,
            user_address="random place",
            doe="Random data.",
            sn=user_card.sn,
        )

        if request.query_params.get("type") == "html":
            return Response(
                {
                    "detail": "successfully get the user card.",
                    "front": front_html,
                    "back": back_html,
                },
                status=status.HTTP_200_OK,
            )

        front_doc = HTML(string=front_html, base_url=".").render()
        back_doc = HTML(string=back_html, base_url=".").render()

        # Merge pages: extend front_doc pages with back_doc pages
        front_doc.pages.extend(back_doc.pages)

        # Write a single PDF (front_doc now contains both pages)
        pdf_file = front_doc.write_pdf()

        # Return PDF as a response
        response = HttpResponse(pdf_file, content_type="application/pdf")
        response["Content-Disposition"] = f"inline; filename={user.full_name}_card.pdf"
        return response
