from django_tenants.models import TenantMixin, DomainMixin
from datetime import date, timedelta
from django.utils import timezone
from django.contrib.auth.models import (
    AbstractBaseUser,
    PermissionsMixin,
    BaseUserManager,
)
import secrets
import uuid
from django.db import transaction, IntegrityError, models
from django.db.models import Q


class School(TenantMixin):
    PLAN_CHOICE = [
        ("basic", "Basic"),
        ("standard", "Standard"),
        ("premium", "Premium"),
    ]
    name = models.CharField(max_length=255)
    owner = models.CharField(max_length=150, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=70, blank=True, null=True)
    address = models.TextField(null=True, blank=True)
    logo = models.ImageField(upload_to="school_logos/", null=True, blank=True)
    established_date = models.DateField(null=True, blank=True)
    plan = models.CharField(max_length=50, choices=PLAN_CHOICE, blank=True, null=True)
    paid_until = models.DateField(null=True, blank=True)
    on_trial = models.BooleanField(default=False)
    trial_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, blank=True, null=True)
    two_fa_required = models.BooleanField(default=False)
    auto_create_schema = True

    def subscription_expired(self):
        today = date.today()
        if not self.on_trial:
            return self.paid_until and self.paid_until < today
        return self.trial_date and today > self.trial_date

    def passed_grace_period(self):
        today = date.today()
        if not self.on_trial and self.paid_until:
            return today > self.paid_until + timedelta(days=3)
        elif self.on_trial and self.trial_date:
            return today > self.trial_date + timedelta(days=3)
        return False

    def __str__(self):
        return f"{self.name} ({self.schema_name}) = {self.plan}"


class Domain(DomainMixin):
    pass


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        if extra_fields.get("role") == "superadmin" and not extra_fields.get(
            "is_superuser"
        ):
            raise ValueError("Only superusers can have role=superadmin")

        email = self.normalize_email(email)
        extra_fields.setdefault("is_active", True)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "superadmin")
        extra_fields["tenant"] = None

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("parent", "Parent"),
        ("staff", "Staff"),
        ("admin", "Admin"),
        ("superadmin", "Super Admin"),
        ("system", "System"),
    ]

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
    ]

    email = models.EmailField(unique=True)
    full_name = models.EmailField(null=True, blank=True)
    first_name = models.CharField(max_length=255)
    middle_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    tenant = models.ForeignKey(School, on_delete=models.CASCADE, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)

    phone = models.CharField(max_length=70, blank=True, null=True)
    gender = models.CharField(
        max_length=6, choices=GENDER_CHOICES, blank=True, null=True
    )
    date_of_birth = models.DateField(blank=True, null=True)
    profile_image = models.ImageField(
        upload_to="profile/", default="profile/default_avatar.png"
    )
    two_fa_enabled = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_restricted = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "middle_name", "last_name"]

    objects = UserManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["email"],
                condition=Q(is_deleted=False),
                name="unique_email_active",
            )
        ]
        indexes = [
            # Multi-tenant filtering + role + active/deleted status
            models.Index(
                fields=["tenant", "role", "is_deleted"], name="idx_tenant_role_active"
            ),
            # Active users for login/permissions
            models.Index(fields=["is_active", "is_deleted"], name="idx_active_users"),
            # Lookup fields
            models.Index(fields=["phone"], name="idx_phone"),
            # Analytics / reporting
            models.Index(fields=["created_at"], name="idx_created_at"),
            models.Index(fields=["date_of_birth"], name="idx_dob"),
        ]

    def save(self, *args, **kwargs):

        # optional: prevent future DOB
        if self.date_of_birth and self.date_of_birth > timezone.now().date():
            raise ValueError("date_of_birth cannot be in the future")
        self.first_name = self.first_name.title().strip()
        self.middle_name = self.middle_name.title().strip()
        self.last_name = self.last_name.title().strip()
        self.full_name = f"{self.first_name.title().strip()} {self.middle_name.title().strip()} {self.last_name.capitalize().strip()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} ({self.email})"

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = timezone.now().date()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


class EmailVerification(models.Model):
    email = models.EmailField(unique=True)
    code = models.CharField(max_length=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    EXPIRY_MINUTES = 10  # code valid for 10 minutes

    def save(self, *args, **kwargs):
        self.code = "".join(str(secrets.randbelow(10)) for _ in range(6))
        EmailVerification.objects.filter(email=self.email).delete()
        super().save(*args, **kwargs)

    def is_expired(self):
        return timezone.now() > self.created_at + timedelta(minutes=self.EXPIRY_MINUTES)


class SchoolPaymentAccount(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        limit_choices_to={"role__in": ["staff", "admin"]},
    )
    school = models.ForeignKey(School, on_delete=models.CASCADE)
    account_number = models.CharField(max_length=30)
    swfit_code = models.CharField(max_length=10)


def gen_code():
    return uuid.uuid4().hex


class TwoFactorVerification(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    code = models.CharField(
        max_length=50, unique=True, default=gen_code, editable=False
    )
    created_at = models.DateTimeField(auto_now_add=True)

    EXPIRY_MINUTES = 10  # code valid for 10 minutes

    def save(self, *args, **kwargs):
        if self.user_id:
            TwoFactorVerification.objects.filter(user_id=self.user_id).delete()
        for _ in range(3):
            try:
                with transaction.atomic():
                    super().save(*args, **kwargs)
                return
            except IntegrityError:
                self.code = gen_code()
        raise RuntimeError("Failed to generate unique verification code")

    def is_expired(self):
        return timezone.now() > self.created_at + timedelta(minutes=self.EXPIRY_MINUTES)
