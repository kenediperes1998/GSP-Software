from features.base_form import TransactionForm


class DeliveryOrderForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Delivery Order", [
            ("DO Number", ""), ("Date", ""), ("Customer", ""),
            ("Sales Order", ""), ("Warehouse", ""), ("Expedition", ""),
        ])