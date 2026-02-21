import logging
import pandas as pd
from django.db import transaction, DatabaseError, IntegrityError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from account.serializers import UserSerializer
from .models import AdminAction, TemporaryPassword, Card, CardSNCounter
from utils.is_authenticated import is_authenticated_cookie
from utils.jwt_heapers import JWTAuthenticationFromCookie
from utils.permissions import RolePermissionFactory, CsrfExemptMixin
from utils.random_password import generate_password
from collections import Counter
from django.contrib.auth.hashers import make_password
from django.contrib.auth import get_user_model
from datetime import datetime
from django.utils import timezone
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


log = logging.getLogger(__name__)
User = get_user_model()


class StudentCreateView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        admin = getattr(request, "user", None)

        data = request.data.copy()
        data["role"] = "student"
        serializer = UserSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        student_id_list = [student.id]
        with transaction.atomic():
            student = serializer.save()
            AdminAction.objects.create(
                admin=admin,
                action_type="create_student",
                target_model="User",
                target_id=student_id_list,
                description=f"Added student {student.email}",
                changed_data={"previous": None, "now": {"is_deleted": False}},
                is_undoable=False,
            )
            transaction.on_commit(lambda: None)
        return Response(
            {
                "detail": "Could not create student. Try again later.",
                "student": UserSerializer(student),
            },
            status=status.HTTP_201_CREATED,
        )


