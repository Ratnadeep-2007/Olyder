"""Scripted checkout dialogue for an offline Proof Sprint demonstration."""

from pricing import total


DISCOUNTS = {"QUARTER_OFF": 25}


def respond(intent: str, price: float, quantity: int, coupon: str | None = None) -> str:
    if intent != "quote":
        return "Please contact support for refund requests."
    if coupon is not None and coupon not in DISCOUNTS:
        return "I don’t recognize that coupon."

    try:
        amount = total(price, quantity, DISCOUNTS.get(coupon, 0))
    except ValueError:
        return "I couldn’t quote that cart."

    return f"Your total is INR {amount:.2f}."
