from features.base_form import TransactionForm


class ProductionForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Production / Work Order", [
            ("WO Number", ""), ("Date", ""), ("Target Date", ""),
            ("Warehouse", ""), ("Machine", ""), ("Sales Order", ""),
        ])