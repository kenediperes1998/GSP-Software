from features.base_form import TransactionForm


class SalesOrderForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Sales Order", [
            ("SO Number", ""), ("Date", ""), ("Customer", ""),
            ("Warehouse", ""), ("Salesman", ""), ("Payment Mode", ""),
        ])