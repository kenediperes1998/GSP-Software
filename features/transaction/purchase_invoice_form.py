from features.base_form import TransactionForm
class PurchaseInvoiceForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Purchase Invoice", [
            ("Invoice Number", ""), ("Date", ""), ("Supplier", ""),
            ("GRN Reference", ""), ("Due Date", ""), ("Tax", "PPN"),
        ])