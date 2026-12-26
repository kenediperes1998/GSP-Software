from features.master.master_data_form import MasterDataForm


class SupplierForm(MasterDataForm):
    def __init__(self, master):
        super().__init__(
            master,
            "Supplier",
            "partners",
            kind="supplier",
            fields=(
                ("code", "Supplier ID", ""),
                ("name", "Supplier Name", ""),
                ("contact", "Contact Person", ""),
                ("email", "Email Address", ""),
                ("phone", "Phone", ""),
                ("tax_number", "NPWP", ""),
                ("credit_limit", "Credit Limit", "0"),
                ("credit_term", "Credit Term (days)", "0"),
                ("address", "Address", ""),
                ("active", "Status", True),
            ),
        )