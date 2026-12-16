"""
Scorecard Cache — In-memory cache for audit readiness scorecards.

Eliminates redundant LangGraph audit re-runs by caching scorecards per package_id.
Automatically invalidated when package state changes (upload, review, reset).
"""

import threading
from typing import Dict, Optional, Any


class ScorecardCache:
    """
    Thread-safe cache mapping package_id → ReadinessScorecard.

    The cache is invalidated per-package when the package state changes:
    - New upload / re-upload
    - Human review action
    - Review reset

    PDF generation and list endpoints should read from cache instead of
    re-running the full audit workflow.
    """

    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def get(self, package_id: str) -> Optional[Any]:
        """
        Retrieve cached scorecard for a package.

        Returns:
            ReadinessScorecard on cache hit, None on miss.
        """
        with self._lock:
            if package_id in self._cache:
                self._hits += 1
                return self._cache[package_id]
            self._misses += 1
            return None

    def put(self, package_id: str, scorecard: Any) -> None:
        """Store or update a scorecard in cache."""
        with self._lock:
            self._cache[package_id] = scorecard

    def invalidate(self, package_id: str) -> bool:
        """
        Remove a specific package's scorecard from cache.
        Returns True if entry existed and was removed.
        """
        with self._lock:
            if package_id in self._cache:
                del self._cache[package_id]
                return True
            return False

    def clear(self) -> None:
        """Clear all cached scorecards and reset counters."""
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    def stats(self) -> Dict[str, Any]:
        """Return cache performance statistics."""
        with self._lock:
            total = self._hits + self._misses
            hit_rate = (self._hits / total * 100) if total > 0 else 0.0
            return {
                "hits": self._hits,
                "misses": self._misses,
                "total_lookups": total,
                "hit_rate_pct": round(hit_rate, 2),
                "cached_packages": len(self._cache),
            }


# ── Global singleton instance ──────────────────────────────────────────────────
scorecard_cache = ScorecardCache()
