from features.base_form import TransactionForm


class SalesInvoiceForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Sales Invoice", [
            ("Invoice Number", ""), ("Date", ""), ("Customer", ""),
            ("Delivery Reference", ""), ("Due Date", ""), ("Tax", "PPN"),
        ])