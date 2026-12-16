"""
Tests for the SHA-256 content-based extraction cache.
Verifies cache hit/miss behavior, LRU eviction, TTL expiry, and statistics.
"""
import sys
import os
import time
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from parsers.extraction_cache import ExtractionCache


def test_cache_miss_then_hit():
    """First lookup is a miss, second (after put) is a hit."""
    cache = ExtractionCache(max_size=10, ttl_seconds=60)
    content = b"Test PDF content for supplier declaration"
    filename = "supplier_dec.pdf"
    result = {"doc_type": "supplier_declaration", "quantity_mt": {"value": "1250.0 MT"}}

    # Miss
    assert cache.get(content, filename) is None

    # Put
    cache.put(content, filename, result)

    # Hit
    cached = cache.get(content, filename)
    assert cached is not None
    assert cached["doc_type"] == "supplier_declaration"
    assert cached["quantity_mt"]["value"] == "1250.0 MT"


def test_cache_different_content_different_key():
    """Different content bytes produce different cache keys (no collision)."""
    cache = ExtractionCache(max_size=10, ttl_seconds=60)
    content_a = b"Invoice content A"
    content_b = b"Invoice content B"
    filename = "invoice.pdf"

    cache.put(content_a, filename, {"doc_type": "invoice_a"})
    cache.put(content_b, filename, {"doc_type": "invoice_b"})

    assert cache.get(content_a, filename)["doc_type"] == "invoice_a"
    assert cache.get(content_b, filename)["doc_type"] == "invoice_b"


def test_cache_same_content_different_filename():
    """Same content but different filenames produce different cache keys."""
    cache = ExtractionCache(max_size=10, ttl_seconds=60)
    content = b"Same binary content"

    cache.put(content, "file_a.pdf", {"doc_type": "type_a"})
    cache.put(content, "file_b.pdf", {"doc_type": "type_b"})

    assert cache.get(content, "file_a.pdf")["doc_type"] == "type_a"
    assert cache.get(content, "file_b.pdf")["doc_type"] == "type_b"


def test_cache_ttl_expiry():
    """Entries older than TTL are expired and return None."""
    cache = ExtractionCache(max_size=10, ttl_seconds=1)  # 1 second TTL
    content = b"Short-lived content"
    filename = "ephemeral.pdf"

    cache.put(content, filename, {"doc_type": "temp"})
    assert cache.get(content, filename) is not None

    time.sleep(1.5)  # Wait for TTL to expire
    assert cache.get(content, filename) is None


def test_cache_lru_eviction():
    """When cache is full, oldest (LRU) entry is evicted."""
    cache = ExtractionCache(max_size=3, ttl_seconds=60)

    cache.put(b"c1", "f1.pdf", {"id": 1})
    cache.put(b"c2", "f2.pdf", {"id": 2})
    cache.put(b"c3", "f3.pdf", {"id": 3})

    # All three should be present
    assert cache.get(b"c1", "f1.pdf") is not None
    assert cache.get(b"c2", "f2.pdf") is not None
    assert cache.get(b"c3", "f3.pdf") is not None

    # Adding a 4th entry should evict the LRU (f1 was last accessed earliest)
    # Note: After the gets above, access order is f1, f2, f3 → f1 is still LRU since
    # get() moves to end. Actually after gets: f2 was second, f3 was third,
    # f1 accessed first so moved to end first, then f2 moved to end, then f3 moved to end.
    # Order after all gets: f1 → f2 → f3 (most recent last)
    # Actually let's re-access f1 to make f2 the LRU:
    cache.get(b"c1", "f1.pdf")  # f1 is now most recent
    # Order: f2 → f3 → f1

    cache.put(b"c4", "f4.pdf", {"id": 4})  # Evicts f2 (LRU)

    assert cache.get(b"c2", "f2.pdf") is None  # Evicted
    assert cache.get(b"c1", "f1.pdf") is not None  # Still present
    assert cache.get(b"c3", "f3.pdf") is not None
    assert cache.get(b"c4", "f4.pdf") is not None


def test_cache_stats():
    """Stats correctly track hits, misses, and hit rate."""
    cache = ExtractionCache(max_size=10, ttl_seconds=60)
    content = b"Stats test content"
    filename = "stats.pdf"

    # 1 miss
    cache.get(content, filename)

    # 1 put + 2 hits
    cache.put(content, filename, {"doc_type": "test"})
    cache.get(content, filename)
    cache.get(content, filename)

    stats = cache.stats()
    assert stats["hits"] == 2
    assert stats["misses"] == 1
    assert stats["total_lookups"] == 3
    assert stats["hit_rate_pct"] == round(2/3 * 100, 2)
    assert stats["current_size"] == 1
    assert stats["max_size"] == 10


def test_cache_invalidate():
    """Invalidation removes specific entries."""
    cache = ExtractionCache(max_size=10, ttl_seconds=60)
    content = b"Invalidation test"
    filename = "inv.pdf"

    cache.put(content, filename, {"doc_type": "test"})
    assert cache.get(content, filename) is not None

    removed = cache.invalidate(content, filename)
    assert removed is True
    assert cache.get(content, filename) is None

    # Invalidating non-existent entry returns False
    assert cache.invalidate(b"nonexistent", "none.pdf") is False


def test_cache_clear():
    """Clear removes all entries and resets counters."""
    cache = ExtractionCache(max_size=10, ttl_seconds=60)
    cache.put(b"c1", "f1.pdf", {"id": 1})
    cache.put(b"c2", "f2.pdf", {"id": 2})
    cache.get(b"c1", "f1.pdf")  # 1 hit

    cache.clear()
    stats = cache.stats()
    assert stats["current_size"] == 0
    assert stats["hits"] == 0
    assert stats["misses"] == 0
