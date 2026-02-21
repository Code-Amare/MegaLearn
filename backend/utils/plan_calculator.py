from decimal import Decimal


def calculate_months_and_remaining(amount_paid, plan_price):
    amount_paid = Decimal(str(amount_paid))
    plan_price = Decimal(str(plan_price))

    # Whole months only
    months = amount_paid // plan_price

    # Remaining money
    remaining_money = (amount_paid - (months * plan_price)).quantize(Decimal("0.01"))

    is_valid = int(months) != 0

    return is_valid, int(months), float(remaining_money)
