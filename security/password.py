"""Wrapper password hashing — bcrypt dengan fallback SHA-256.

Verifikasi multi-format sehingga user existing (hash SHA-256 lama) tetap
bisa login; hash otomatis di-upgrade ke bcrypt saat login sukses.

Install bcrypt: pip install bcrypt
"""
import hashlib

try:
    import bcrypt
    _BCRYPT = True
except ImportError:
    _BCRYPT = False


def hash_password(plain: str) -> str:
    """Buat hash password (bcrypt bila tersedia, else SHA-256 berprefix)."""
    if _BCRYPT:
        return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()
    return "sha256$" + hashlib.sha256(plain.encode()).hexdigest()


def verify_password(plain: str, stored: str) -> bool:
    """Verifikasi password terhadap hash multi-format."""
    if not stored:
        return False
    if stored.startswith("$2"):
        if not _BCRYPT:
            return False
        try:
            return bcrypt.checkpw(plain.encode(), stored.encode())
        except ValueError:
            return False
    if stored.startswith("sha256$"):
        return hashlib.sha256(plain.encode()).hexdigest() == stored[7:]
    # legacy SHA-256 tanpa prefix
    return hashlib.sha256(plain.encode()).hexdigest() == stored


def needs_rehash(stored: str) -> bool:
    """True jika hash bukan bcrypt (perlu upgrade saat login berikut)."""
    return bool(stored) and not stored.startswith("$2")