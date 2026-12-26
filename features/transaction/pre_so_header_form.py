from features.base_form import TransactionForm


class PreSOHeaderForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Pre-SO Header", [
            ("Pre-SO Number", ""), ("Date", ""), ("Customer", ""),
            ("Salesman", ""), ("Address", ""), ("PO Purpose", ""),
        ])