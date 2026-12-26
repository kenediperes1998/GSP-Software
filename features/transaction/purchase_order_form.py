from features.base_form import TransactionForm


class PurchaseOrderForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Purchase Order", [
            ("PO Number", ""),
            ("Date", ""),
            ("Supplier", ""),
            ("Warehouse", ""),
            ("Payment Mode", "Credit"),
            ("Reference", ""),
        ])
