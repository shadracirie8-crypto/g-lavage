from decimal import Decimal, InvalidOperation


def format_money(value, currency_code=""):
    if value is None or value == "":
        return "—"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return "—"

    amount = Decimal("0") if amount == 0 else amount.normalize()
    formatted = format(amount, "f").replace(".", ",")
    code = (currency_code or "").strip().upper()
    if code in {"", "XOF", "XAF", "FCFA"}:
        code = "FCFA"
    return f"{formatted} {code}"
