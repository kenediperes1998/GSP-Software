from features.base_form import PaymentForm


class CashBankDepositForm(PaymentForm):
    def __init__(self, master):
        super().__init__(
            master, "Cash & Bank Deposit", "Cash & Bank Deposit", "Partner"
        )
