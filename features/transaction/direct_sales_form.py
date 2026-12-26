from features.base_form import TransactionForm


class DirectSalesForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Direct Sales", [
            ("DS Number", ""), ("Date", ""), ("Customer", ""),
            ("Warehouse", ""), ("Payment Mode", ""), ("Currency", ""),
        ])