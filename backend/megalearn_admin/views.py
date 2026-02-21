from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from account.models import School, Domain
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from utils.jwt_heapers import JWTAuthenticationFromCookie
from utils.permissions import CsrfExemptMixin
from .serializers import SchoolSerializer, PlanSerializer
from datetime import datetime
from utils.plan_calculator import calculate_months_and_remaining
from .models import Plan
from django.middleware.csrf import get_token


class TenantAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def get(self, request):
        tenants = School.objects.all().order_by("created_at")
        data = [
            {
                "id": tenant.id,
                "name": tenant.name,
                "plan": tenant.plan,
                "created_at": tenant.created_at,
            }
            for tenant in tenants
        ]
        return Response(data)


class SchoolView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def post(self, request):
        name = request.data.get("name", "")
        domain = request.data.get("domain", "")
        plan = request.data.get("plan", "").lower()
        on_trial = request.data.get("on_trial", False)
        trial_date_str = request.data.get("trial_date")
        amount_paid = request.data.get("amount_paid")
        account_number = request.data.get("account_number")

        errors = []

        if not name:
            errors.append({"name": "Name is required."})
        if not domain:
            errors.append({"domain": "Domain is required."})
        if not plan:
            errors.append({"plan": "Plan is required."})
        elif plan not in ["basic", "standard", "premium"]:
            errors.append(
                {
                    "plan": "Invalid plan value. Choose 'basic', 'standard', or 'premium'."
                }
            )

        if not on_trial:
            plan_instc = Plan.objects.filter(plan=plan).first()
            plan_price = plan_instc.price
            is_valid, months, left_over = calculate_months_and_remaining(
                amount_paid=amount_paid, plan_price=plan_price
            )
            if not is_valid:
                return Response(
                    {
                        "status": False,
                        "amount_paid": f"Not enough amount of get the {plan_instc.plan} plan.",
                    }
                )

        if School.objects.filter(domain=domain).exists():
            errors.append({"domain": "Tenant with this domain already exists."})

        if errors:
            return Response(
                {"status": False, "errors": errors}, status=status.HTTP_400_BAD_REQUEST
            )

        trial_date = None
        months = None
        remaining_money = None

        if on_trial:
            if trial_date_str:
                try:
                    trial_date = datetime.strptime(trial_date_str, "%Y-%m-%d").date()
                except ValueError:
                    return Response(
                        {
                            "status": False,
                            "error": "Invalid trial_date format. Use YYYY-MM-DD.",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        else:
            # Non-trial validations
            if amount_paid is None or plan_price is None:
                return Response(
                    {
                        "status": False,
                        "error": "amount_paid and plan_price are required for non-trial.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                months, remaining_money = calculate_months_and_remaining(
                    amount_paid, plan_price
                )
            except Exception:
                return Response(
                    {
                        "status": False,
                        "error": "Invalid numeric values for amount_paid or plan_price.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Create tenant
        tenant = School.objects.create(
            name=name,
            domain=domain,
            plan=plan.lower(),
            is_active=True,
            on_trial=on_trial,
            trial_date=trial_date,
        )

        # Create domain for tenant
        Domain.objects.create(domain=domain, tenant=tenant, is_primary=True)

        response_data = {
            "id": tenant.id,
            "name": tenant.name,
            "domain": tenant.domain,
            "plan": tenant.plan,
            "is_active": tenant.is_active,
            "on_trial": tenant.on_trial,
            "trial_date": tenant.trial_date,
            "created_at": tenant.created_at,
        }

        if not on_trial:
            response_data.update(
                {"months_paid": months, "remaining_money": remaining_money}
            )

        return Response(
            {"status": True, "tenant": response_data}, status=status.HTTP_201_CREATED
        )

    def get(self, request, school_id):
        school = School.objects.filter(id=school_id).first()
        if not school:
            return Response(
                {
                    "status": False,
                    "message": "School not found.",
                }
            )
        return Response(
            {
                "status": True,
                "school": SchoolSerializer(school).data,
            }
        )


class CreateSuperAdminView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        pass


class LoginSuperAdminView(APIView):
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

        csrf_token = get_token(request)
        response.set_cookie(
            key="csrftoken",
            value=csrf_token,
            secure=False,
            samesite="Lax",
            max_age=60 * 60 * 24,
        )

        return response


class LogoutSuperAdminView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def post(self, request):
        response = Response({"detail": "Logout successful."}, status=status.HTTP_200_OK)

        # Clear cookies
        response.delete_cookie("access_token", samesite="Lax")
        response.delete_cookie("refresh_token", samesite="Lax")
        response.delete_cookie("csrftoken", samesite="Lax")

        return response


class PlanView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def get(self, request):
        plans = Plan.objects.all()
        if not plans.exists():
            return Response({"status": False, "message": "No plan found"})

        return Response(
            {
                "status": True,
                "plans": list(plans.values("id", "plan", "price")),
            }
        )

    def post(self, request):
        plan = request.data.get("plan", "").lower()
        price = request.data.get("price")

        errors = []

        if not plan:
            errors.append({"plan": "Plan name is required."})
        if not price:
            errors.append({"price": "Price is required."})

        try:
            price = float(price)
            if price <= 0:
                errors.append({"price": "Price must be greater than 0."})
        except (TypeError, ValueError):
            errors.append({"price": "Invalid price format."})

        if errors:
            return Response(
                {"status": False, "errors": errors}, status=status.HTTP_400_BAD_REQUEST
            )

        # Prevent duplicate plans
        if Plan.objects.filter(plan=plan).exists():
            return Response(
                {"status": False, "error": "Plan already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_plan = Plan.objects.create(plan=plan, price=price)

        return Response(
            {
                "status": True,
                "plan": {
                    "id": new_plan.id,
                    "plan": new_plan.plan,
                    "price": new_plan.price,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class PlanDetailView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated, CsrfExemptMixin]

    def get(self, request, plan_id):
        try:
            plan = Plan.objects.get(id=plan_id)
        except Plan.DoesNotExist:
            return Response(
                {"status": False, "message": "Plan not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = PlanSerializer(plan)
        return Response({"status": True, "plan": serializer.data})

    def patch(self, request, plan_id):
        try:
            plan = Plan.objects.get(id=plan_id)
        except Plan.DoesNotExist:
            return Response(
                {"detail": "Plan not found."}, status=status.HTTP_404_NOT_FOUND
            )

        serializer = PlanSerializer(plan, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, plan_id):
        try:
            plan = Plan.objects.get(id=plan_id)
        except Plan.DoesNotExist:
            return Response(
                {"detail": "Plan not found."}, status=status.HTTP_404_NOT_FOUND
            )

        serializer = PlanSerializer(plan, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
