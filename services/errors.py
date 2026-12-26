"""Kumpulan exception domain (bukan exception database)."""


class BusinessError(Exception):
    """Pelanggaran aturan bisnis."""


class NotFoundError(BusinessError):
    """Entitas tidak ditemukan."""