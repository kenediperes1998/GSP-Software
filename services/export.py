"""Export report rows to Excel workbooks."""


def export_to_xlsx(columns, rows, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(list(columns))
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
    worksheet.freeze_panes = "A2"

    amount_columns = {
        index for index, name in enumerate(columns, start=1)
        if "amount" in str(name).lower()
    }
    for row in rows:
        values = list(row)
        for index in amount_columns:
            if index <= len(values) and isinstance(values[index - 1], str):
                text = values[index - 1].replace(",", "").strip()
                try:
                    values[index - 1] = float(text)
                except ValueError:
                    pass
        worksheet.append(values)

    for index in amount_columns:
        for cells in worksheet.iter_cols(min_col=index, max_col=index, min_row=2):
            for cell in cells:
                if isinstance(cell.value, (int, float)):
                    cell.number_format = "#,##0.00"

    for column_cells in worksheet.columns:
        width = max(
            (len(str(cell.value)) if cell.value is not None else 0)
            for cell in column_cells
        )
        worksheet.column_dimensions[column_cells[0].column_letter].width = min(
            width + 2, 60
        )

    workbook.save(path)
