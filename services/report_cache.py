import threading
import time

_CACHE = {}
_VERSIONS = {}
_TTL_SECONDS = 120
_LOCK = threading.RLock()

ALL_REPORT_TAGS = frozenset({"purchase", "sales", "production", "invoice", "ledger"})

ENTITY_TAGS = {
    "documents": ALL_REPORT_TAGS,
    "payments": frozenset({"purchase", "sales", "ledger"}),
    "master": ALL_REPORT_TAGS,
    "accounts": frozenset({"ledger"}),
    "boms": frozenset({"production"}),
}

def report_cache_version(database):
    with _LOCK:
        return _VERSIONS.get(id(database), 0)

def get_report_cache(key):
    with _LOCK:
        entry = _CACHE.get(key)
        if entry is None:
            return None
        created, rows, _tags = entry
        if time.monotonic() - created >= _TTL_SECONDS:
            _CACHE.pop(key, None)
            return None
        return [dict(row) for row in rows]

def set_report_cache(key, rows, tags=None):
    """tags=None -> dianggap memengaruhi semua laporan (perilaku aman)."""
    tagset = frozenset(tags) if tags else ALL_REPORT_TAGS
    with _LOCK:
        _CACHE[key] = (time.monotonic(), [dict(row) for row in rows], tagset)

def invalidate_report_cache(database=None, entity=None):
    tags = ENTITY_TAGS.get(entity) if entity else None
    if entity and tags is None:
        tags = ALL_REPORT_TAGS
    with _LOCK:
        if database is None:
            _CACHE.clear()
            _VERSIONS.clear()
            return
        database_id = id(database)
        _VERSIONS[database_id] = _VERSIONS.get(database_id, 0) + 1
        for key in list(_CACHE):
            if key[0] != database_id:
                continue
            if tags is None or (_CACHE[key][2] & tags):
                _CACHE.pop(key, None)