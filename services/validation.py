"""Validasi transaksi — aturan bisnis untuk pembayaran/penerimaan."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation


PAYMENT_TYPES_REQUIRING_PARTNER = frozenset({"Sales Receipt", "Purchase Payment"})


def parse_positive_amount(value) -> Decimal:
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Amount harus berupa angka > 0") from exc
    if amount <= 0:
        raise ValueError("Amount harus berupa angka > 0")
    return amount


def validate_payment(*, payment_type: str, partner_code: str, amount):
    parsed_amount = parse_positive_amount(amount)
    if (
        payment_type in PAYMENT_TYPES_REQUIRING_PARTNER
        and not str(partner_code or "").strip()
    ):
        raise ValueError("Partner code wajib diisi")
    return {"amount": parsed_amount}