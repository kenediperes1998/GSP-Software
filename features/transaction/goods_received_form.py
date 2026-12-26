from features.base_form import TransactionForm
class GoodsReceivedForm(TransactionForm):
    def __init__(self, master):
        super().__init__(master, "Goods Received Note", [
            ("GRN Number", ""), ("Date", ""), ("Supplier", ""),
            ("Purchase Order", ""), ("Warehouse", ""), ("Reference", ""),
        ])