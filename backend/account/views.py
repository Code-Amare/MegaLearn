from utils.jwt_heapers import JWTAuthenticationFromCookie
from utils.permissions import CsrfExemptMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.exceptions import TokenError
import requests
from decimal import Decimal
from django.db import transaction as db_transaction, IntegrityError
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.core.mail import send_mail
from datetime import timedelta
from rest_framework_simplejwt.tokens import RefreshToken
from django.middleware.csrf import get_token
from django.contrib.auth import authenticate
from django.conf import settings
from .models import School, EmailVerification, Domain, TwoFactorVerification
from megalearn_admin.models import Transaction, Plan, PaymentRecord
from utils.constants import MEGALEARN_BANKS
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from utils.is_authenticated import is_authenticated_cookie
from django.db.models import Sum
from django.db import transaction
from django.contrib.auth import get_user_model

User = get_user_model()

TRIAL_DAYS = 14


def verify_bank_transaction(transaction_id: str, swift_code: str, timeout=10):
    bank = MEGALEARN_BANKS.get(swift_code)
    if not bank:
        return {"ok": False, "detail": "Invalid bank swift code."}
    api = bank.get("transaction_api")
    if not api:
        return {"ok": False, "detail": "No transaction API configured for this bank."}
    try:
        resp = requests.get(
            api, params={"transaction_id": transaction_id}, timeout=timeout
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return {"ok": False, "detail": str(e)}
    try:
        data = resp.json()
    except ValueError:
        return {"ok": False, "detail": "Invalid JSON from bank API."}
    if data.get("status") != "SUCCESS":
        return {"ok": False, "detail": "Transaction not successful."}
    amount_raw = data.get("amount") or "0"
    try:
        amount = Decimal(str(amount_raw))
    except Exception:
        return {"ok": False, "detail": "Invalid amount value from bank API."}
    paid_to = data.get("to_account") or ""
    account_owner = data.get("account_owner") or ""
    expected_account = bank.get("account")
    if (
        expected_account
        and paid_to
        and str(paid_to).strip() != str(expected_account).strip()
    ):
        return {"ok": False, "detail": "Payment was not made to expected account."}
    return {
        "ok": True,
        "amount": amount,
        "paid_to": paid_to,
        "account_owner": account_owner,
    }


class SendVerificationEmailView(APIView):
    def post(self, request):
        is_user_authenticated, user = is_authenticated_cookie(request)

        if is_user_authenticated:
            return Response(
                {"detail": "Already authenticated."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = request.data.get("email", "").strip()
        if not email:
            return Response({"detail": "Email is required."})

        from django.core.validators import validate_email
        from django.core.exceptions import ValidationError

        try:
            validate_email(email)
        except ValidationError:
            return Response(
                {"detail": "Invalid email."}, status=status.HTTP_400_BAD_REQUEST
            )

        ev = EmailVerification(email=email)
        ev.save()

        detail = Mail(
            from_email=settings.DEFAULT_FROM_EMAIL,
            to_emails=email,
            subject="MegaLearn Verification Code",
            html_content=f"<p>Your MegaLearn verification code is: <strong>{ev.code}</strong></p>",
        )

        try:
            sg = SendGridAPIClient(settings.EMAIL_HOST_PASSWORD)
            sg.send(detail)
        except Exception as e:
            return Response(
                {"detail": f"Failed to send email: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"detail": "Verification code sent."}, status=status.HTTP_200_OK
        )


class LoginViaEmailView(APIView):
    def post(self, request):
        email = request.data.get("email")
        code = request.data.get("code")

        is_user_authenticated, user = is_authenticated_cookie(request)

        if is_user_authenticated:
            return Response(
                {"detail": "Already authenticated."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not email:
            return Response(
                {"detail": "Email is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not User.objects.filter(email=email).exists():
            return Response(
                {"detail": "Email does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )

        email_verification = EmailVerification.objects.filter(email=email).first()
        if not email_verification:
            return Response(
                {
                    "detail": "No verification code found. Please request a new one.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if email_verification.is_expired():
            return Response(
                {
                    "detail": "Your verification code has expired. Please request a new one.",
                },
                status=status.HTTP_406_NOT_ACCEPTABLE,
            )

        if email_verification.code != code:
            return Response(
                {"detail": "Invalid verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        email_verification.delete()

        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        response = Response(
            {"detail": "Login successful."},
            status=status.HTTP_200_OK,
        )

        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            secure=False,
            samesite="Lax",
            max_age=60 * 15,
        )
        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            secure=True,
            samesite="Lax",
            max_age=60 * 60 * 24 * 7,
        )

        csrf_token = get_token(request)
        response.set_cookie(
            key="csrftoken",
            value=csrf_token,
            secure=False,
            samesite="Lax",
            max_age=60 * 60 * 24,
        )

        return response


class LoginView(APIView):

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        is_user_authenticated, user = is_authenticated_cookie(request)

        if is_user_authenticated:
            return Response(
                {"detail": "Already authenticated."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not email or not password:
            return Response(
                {"detail": "Email and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request, email=email, password=password)

        if not user:
            return Response(
                {"detail": "Invalid email or password"},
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

        csrf_token = get_token(request)
        response.set_cookie(
            key="csrftoken",
            value=csrf_token,
            secure=False,
            samesite="Lax",
            max_age=60 * 60 * 24,
        )

        return response


class RefreshTokenView(APIView):
    # authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [CsrfExemptMixin]

    def post(self, request):
        refresh_token = request.COOKIES.get("refresh_token")
        if not refresh_token:
            return Response(
                {"detail": "Refresh token missing."}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            refresh = RefreshToken(refresh_token)
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            old_refresh = RefreshToken(refresh_token)
            user_id = old_refresh["user_id"]
            user = User.objects.get(id=user_id)
        except (TokenError, KeyError, User.DoesNotExist):
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # Rotate refresh token

        new_refresh = RefreshToken.for_user(user)
        new_access = str(new_refresh.access_token)
        new_refresh_token = str(new_refresh)

        response = Response({"detail": "Token refreshed."}, status=status.HTTP_200_OK)

        # Set new cookies
        response.set_cookie(
            key="access_token",
            value=new_access,
            httponly=True,
            secure=True,
            samesite="Lax",
            max_age=60 * 15,  # 15 min
        )
        response.set_cookie(
            key="refresh_token",
            value=new_refresh_token,
            httponly=True,
            secure=True,
            samesite="Lax",
            max_age=60 * 60 * 24 * 7,  # 7 days
        )

        return response


class LogoutView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def post(self, request):
        response = Response({"detail": "Logout successful."}, status=status.HTTP_200_OK)

        # Clear cookies
        response.delete_cookie("access_token", samesite="Lax")
        response.delete_cookie("refresh_token", samesite="Lax")
        response.delete_cookie("csrftoken", samesite="Lax")

        return response


class CreateAccountView(APIView):
    def post(self, request):
        is_user_authenticated, user = is_authenticated_cookie(request)

        if is_user_authenticated:
            return Response(
                {"detail": "Already authenticated."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = (request.data.get("email") or "").strip()
        code = (request.data.get("code") or "").strip()
        if not email or not code:
            return Response(
                {"detail": "Email and code are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(email=email).exists():
            return Response(
                {"detail": "Email already taken."},
                status=status.HTTP_409_CONFLICT,
            )

        ev_qs = EmailVerification.objects.filter(email=email)
        if not ev_qs.exists():
            return Response(
                {
                    "detail": "Verification not found. Request a new code.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        ev = ev_qs.first()
        if ev.code != code:
            return Response(
                {"detail": "Invalid verification code."},
                status=status.HTTP_406_NOT_ACCEPTABLE,
            )

        ev.delete()
        user = User.objects.create(
            email=email,
            is_active=False,
            role="admin",
        )

        # --- Generate JWT tokens ---
        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "detail": "Account created. Complete registration to finish.",
            },
            status=status.HTTP_201_CREATED,
        )

        # Set cookies
        response.set_cookie(
            key="access_token",
            value=str(refresh.access_token),
            httponly=True,
            secure=False,  # set True in production with HTTPS
            samesite="Lax",
        )
        # CSRF token
        csrf_token = get_token(request)
        response.set_cookie("csrftoken", csrf_token)

        return response


class CompleteRegistrationView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def post(self, request):
        host = request.get_host()
        host = host.split(":")[0]

        data = request.data
        email = (data.get("email") or "").strip()
        first_name = (data.get("first_name") or "").strip()
        middle_name = (data.get("middle_name") or "").strip()
        last_name = (data.get("last_name") or "").strip()
        password = data.get("password").strip()
        school_name = (data.get("school_name") or "").strip()
        schema_name = (data.get("schema_name") or "").strip()
        plan_key = (data.get("plan") or "basic").strip()
        is_trial = bool(data.get("trial", False))
        transaction_id = (data.get("transaction_id") or "").strip()
        swift_code = (data.get("swift_code") or "").strip()

        if not all([email, first_name, last_name, school_name, schema_name]):
            return Response(
                {"detail": "Missing required fields."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if user.tenant is not None:
            return Response(
                {"detail": "Registration already completed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan = Plan.objects.get(plan=plan_key)

        except Plan.DoesNotExist:
            return Response(
                {"detail": "Plan doesn't exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ----- FREE TRIAL BRANCH -----
        if is_trial:
            # prevent re-using trial
            already_had_trial = (
                School.objects.filter(email=user.email, on_trial=True).exists()
                or School.objects.filter(
                    email=user.email, trial_date__isnull=False
                ).exists()
            )
            if already_had_trial:
                return Response({"detail": "Free trial already used."}, status=400)

            trial_until = timezone.now().date() + timedelta(days=TRIAL_DAYS)
            with db_transaction.atomic():
                school = School.objects.create(
                    name=school_name,
                    owner=f"{first_name} {last_name}",
                    email=user.email,
                    plan=plan_key,
                    paid_until=None,
                    on_trial=True,
                    trial_date=trial_until,
                    schema_name=schema_name,
                )

                Domain.objects.create(tenant=school, domain=f"{schema_name}.{host}")

                user.first_name = first_name
                user.middle_name = middle_name
                user.last_name = last_name
                print(password)
                if password:
                    user.set_password(password)
                else:
                    user.set_unusable_password()
                user.is_active = True
                user.role = "admin"
                user.tenant = school
                user.save()

            return Response(
                {
                    "detail": "Trial started.",
                    "trial_ends": str(trial_until),
                    "school": school.schema_name,
                },
                status=201,
            )

        # ----- PAID PLAN BRANCH -----
        if not all([transaction_id, swift_code]):
            return Response(
                {
                    "detail": "Transaction ID and Swift code required for paid plans.",
                },
                status=400,
            )

        bank_check = verify_bank_transaction(transaction_id, swift_code)
        if not bank_check.get("ok"):
            return Response(
                {
                    "detail": bank_check.get("detail", "Bank check failed."),
                },
                status=400,
            )

        amount = bank_check["amount"]
        paid_to = bank_check.get("paid_to", "")
        account_owner = bank_check.get("account_owner", "")

        plan_price = Decimal(plan.price)

        with db_transaction.atomic():
            try:
                tx = Transaction.objects.create(
                    swift_code=swift_code,
                    account_number=paid_to or "",
                    account_owner=account_owner or "",
                    transaction_id=transaction_id,
                    amount=amount,
                )
            except IntegrityError:
                return Response(
                    {"detail": "Transaction ID already used."},
                    status=400,
                )

            prev_total = PaymentRecord.objects.select_for_update().filter(
                payer_email=user.email, school__isnull=True
            ).aggregate(total=Sum("amount_paid")).get("total") or Decimal("0")
            total_available = prev_total + amount

            if total_available < plan_price:
                remaining_needed = plan_price - total_available
                PaymentRecord.objects.create(
                    school=None,
                    payer_email=user.email,
                    amount_paid=amount,
                    remaining_money=remaining_needed,
                    transaction_id=transaction_id,
                    bank_account=paid_to or "",
                    swift_code=swift_code,
                    months=0,
                    is_valid=False,
                )
                return Response(
                    {
                        "detail": "Partial payment recorded.",
                        "remaining_needed": str(remaining_needed),
                    },
                    status=200,
                )

            # enough to create school
            school = School.objects.create(
                name=school_name,
                owner=f"{first_name} {last_name}",
                email=user.email,
                plan=plan_key,
                paid_until=timezone.now().date(),
                on_trial=False,
                schema_name=schema_name,
            )
            Domain.objects.create(tenant=school, domain=f"{schema_name}.{host}")

            # consume previous credits
            to_consume = plan_price
            prev_records = (
                PaymentRecord.objects.select_for_update()
                .filter(payer_email=user.email, school__isnull=True)
                .order_by("created_at")
            )
            for r in prev_records:
                if to_consume <= 0:
                    break
                use = min(to_consume, r.amount_paid)
                r.remaining_money = max(Decimal("0"), r.amount_paid - use)
                r.school = school
                r.is_valid = True
                r.save()
                to_consume -= use

            # apply current transaction
            remaining_after = max(Decimal("0"), amount - to_consume)
            PaymentRecord.objects.create(
                school=school,
                payer_email=user.email,
                amount_paid=amount,
                remaining_money=remaining_after,
                transaction_id=transaction_id,
                bank_account=paid_to or "",
                swift_code=swift_code,
                months=1,
                is_valid=True,
            )

            # finalize user
            user.first_name = first_name
            user.middle_name = middle_name
            user.last_name = last_name
            if password:
                user.set_password(password)
            else:
                user.set_unusable_password()
            user.is_active = True
            user.is_staff = True
            user.role = "admin"
            user.tenant = school
            user.save()

        return Response(
            {
                "detail": "Registration complete.",
                "school": school.schema_name,
                "remaining_credit": str(remaining_after),
            },
            status=201,
        )


class TwoFactorAuthentication(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        email = user.email

        tenant = getattr(user, "tenant", None)
        if not tenant:
            return Response(
                {"detail": "No tenant found for user."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        domain = Domain.objects.filter(tenant=tenant).first()

        if not domain:
            return Response(
                {"detail": "Tenant has no domain."}, status=status.HTTP_400_BAD_REQUEST
            )

        if user.is_email_verified:
            return Response(
                {"detail": "Email already verified."}, status=status.HTTP_200_OK
            )

        two_factory_verification = TwoFactorVerification.objects.create(user=user)

        detail = Mail(
            from_email=settings.DEFAULT_FROM_EMAIL,
            to_emails=email,
            subject="MegaLearn Verification Code",
            html_content=f"<p>You issued a Two Factor Authentication. <a href='http://{domain.domain}/?code={two_factory_verification.code}'><button>Verify</button></a>",
        )

        try:
            sg = SendGridAPIClient(settings.EMAIL_HOST_PASSWORD)
            sg.send(detail)
            return Response(
                {"detail": f"Verification page sent successfully."},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {"detail": f"Failed to send email: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )


class VerifyTwoFactorAuthentication(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        code = request.query_params.get("code")

        if not code:
            return Response({"detail": "Verification code is required."}, status=400)

        two_factor_verification = TwoFactorVerification.objects.filter(
            user=user
        ).first()

        if not two_factor_verification:
            return Response({"detail": "No verification request found."}, status=404)

        if two_factor_verification.code != code:
            return Response(
                {"detail": "Invalid verification code."},
                status=status.HTTP_406_NOT_ACCEPTABLE,
            )

        if two_factor_verification.is_expired():
            return Response(
                {"detail": "Verification code expired, send code again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            user.two_fa_enabled = True
            user.is_restricted = False
            user.is_email_verified = True
            user.save()
            two_factor_verification.delete()

        return Response(
            {"detail": "Two factor authenication set successfully."},
            status=status.HTTP_200_OK,
        )


class SwitchTwoFactorAuthentication(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response(
            {
                "data": {
                    "is_email_verified": user.is_email_verified,
                    "two_fa_enabled": user.two_fa_enabled,
                }
            }
        )

    def post(self, request):
        user = request.user
        tenant = user.tenant

        if not user.is_email_verified:
            return Response(
                {"detail": "Email is not verified."}, status=status.HTTP_400_BAD_REQUEST
            )

        if user.two_fa_enabled and tenant.two_fa_required:
            return Response(
                {"detail": "You can't sent two factor authentication off."},
                status=status.HTTP_403_FORBIDDEN,
            )

        with transaction.atomic():
            two_fa_enabled = user.two_fa_enabled
            user.two_fa_enabled = not two_fa_enabled
            user.is_restricted = two_fa_enabled
            user.save()
