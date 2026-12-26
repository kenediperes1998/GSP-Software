from features.base_form import PaymentForm


class PurchasePaymentForm(PaymentForm):
    def __init__(self, master):
        super().__init__(
            master, "Purchase Payment", "Purchase Payment", "Supplier"
        )
