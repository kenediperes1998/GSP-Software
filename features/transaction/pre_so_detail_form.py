from features.base_form import TransactionForm


class PreSODetailForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Pre-SO Detail", [
            ("Pre-SO Number", ""), ("Item", ""), ("Specification", ""),
            ("Size", ""), ("Color", ""), ("Delivery Schedule", ""),
        ])