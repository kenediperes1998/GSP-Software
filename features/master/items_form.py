from features.master.master_data_form import MasterDataForm


class ItemForm(MasterDataForm):
    def __init__(self, master):
        super().__init__(
            master,
            "Items",
            "items",
            fields=(
                ("code", "Item ID", ""),
                ("name", "Item Name", ""),
                ("alias", "Alias", ""),
                ("group", "Item Group", ""),
                ("brand", "Brand", ""),
                ("last_purchase", "Last Purchase Price", "0"),
                ("sales_price", "Sales Price", "0"),
                ("active", "Status", True),
            ),
        )