from features.base_form import ReportForm


class SubsidiaryLedgerForm(ReportForm):
    def __init__(self, master):
        super().__init__(master, "Subsidiary Ledger", (
            "Date", "Document", "Account", "Partner", "Debit", "Credit", "Balance"
        ))