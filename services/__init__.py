"""Service layer — pure functions, tanpa UI dan tanpa akses DB langsung.

Modul di paket ini menerapkan aturan bisnis dari Blueprint (§6) dan menjadi
satu-satunya tempat perhitungan/validasi dieksekusi. UI hanya:
  - membaca input widget,
  - memanggil fungsi service,
  - menampilkan hasil / error.
"""
from .calculations import (
    DocumentTotals,
    calculate_document_totals,
    calculate_line_gross,
    calculate_line_discount,
    validate_tax_rate,
)
from .validation import (
    PAYMENT_TYPES_REQUIRING_PARTNER,
    parse_positive_amount,
    validate_payment,
)
from .source_documents import (
    SOURCE_DOCUMENT_MAP,
    REFERENCE_FIELD_LABELS,
    reference_labels_for,
    resolve_source_type,
)

# [FIX] models/database.py mengimpor kelas-kelas ini dari paket `services`.
# Tanpa ekspor eksplisit, Python melempar
#   ImportError: cannot import name 'NumberingService' from 'services'
# dan seluruh aplikasi gagal di-import.
from .numbering_service  import NumberingService
from .master_service     import MasterService
from .inventory_service  import InventoryService
from .accounting_service import AccountingService
from .document_service   import DocumentService
from .payment_service    import PaymentService

__all__ = [
    "DocumentTotals",
    "calculate_document_totals",
    "calculate_line_gross",
    "calculate_line_discount",
    "validate_tax_rate",
    "PAYMENT_TYPES_REQUIRING_PARTNER",
    "parse_positive_amount",
    "validate_payment",
    "SOURCE_DOCUMENT_MAP",
    "REFERENCE_FIELD_LABELS",
    "reference_labels_for",
    "resolve_source_type",
    # Kelas service — kontrak publik yang dipakai models/database.py.
    "NumberingService",
    "MasterService",
    "InventoryService",
    "AccountingService",
    "DocumentService",
    "PaymentService",
]