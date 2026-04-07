"""File-based HTTP cache for iap-checker."""

import json
import hashlib
import time
from pathlib import Path
from typing import Optional, Any


class Cache:
    """File-based JSON cache with TTL support."""

    def __init__(self, cache_dir: Optional[Path] = None, ttl: int = 3600):
        if cache_dir is None:
            cache_dir = Path.home() / ".cache" / "iap-checker"
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl

    def _get_key(self, url: str, params: dict) -> str:
        """Generate cache key from URL and params."""
        data = f"{url}:{json.dumps(params, sort_keys=True)}"
        return hashlib.sha256(data.encode()).hexdigest()

    def _get_path(self, key: str) -> Path:
        """Get cache file path."""
        return self.cache_dir / f"{key}.json"

    def get(self, url: str, params: dict) -> Optional[Any]:
        """Get cached value if exists and not expired."""
        key = self._get_key(url, params)
        path = self._get_path(key)

        if not path.exists():
            return None

        try:
            with open(path) as f:
                entry = json.load(f)

            if entry["expires_at"] < time.time():
                path.unlink()
                return None

            return entry["data"]
        except (json.JSONDecodeError, KeyError):
            return None

    def set(self, url: str, params: dict, data: Any, ttl: Optional[int] = None) -> None:
        """Set cached value with TTL."""
        key = self._get_key(url, params)
        path = self._get_path(key)
        ttl = ttl if ttl is not None else self.ttl

        entry = {
            "data": data,
            "expires_at": time.time() + ttl,
        }

        with open(path, "w") as f:
            json.dump(entry, f)

    def clear(self) -> None:
        """Clear all cache entries."""
        for path in self.cache_dir.glob("*.json"):
            path.unlink()
