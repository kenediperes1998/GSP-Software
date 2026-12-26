from features.master.master_data_form import MasterDataForm


class WarehouseForm(MasterDataForm):
    def __init__(self, master):
        super().__init__(
            master,
            "Warehouse",
            "warehouses",
            fields=(
                ("code", "Warehouse Code", ""),
                ("name", "Warehouse Name", ""),
                ("active", "Status", True),
            ),
        )
