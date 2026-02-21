from django.db import models
from account.models import School
from decimal import Decimal


class Transaction(models.Model):
    swift_code = models.CharField(max_length=20, null=True)
    account_number = models.CharField(max_length=50)
    account_owner = models.CharField(max_length=150)
    transaction_id = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=20, decimal_places=4)

    class Meta:
        unique_together = ("swift_code", "transaction_id")

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Transaction is immutable")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Transaction is immutable")

    def __str__(self):
        return f"{self.account_owner} paid {self.amount}"


class Plan(models.Model):
    PLAN_CHOICE = [
        ("basic", "Basic"),
        ("standard", "Standard"),
        ("premium", "Premium"),
    ]
    plan = models.CharField(max_length=15, choices=PLAN_CHOICE, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.plan} - {self.price}"


class PaymentRecord(models.Model):
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, null=True, blank=True, related_name="payments"
    )
    payer_email = models.EmailField(null=True, blank=True)
    amount_paid = models.DecimalField(
        max_digits=20, decimal_places=2, default=Decimal("0.00")
    )
    remaining_money = models.DecimalField(
        max_digits=20, decimal_places=2, default=Decimal("0.00")
    )
    transaction_id = models.CharField(max_length=150)
    bank_account = models.CharField(max_length=30)
    swift_code = models.CharField(max_length=10)
    months = models.PositiveIntegerField(default=0)
    is_valid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        school_name = self.school.name if self.school else "NoSchool"
        return f"{school_name} | Txn {self.transaction_id} | {self.amount_paid} paid"
