
from features.base_form import ReportForm


class ProductionReportForm(ReportForm):
    def __init__(self, master):
        super().__init__(master, "Production Report", (
            "Work Order", "Date", "Target", "Item", "Machine", "Status", "Qty"
        ))