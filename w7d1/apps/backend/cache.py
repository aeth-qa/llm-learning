# apps/backend/cache.py
import hashlib
import os
import time

TTL = int(os.environ.get("CACHE_TTL_SEC", "3600"))
_CACHE: dict[str, tuple[dict, float]] = {}


def _key(endpoint: str, payload: str) -> str:
    return hashlib.sha256(f"{endpoint}:{payload}".encode("utf-8")).hexdigest()


def get(endpoint: str, payload: str) -> dict | None:
    k = _key(endpoint, payload)
    item = _CACHE.get(k)
    if not item:
        return None
    value, exp = item
    if time.time() > exp:
        _CACHE.pop(k, None)
        return None
    return value


def put(endpoint: str, payload: str, value: dict) -> None:
    _CACHE[_key(endpoint, payload)] = (value, time.time() + TTL)


def stats() -> dict:
    now = time.time()
    expired = sum(1 for _, exp in _CACHE.values() if exp < now)
    return {"size": len(_CACHE), "ttl_sec": TTL, "expired": expired}