from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable, Mapping


class TaxRateError(ValueError):
    pass


_ZERO = Decimal("0")
_HUNDRED = Decimal("100")


def _to_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        dec = value
    elif value is None or (isinstance(value, str) and not value.strip()):
        return _ZERO
    else:
        try:
            dec = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise TaxRateError(f"Nilai numerik tidak valid: {value!r}") from exc
    if not dec.is_finite():
        # F08: NaN/Infinity previously propagated silently into totals.
        raise TaxRateError(f"Nilai numerik tidak valid: {value!r}")
    return dec


def validate_tax_rate(value, *, min_rate: float = 0.0, max_rate: float = 100.0) -> Decimal:
    rate = _to_decimal(value)
    if rate < _to_decimal(min_rate) or rate > _to_decimal(max_rate):
        raise TaxRateError(f"Tax rate harus antara {min_rate} dan {max_rate}")
    return rate


def calculate_line_gross(quantity, unit_price) -> Decimal:
    return _to_decimal(quantity) * _to_decimal(unit_price)


def calculate_line_discount(quantity, unit_price, discount_percent) -> Decimal:
    gross = calculate_line_gross(quantity, unit_price)
    return gross * _to_decimal(discount_percent) / _HUNDRED


@dataclass(frozen=True)
class DocumentTotals:
    quantity: Decimal
    subtotal: Decimal
    discount: Decimal
    tax: Decimal
    net_total: Decimal


def calculate_document_totals(lines: Iterable[Mapping], tax_rate) -> DocumentTotals:
    rate = validate_tax_rate(tax_rate)
    quantity_total = _ZERO
    subtotal = _ZERO
    discount = _ZERO
    for line in lines:
        # F02: keys must match the producer (DocumentService.prepared / UI payload).
        qty = _to_decimal(line.get("quantity"))
        price = _to_decimal(line.get("unit_price"))
        percent = _to_decimal(line.get("discount_percent"))
        gross = qty * price
        quantity_total += qty
        subtotal += gross
        discount += gross * percent / _HUNDRED
    tax = (subtotal - discount) * rate / _HUNDRED
    net_total = subtotal - discount + tax
    return DocumentTotals(
        quantity=quantity_total,
        subtotal=subtotal,
        discount=discount,
        tax=tax,
        net_total=net_total,
    )