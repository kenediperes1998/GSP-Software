"""PDF generation and preview for transaction documents."""

import os
import tempfile
import webbrowser
from html import escape
from pathlib import Path


def generate_document_pdf(document, lines, path=None):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    if not document:
        raise ValueError("Dokumen tidak ditemukan")
    if path is None:
        with tempfile.NamedTemporaryFile(
            prefix="gsp-erp-", suffix=".pdf", delete=False,
        ) as handle:
            path = handle.name

    styles = getSampleStyleSheet()
    normal = styles["BodyText"]
    title = styles["Title"]
    story = [
        Paragraph("PT. Global Sejahtera Polymer", title),
        Paragraph(escape(str(document["document_type"])), styles["Heading2"]),
        Spacer(1, 4 * mm),
    ]

    details = [
        ["Nomor", document["document_number"] or "",
         "Tanggal", document["document_date"] or ""],
        ["Partner", document["partner_code"] or "",
         "Gudang", document["warehouse_code"] or ""],
        ["Referensi", document["reference_number"] or "",
         "Status", document["status"] or ""],
    ]
    info = Table(details, colWidths=[25 * mm, 55 * mm, 25 * mm, 55 * mm])
    info.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([info, Spacer(1, 8 * mm)])

    item_rows = [[
        "Item", "Description", "Qty", "UOM", "Price", "Total",
    ]]
    for line in lines:
        item_rows.append([
            Paragraph(escape(str(line["item_code"] or "")), normal),
            Paragraph(escape(str(line["item_name"] or "")), normal),
            f'{float(line["quantity"] or 0):g}',
            str(line["uom"] or ""),
            f'{float(line["unit_price"] or 0):,.2f}',
            f'{float(line["line_total"] or 0):,.2f}',
        ])
    item_table = Table(
        item_rows,
        colWidths=[25 * mm, 60 * mm, 18 * mm, 17 * mm, 27 * mm, 27 * mm],
        repeatRows=1,
    )
    item_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#94a3b8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([item_table, Spacer(1, 6 * mm)])

    totals = [
        ["Subtotal", f'{float(document["subtotal"] or 0):,.2f}'],
        ["Discount", f'{float(document["discount"] or 0):,.2f}'],
        ["Tax", f'{float(document["tax"] or 0):,.2f}'],
        ["Net Total", f'{float(document["net_total"] or 0):,.2f}'],
    ]
    total_table = Table(totals, colWidths=[35 * mm, 35 * mm], hAlign="RIGHT")
    total_table.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.black),
    ]))
    story.extend([
        total_table,
        Spacer(1, 24 * mm),
        Table(
            [["Dibuat oleh", "Disetujui oleh"],
             ["\n\n\n________________________", "\n\n\n________________________"]],
            colWidths=[75 * mm, 75 * mm],
            style=TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]),
        ),
    ])
    SimpleDocTemplate(
        str(path), pagesize=A4, rightMargin=15 * mm, leftMargin=15 * mm,
        topMargin=15 * mm, bottomMargin=15 * mm,
    ).build(story)
    return str(path)


def open_pdf_preview(path):
    target = Path(path).resolve()
    if os.name == "nt":
        os.startfile(str(target))
        return
    if not webbrowser.open(target.as_uri()):
        raise RuntimeError(f"Tidak dapat membuka preview PDF: {target}")
