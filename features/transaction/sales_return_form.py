from features.base_form import TransactionForm


class SalesReturnForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Sales Return", [
            ("Return Number", ""), ("Date", ""), ("Customer", ""),
            ("Invoice / DO", ""), ("Warehouse", ""), ("Reason", ""),
        ])