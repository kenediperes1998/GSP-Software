from features.base_form import PaymentForm


class SalesReceiptForm(PaymentForm):
    def __init__(self, master):
        super().__init__(master, "Sales Receipt", "Sales Receipt", "Customer")