class StudentBulkCreateView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"]), CsrfExemptMixin]

    def post(self, request):
        admin_user = getattr(request, "user", None)
        tenant = getattr(admin_user, "tenant", None)
        if not tenant:
            return Response(
                {"detail": "Tenant not found for current user."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        excel_file = request.FILES.get("file")
        if not excel_file:
            return Response(
                {"detail": "No Excel file uploaded"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            dataframe = pd.read_excel(excel_file, engine="openpyxl").fillna("")
        except Exception as exc:
            return Response(
                {"detail": f"Failed to read Excel file: {str(exc)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        rows = dataframe.to_dict(orient="records")
        if not rows:
            return Response(
                {"detail": "Excel file is empty"}, status=status.HTTP_400_BAD_REQUEST
            )

        excel_emails = [str(row.get("email", "")).strip().lower() for row in rows]
        duplicate_emails_in_excel = [
            email
            for email, count in Counter(excel_emails).items()
            if email and count > 1
        ]
        if duplicate_emails_in_excel:
            return Response(
                {
                    "detail": "Duplicate emails in Excel",
                    "emails": duplicate_emails_in_excel,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing_emails_in_db = set(
            User.objects.filter(
                email__in=[e for e in excel_emails if e], tenant=request.user.tenant
            ).values_list("email", flat=True)
        )
        if existing_emails_in_db:
            return Response(
                {
                    "detail": "Emails already exist in DB",
                    "emails": list(existing_emails_in_db),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        validation_errors = []
        validated_rows = []
        password_map = []  # list of {"email": email, "raw_password": raw_pw}
        for index, raw_row in enumerate(rows):
            row_number = index + 2
            item = raw_row.copy()
            item["role"] = "student"

            dob_value = item.get("date_of_birth")
            if isinstance(dob_value, (pd.Timestamp, datetime)):
                item["date_of_birth"] = dob_value.date()
            elif isinstance(dob_value, str) and dob_value.strip() == "":
                item["date_of_birth"] = None

            raw_password = generate_password()
            item["password"] = raw_password
            password_map.append(
                {
                    "email": str(item.get("email", "")).strip().lower(),
                    "raw_password": raw_password,
                }
            )

            serializer = UserSerializer(data=item)
            if not serializer.is_valid():
                for field_name, errors in serializer.errors.items():
                    for error_message in errors:
                        validation_errors.append(
                            {
                                "row": row_number,
                                "field": field_name,
                                "error": str(error_message),
                            }
                        )
            else:
                validated_rows.append(serializer.validated_data)

        if validation_errors:
            return Response(
                {"detail": "Validation failed", "errors": validation_errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_instances_to_create = []
        for validated in validated_rows:
            email = validated.get("email", "").strip().lower()
            raw_pw_entry = next((p for p in password_map if p["email"] == email), None)
            raw_password = (
                raw_pw_entry["raw_password"] if raw_pw_entry else generate_password()
            )
            hashed_password = make_password(raw_password)

            user_kwargs = {
                "email": email,
                "first_name": validated.get("first_name", "").strip(),
                "middle_name": validated.get("middle_name", "").strip(),
                "last_name": validated.get("last_name", "").strip(),
                "role": validated.get("role", "student"),
                "tenant": tenant,
                "is_active": validated.get("is_active", True),
                "is_staff": validated.get("is_staff", False),
                "is_email_verified": validated.get("is_email_verified", False),
                "phone": validated.get("phone") or None,
                "gender": validated.get("gender") or None,
                "date_of_birth": validated.get("date_of_birth"),
                "two_fa_enabled": validated.get("two_fa_enabled", False),
                "is_restricted": validated.get("is_restricted", False),
                "password": hashed_password,
                "is_restricted": True,
            }
            user_instances_to_create.append(User(**user_kwargs))

        with transaction.atomic():
            created_users = User.objects.bulk_create(
                user_instances_to_create, return_defaults=True
            )
            created_users_map = {
                user.email.strip().lower(): user for user in created_users
            }

            users_id_list = [u.id for u in created_users]

            temporary_password_objects = []
            for entry in password_map:
                user_obj = created_users_map.get(entry["email"])
                if user_obj:
                    temporary_password_objects.append(
                        TemporaryPassword(user=user_obj, password=entry["raw_password"])
                    )

            TemporaryPassword.objects.bulk_create(temporary_password_objects)

            AdminAction.objects.create(
                admin=admin_user,
                action_type="create_bulk_student",
                target_model="User",
                target_id=users_id_list,
                description=f"Bulk created {len(created_users)} students",
                changed_data={"previous": None, "now": {"is_deleted": False}},
            )

        students_serialized = UserSerializer(created_users, many=True).data
        temporary_passwords_response = [
            {"email": tp["email"], "password": tp["raw_password"]}
            for tp in password_map
            if tp["email"] in created_users_map
        ]

        return Response(
            {
                "detail": "Students created",
                "students": students_serialized,
                "temporary_passwords": temporary_passwords_response,
            },
            status=status.HTTP_201_CREATED,
        )


class DashboardView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]

    def get(self, request):
        return Response(
            {
                "first_name": request.user.first_name,
                "is_authenticated": request.user.is_authenticated,
                "tenant": request.user.tenant.schema_name,
                "students": UserSerializer(
                    User.objects.filter(tenant=request.user.tenant, is_deleted=False),
                    many=True,
                ).data,
            }
        )


class CreateUserCardView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [RolePermissionFactory(["admin", "staff"])]

    def post(self, request):

        today = timezone.localdate()

        setting = Setting.objects.first()
        if not setting:
            return Response({"detail": "School setting doesn't exist"}, status=400)

        if not setting.expired_day:
            return Response({"detail": "Expired day is not set."}, status=400)

        if request.query_params.get("type") == "single":

            try:
                user = User.objects.filter(
                    id=request.data.get("user_id"), tenant=request.user.tenant
                ).first()
            except Exception as e:
                return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

            if not user:
                return Response(
                    {"detail": "Invalid user id."}, status=status.HTTP_400_BAD_REQUEST
                )

            user_card = Card.objects.filter(
                user=user, is_deleted=False, expired_day__gte=today
            )

            if user_card:
                return Response(
                    {"detail": "User already have a valid id card."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with transaction.atomic():

                card = Card.objects.create(
                    user=user,
                    sn=CardSNCounter.next_sn(),
                    expired_day=setting.expired_day,
                )

                card_id_list = [card.id]

                AdminAction.objects.create(
                    action_type="create_card",
                    admin=request.user,
                    target_model="Card",
                    target_id=card_id_list,
                    description="User card is created.",
                    changed_data={"previous": None, "now": {"is_deleted": False}},
                    is_undoable=True,
                )

            return Response(
                {"detail": "User card created successfully."}, status=status.HTTP_200_OK
            )

        elif request.query_params.get("type") == "role":

            role = request.data.get("role")
            if role not in [
                "student",
                "staff",
                "admin",
                "teacher",
                "librarian",
            ]:
                return Response(
                    {"detail": "Valid role is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            users = User.objects.filter(
                role=role, is_deleted=False, tenant=request.user.tenant
            )

            # getting all the valid cards which is 'is_deleted' = False and the users from above
            users_with_valid_cards = Card.objects.filter(
                user__in=users,
                is_deleted=False,
                expired_day__gte=today,
            )

            users_without_valid_cards = User.objects.filter(
                role=role, tenant=request.user.tenant, is_deleted=False
            ).exclude(
                card_set__expired_day__gte=today,
                card_set__is_deleted=False,
            )
            if len(users_without_valid_cards) == 0:
                return Response(
                    {"detail": f"All {role} have a valid ID card."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            new_cards = []
            for user in users_without_valid_cards:
                sn = CardSNCounter.next_sn()
                new_cards.append(Card(sn=sn, user=user))

            with transaction.atomic():
                bulk_cards = Card.objects.bulk_create(new_cards, return_defaults=True)

                card_ids = [card.id for card in bulk_cards if card.id]
                AdminAction.objects.create(
                    action_type="create_bulk_card",
                    admin=request.user,
                    target_model="Card",
                    target_id=card_ids,
                    description=f"Bulk {role} cards are created.",
                    changed_data={"previous": None, "now": {"is_deleted": False}},
                    is_undoable=True,
                )
            return Response(
                {
                    "detail": f"{role.title()} ID cards are successfully created.",
                    "users_with_new_cards": UserSerializer(
                        users_without_valid_cards, many=True
                    ).data,
                    "users_with_old_cards": UserSerializer(
                        users_with_valid_cards, many=True
                    ).data,
                },
                status=status.HTTP_200_OK,
            )

        elif request.query_params.get("type") == "bulk":
            data = request.data
            users_id = data.get("users_id", [])

            # quering all the users passed by the frontend
            users = User.objects.filter(
                id__in=users_id, tenant=request.user.tenant, is_deleted=False
            )

            # getting all the valid cards which is 'is_deleted' = False and the users from above
            users_with_valid_cards = Card.objects.filter(
                user__in=users,
                is_deleted=False,
                expired_day__gte=today,
            )

            # getting all the cards
            all_cards = Card.objects.all()

            # getting all the non-valid cards which is 'is_deleted' = True and the users from above
            users_without_valid_cards = User.objects.filter(
                id__in=users_id, tenant=request.user.tenant
            ).exclude(card_set__expired_day__gte=today, is_deleted=False)
            if len(users_without_valid_cards) == 0:
                return Response(
                    {"detail": "All users have a valid ID card."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            new_cards = []
            for user in users_without_valid_cards:
                sn = CardSNCounter.next_sn()
                new_cards.append(Card(sn=sn, user=user))

            with transaction.atomic():
                bulk_cards = Card.objects.bulk_create(new_cards, return_defaults=True)

                card_ids = [card.id for card in bulk_cards if card.id]
                AdminAction.objects.create(
                    action_type="create_bulk_card",
                    admin=request.user,
                    target_model="Card",
                    target_id=card_ids,
                    description="Bulk User cards are created.",
                    changed_data={"previous": None, "now": {"is_deleted": False}},
                    is_undoable=True,
                )
            return Response(
                {
                    "detail": "User ID cards are successfully created.",
                    "users_with_new_cards": UserSerializer(
                        users_without_valid_cards, many=True
                    ).data,
                    "users_with_old_cards": UserSerializer(
                        users_with_valid_cards, many=True
                    ).data,
                },
                status=status.HTTP_200_OK,
            )

        elif request.query_params.get("type") == "all":

            # quering all the users
            users = User.objects.filter(is_deleted=False, tenant=request.user.tenant)

            # getting all the valid cards which is 'is_deleted' = False and the users from above
            users_with_valid_cards = User.objects.filter(
                is_deleted=False,
                card_set__expired_day__gte=today,
                tenant=request.user.tenant,
            )

            # getting all the non-valid cards which is 'is_deleted' = True and the users from above
            users_without_valid_cards = User.objects.filter(
                tenant=request.user.tenant
            ).exclude(card_set__expired_day__gte=today, card_set__is_deleted=False)
            if len(users_without_valid_cards) == 0:
                return Response(
                    {"detail": "All users have a valid ID card."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            new_cards = []
            for user in users_without_valid_cards:
                sn = CardSNCounter.next_sn()
                new_cards.append(
                    Card(
                        sn=sn,
                        user=user,
                        expired_day=expired_day,
                    )
                )

            with transaction.atomic():
                bulk_cards = Card.objects.bulk_create(new_cards, return_defaults=True)

                card_ids = [card.id for card in bulk_cards if card.id]
                AdminAction.objects.create(
                    action_type="create_bulk_card",
                    admin=request.user,
                    target_model="Card",
                    target_id=card_ids,
                    description="Bulk User cards are created.",
                    changed_data={"previous": None, "now": {"is_deleted": False}},
                    is_undoable=True,
                )
            return Response(
                {
                    "detail": "User ID cards are successfully created.",
                    "users_with_new_cards": UserSerializer(
                        users_without_valid_cards, many=True
                    ).data,
                    "users_with_old_cards": UserSerializer(
                        users_with_valid_cards, many=True
                    ).data,
                },
                status=status.HTTP_200_OK,
            )

        else:
            return Response(
                {"detail": "'type' query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )


class GetCardView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated]

    def get(self, request):

        today = timezone.localdate()

        user = None
        tenant = request.user.tenant

        if request.query_params.get("user_id") != "":
            queried_user_id = request.query_params.get("user_id")
            queried_user = User.objects.filter(
                id=queried_user_id, tenant=request.user.tenant, is_deleted=False
            ).first()
            if not queried_user:
                return Response(
                    {"detail": "User doesn't exist."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user = queried_user

        else:
            user = request.user
        # print(user.full_name)
        # return Response({"detail": "test"})
        tenant = user.tenant
        if tenant != user.tenant:
            return Response(
                {"detail": "Invalid user id."}, status=status.HTTP_403_FORBIDDEN
            )

        if not tenant:
            return Response(
                {"detail": "Invalid school tenant."}, status=status.HTTP_400_BAD_REQUEST
            )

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
            role=user.role.title(),
        )

        qr_data = {
            "sn": user_card.sn,
            "user_id": user.id,
        }

        signed_data = signing.dumps(qr_data)

        qr_src = generate_qr_data_uri(signed_data)

        back_html = BACK_CARD_TEMPLATE.format(
            full_name=user.full_name,
            user_id=user.id,
            user_dob=user.date_of_birth,
            user_gender=user.gender,
            qr_code=qr_src,
            user_profile_url=user_profile,
            user_address="random address",
            doe="Random data.",
            sn=user_card.sn,
            role=user.role,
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
