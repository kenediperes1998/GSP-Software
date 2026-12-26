from __future__ import annotations

SOURCE_MAP = {
    "Goods Received Note": "Purchase Order",
    "Purchase Invoice": "Goods Received Note",
    "Purchase Return": "Purchase Invoice",
    "Delivery Order": "Sales Order",
    "Sales Invoice": "Delivery Order",
    "Sales Return": "Sales Invoice",
}

_DOWNSTREAM_MAP = {v: k for k, v in SOURCE_MAP.items()}

_EPS = 1e-6


class PostingValidationError(ValueError):
    pass


def validate_against_source(database, document_id: int) -> None:
    doc = database.fetchone(
        "SELECT id, document_type, reference_number, status "
        "FROM documents WHERE id = ?",
        (document_id,),
    )
    if doc is None:
        raise PostingValidationError("Dokumen tidak ditemukan")
    if doc["status"] != "draft":
        raise PostingValidationError(
            "Hanya dokumen draft yang bisa divalidasi untuk posting"
        )

    source_type = SOURCE_MAP.get(doc["document_type"])
    if not source_type:
        return

    reference = (doc["reference_number"] or "").strip()
    if not reference:
        return

    source = database.fetchone(
        "SELECT id, status FROM documents "
        "WHERE document_type = ? AND document_number = ?",
        (source_type, reference),
    )
    if source is None:
        return
    if source["status"] != "posted":
        raise PostingValidationError(
            f"Dokumen sumber {source_type} '{reference}' belum diposting — "
            "posting dokumen sumber dulu sebelum posting yang ini."
        )

    source_lines = database.fetchall(
        "SELECT item_code, quantity FROM document_lines WHERE document_id = ?",
        (source["id"],),
    )
    source_totals: dict[str, float] = {}
    for line in source_lines:
        code = line["item_code"]
        source_totals[code] = (
            source_totals.get(code, 0.0) + float(line["quantity"] or 0)
        )

    downstream_type = _DOWNSTREAM_MAP.get(source_type)
    consumed_rows = database.fetchall(
        "SELECT dl.item_code AS item_code, SUM(dl.quantity) AS qty "
        "FROM documents d "
        "JOIN document_lines dl ON dl.document_id = d.id "
        "WHERE d.reference_number = ? "
        "  AND d.document_type = ? "
        "  AND d.id != ? "
        "  AND d.status = 'posted' "
        "GROUP BY dl.item_code",
        (reference, downstream_type, document_id),
    )
    consumed: dict[str, float] = {
        r["item_code"]: float(r["qty"] or 0) for r in consumed_rows
    }

    own_lines = database.fetchall(
        "SELECT item_code, quantity FROM document_lines WHERE document_id = ?",
        (document_id,),
    )
    own_totals: dict[str, float] = {}
    for line in own_lines:
        code = line["item_code"]
        own_totals[code] = own_totals.get(code, 0.0) + float(line["quantity"] or 0)

    problems: list[str] = []
    for code, needed in own_totals.items():
        available = source_totals.get(code, 0.0)
        if available <= 0:
            problems.append(
                f"Item '{code}' tidak ada di {source_type} '{reference}'"
            )
            continue
        remaining = available - consumed.get(code, 0.0)
        if needed > remaining + _EPS:
            problems.append(
                f"Item '{code}': dokumen minta {needed:g}, "
                f"sisa {remaining:g} dari {source_type} '{reference}'"
            )
    if problems:
        raise PostingValidationError(
            "Kuantitas posting melebihi sisa dokumen sumber:\n  - "
            + "\n  - ".join(problems)
        )