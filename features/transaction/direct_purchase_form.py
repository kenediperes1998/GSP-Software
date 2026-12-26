from features.base_form import TransactionForm
class DirectPurchaseForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Direct Purchase", [
            ("DP Number", ""), ("Date", ""), ("Supplier", ""),
            ("Warehouse", ""), ("Payment Mode", ""), ("Currency", ""),
        ])