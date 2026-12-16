"""
Extraction Result Cache — SHA-256 content-based LRU cache for Gemini extraction results.

Eliminates redundant document processing by caching extraction outputs keyed on
a SHA-256 hash of (file_bytes + filename). Configurable TTL and max size.
"""

import hashlib
import time
import threading
from typing import Dict, Any, Optional, Tuple
from collections import OrderedDict


class ExtractionCache:
    """
    Thread-safe LRU cache with TTL for Gemini document extraction results.

    Key:   SHA-256( file_bytes + filename )
    Value: Gemini extraction result dict
    """

    def __init__(self, max_size: int = 256, ttl_seconds: int = 3600):
        """
        Args:
            max_size:    Maximum number of cached entries before LRU eviction.
            ttl_seconds: Time-to-live for each entry in seconds (default 1 hour).
        """
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._cache: OrderedDict[str, Tuple[Dict[str, Any], float]] = OrderedDict()
        self._lock = threading.Lock()

        # Counters for observability
        self._hits = 0
        self._misses = 0

    @staticmethod
    def _compute_key(file_bytes: bytes, filename: str) -> str:
        """Compute SHA-256 hash of file content + filename for cache key."""
        hasher = hashlib.sha256()
        hasher.update(file_bytes)
        hasher.update(filename.encode("utf-8"))
        return hasher.hexdigest()

    def get(self, file_bytes: bytes, filename: str) -> Optional[Dict[str, Any]]:
        """
        Look up cached extraction result.

        Returns:
            Cached result dict on hit (moves entry to most-recent position),
            None on miss or if TTL has expired.
        """
        key = self._compute_key(file_bytes, filename)
        with self._lock:
            if key in self._cache:
                result, timestamp = self._cache[key]
                if time.time() - timestamp <= self._ttl_seconds:
                    # Move to end (most recently used)
                    self._cache.move_to_end(key)
                    self._hits += 1
                    return result
                else:
                    # Expired — remove stale entry
                    del self._cache[key]
            self._misses += 1
            return None

    def put(self, file_bytes: bytes, filename: str, result: Dict[str, Any]) -> None:
        """
        Store extraction result in cache.
        Evicts oldest entry if cache is at max capacity.
        """
        key = self._compute_key(file_bytes, filename)
        with self._lock:
            if key in self._cache:
                # Update existing entry and move to end
                self._cache.move_to_end(key)
                self._cache[key] = (result, time.time())
            else:
                # Evict LRU entry if at capacity
                if len(self._cache) >= self._max_size:
                    self._cache.popitem(last=False)
                self._cache[key] = (result, time.time())

    def invalidate(self, file_bytes: bytes, filename: str) -> bool:
        """Remove a specific entry from cache. Returns True if entry existed."""
        key = self._compute_key(file_bytes, filename)
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        """Clear all cached entries and reset counters."""
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    def stats(self) -> Dict[str, Any]:
        """
        Return cache performance statistics.

        Returns:
            Dict with hits, misses, hit_rate, size, max_size, ttl_seconds.
        """
        with self._lock:
            total = self._hits + self._misses
            hit_rate = (self._hits / total * 100) if total > 0 else 0.0
            return {
                "hits": self._hits,
                "misses": self._misses,
                "total_lookups": total,
                "hit_rate_pct": round(hit_rate, 2),
                "current_size": len(self._cache),
                "max_size": self._max_size,
                "ttl_seconds": self._ttl_seconds,
            }


# ── Global singleton instance ──────────────────────────────────────────────────
extraction_cache = ExtractionCache(max_size=256, ttl_seconds=3600)
