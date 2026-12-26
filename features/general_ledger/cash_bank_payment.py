from features.base_form import PaymentForm


class CashBankPaymentForm(PaymentForm):
    def __init__(self, master):
        super().__init__(
            master, "Cash & Bank Payment", "Cash & Bank Payment", "Partner"
        )
