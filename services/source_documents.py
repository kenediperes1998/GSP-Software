from __future__ import annotations


SOURCE_DOCUMENT_MAP = {
    "goods received note": "Purchase Order",
    "delivery order": "Sales Order",
    "purchase invoice": "Goods Received Note",
    "sales invoice": "Delivery Order",
    "purchase return": "Purchase Invoice",
    "sales return": "Sales Invoice",
}

REFERENCE_FIELD_LABELS = {
    "Purchase Order": ("Purchase Order", "Reference"),
    "Sales Order": ("Sales Order", "Reference"),
    "Goods Received Note": ("GRN Reference", "Reference"),
    "Delivery Order": ("Delivery Reference", "Reference"),
    "Purchase Invoice": ("Purchase Invoice Reference", "Reference"),
    "Sales Invoice": ("Sales Invoice Reference", "Reference"),
}


def resolve_source_type(document_type: str):
    """Kembalikan tipe sumber (mis. 'Purchase Order') atau None."""
    return SOURCE_DOCUMENT_MAP.get(str(document_type).lower())


def reference_labels_for(source_type: str):
    """Label field header yang harus diisi dengan nomor dokumen sumber."""
    return REFERENCE_FIELD_LABELS.get(source_type, ("Reference",))