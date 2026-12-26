from features.base_form import TransactionForm
class PurchaseReturnForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Purchase Return", [
            ("Return Number", ""), ("Date", ""), ("Supplier", ""),
            ("Invoice / GRN", ""), ("Warehouse", ""), ("Reason", ""),
        ])