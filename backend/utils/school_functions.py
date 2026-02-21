from megalearn_admin.models import PaymentRecord, Plan, Transaction
from account.models import School, Domain
from rest_framework.response import Response
from .plan_calculator import calculate_months_and_remaining
from .constants import MEGALEARN_BANKS
from django.db import transaction
import requests



def check_transaction(transaction_id, swift_code, require_merchant_check=True):
    megalearn_bank = MEGALEARN_BANKS.get(swift_code)
    if not megalearn_bank:
        return Response({"status": False, "message": "Invalid bank swift code."}, status=400)

    if Transaction.objects.filter(transaction_id=transaction_id).exists():
        return Response({"status": False, "message": "This transaction ID has already been used."}, status=400)

    try:
        resp = requests.get(megalearn_bank["transaction_api"], params={"transaction_id": transaction_id}, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as e:
        return Response({"status": False, "message": str(e)}, status=502)

    try:
        data = resp.json()
    except ValueError:
        return Response({"status": False, "message": "Invalid JSON from bank API."}, status=502)

    if data.get("status") != "SUCCESS":
        return Response({"status": False, "message": "Invalid or unsuccessful transaction."}, status=400)

    if require_merchant_check:
        if data.get("to_merchant_id") != YOUR_MERCHANT_ID:
            return Response({"status": False, "message": "Payment is not to our merchant account."}, status=400)

    return data

def get_payment_record()

def school_creation(school_data: dict, trial, payment: dict = None):
    if trial.is_trial:
        try:
            with transaction.atomic():
                school = School.objects.create(
                    name=school_data["name"],
                    schema_name=school_data["schema_name"],
                    owner=school_data["owner"],
                    plan=school_data["plan"].plan,
                    paid_until=trial.paid_until,
                    phone=school_data["phone"],
                    email=school_data["email"],
                    on_trial=True,
                )
                Domain.objects.create(
                    tenant=school,
                    domain=school_data["schema_name"],
                )
        except Exception as e:
            return Response(
                {
                    "status": False,
                    "message": "Unable to create school.",
                    "error": str(e),
                }
            )
    if payment:
        is_valid, months, reamining_money = calculate_months_and_remaining(
            amount_paid=payment["amount_paid"], plan_price=school_data["plan"].price
        )



def create_school():
    pass


def create_school_with_transaction_checker(
    transaction_id,
    swift_code,
    plan,
    school_email,
):
    """

    In here will be the trnasaction checker and the place we determine how many month will the school tenants,
    will be permited to use.

    """

    megalearn_bank = MEGALEARN_BANKS.get(swift_code)
    if not megalearn_bank:
        return Response({"status": False, "message": "Swift code doesn't exists"})

    params = {"swift_code": swift_code, "transaction_id": transaction_id}

    try:
        response = requests.get(
            megalearn_bank.get("transaction_api"), params=params, timeout=10
        )
        response.raise_for_status()
    except requests.RequestException as e:
        return {"status": False, "message": str(e)}

    data = response.json()

    """
    example response:
        {
            "transaction_id": "TXN123456789",
            "status": "SUCCESS",
            "amount": 2500.00,
            "currency": "USD",
            "date": "2025-08-31T12:45:30Z",
            "from_account": "****5678",
            "to_account": "****9876",
            "swift_code": "MEGA1234",
            "message": "Transaction verified successfully"
        }

    """

    if data.get("to_account") == megalearn_bank.get("account"):
        return Response({"status": False, "message": "Invalid transanction"})

    if Transaction.objects.filter(transaction_id=transaction_id).exists():
        return Response(
            {
                "status": False,
                "message": ".. give me the proper proffetional message here (chatGPT)",
            }
        )
    if data.get("currency") != "ETB":
        return Response({"status": False, "message": "we ..."})

    try:
        plan_instc = Plan.objects.get(plan=plan)
    except Plan.DoesNotExist:
        return Response({"status": False, "message": "Place is not been created yet."})

    paid_money = data.get("amount")
    months, remaning_money = calculate_months_and_remaining(
        paid_money, plan_instc.price
    )
