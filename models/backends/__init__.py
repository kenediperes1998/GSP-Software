"""Database backend implementations.

Setiap backend mengimplementasikan `DatabaseBackend` dengan API yang sama,
sehingga `Database` class di models/database.py bisa bekerja dengan backend
apapun tanpa perubahan signifikan.

Backend yang didukung:
- sqlite      : SQLite (default, built-in Python)
- sqlserver   : Microsoft SQL Server via pyodbc
- mysql       : MySQL / MariaDB via pymysql
- postgres    : PostgreSQL via psycopg2
"""
from .base import DatabaseBackend, ConnectionWrapper
from .sqlite_backend import SQLiteBackend
from .sqlserver_backend import SQLServerBackend
from .mysql_backend import MySQLBackend
from .postgres_backend import PostgreSQLBackend

__all__ = [
    "DatabaseBackend",
    "ConnectionWrapper",
    "SQLiteBackend",
    "SQLServerBackend",
    "MySQLBackend",
    "PostgreSQLBackend",
]