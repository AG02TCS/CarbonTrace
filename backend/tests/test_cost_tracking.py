"""
Tests for Langfuse token tracking, cost estimation, and cost summary API.
Verifies LLM generation logging, pricing calculation, cache metrics,
scorecard caching, and the /api/cost/summary endpoint.
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tracing.langfuse_tracker import LangfuseTracker
from tracing.pricing import estimate_cost, get_pricing_table, GEMINI_PRICING
from verification.scorecard_cache import ScorecardCache
from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


# ── Pricing Tests ───────────────────────────────────────────────────────────

def test_estimate_cost_known_model():
    """Cost estimation for a known model uses configured pricing."""
    result = estimate_cost("gemini-2.0-flash", input_tokens=1000, output_tokens=500)

    assert result["model"] == "gemini-2.0-flash"
    assert result["input_tokens"] == 1000
    assert result["output_tokens"] == 500
    assert result["total_tokens"] == 1500
    assert result["pricing_source"] == "configured"

    # Expected: input = (1000/1M) * $0.10 = $0.0001
    #           output = (500/1M) * $0.40 = $0.0002
    #           total = $0.0003
    assert result["input_cost_usd"] == round(0.0001, 8)
    assert result["output_cost_usd"] == round(0.0002, 8)
    assert result["total_cost_usd"] == round(0.0003, 8)


def test_estimate_cost_unknown_model_fallback():
    """Unknown model falls back to default pricing."""
    result = estimate_cost("gemini-99.0-ultra", input_tokens=2000, output_tokens=1000)
    assert result["pricing_source"] == "default_fallback"
    assert result["total_cost_usd"] > 0


def test_estimate_cost_zero_tokens():
    """Zero tokens (cache hit scenario) produces zero cost."""
    result = estimate_cost("gemini-2.0-flash", input_tokens=0, output_tokens=0)
    assert result["total_cost_usd"] == 0.0
    assert result["total_tokens"] == 0


def test_pricing_table_contains_expected_models():
    """Pricing table includes flash and pro models."""
    table = get_pricing_table()
    assert "gemini-2.0-flash" in table
    assert "gemini-1.5-flash" in table
    assert "_default" in table
    assert table["gemini-2.0-flash"]["input_per_1m"] == 0.10


# ── LangfuseTracker Generation Logging Tests ───────────────────────────────

def test_log_llm_generation_tracking():
    """log_llm_generation correctly accumulates token counts and costs."""
    LangfuseTracker.clear_cost_data()

    # Simulate 2 Gemini calls
    LangfuseTracker.log_llm_generation(
        model="gemini-2.0-flash",
        operation="document_extraction",
        input_tokens=500,
        output_tokens=200,
        cache_status="MISS",
    )
    LangfuseTracker.log_llm_generation(
        model="gemini-2.0-flash",
        operation="rag_synthesis",
        input_tokens=1000,
        output_tokens=400,
        cache_status="MISS",
    )

    summary = LangfuseTracker.get_cost_summary()
    assert summary["total_llm_calls"] == 2
    assert summary["total_input_tokens"] == 1500
    assert summary["total_output_tokens"] == 600
    assert summary["total_tokens"] == 2100
    assert summary["estimated_total_cost_usd"] > 0


def test_log_llm_generation_cache_hit():
    """Cache hit logs zero tokens and zero cost."""
    LangfuseTracker.clear_cost_data()

    LangfuseTracker.log_llm_generation(
        model="gemini-2.0-flash",
        operation="document_extraction",
        input_tokens=0,
        output_tokens=0,
        cache_status="HIT",
    )

    summary = LangfuseTracker.get_cost_summary()
    assert summary["total_llm_calls"] == 1
    assert summary["total_tokens"] == 0
    assert summary["estimated_total_cost_usd"] == 0.0
    assert summary["cache_hits"] >= 1


def test_cost_summary_by_operation_breakdown():
    """Cost summary breaks down by operation type."""
    LangfuseTracker.clear_cost_data()

    LangfuseTracker.log_llm_generation(
        model="gemini-2.0-flash", operation="document_extraction",
        input_tokens=300, output_tokens=100, cache_status="MISS",
    )
    LangfuseTracker.log_llm_generation(
        model="gemini-1.5-flash", operation="rag_synthesis",
        input_tokens=800, output_tokens=350, cache_status="MISS",
    )

    summary = LangfuseTracker.get_cost_summary()
    assert "document_extraction" in summary["by_operation"]
    assert "rag_synthesis" in summary["by_operation"]
    assert summary["by_operation"]["document_extraction"]["calls"] == 1
    assert summary["by_operation"]["rag_synthesis"]["calls"] == 1


def test_cost_summary_by_model_breakdown():
    """Cost summary breaks down by model."""
    LangfuseTracker.clear_cost_data()

    LangfuseTracker.log_llm_generation(
        model="gemini-2.0-flash", operation="document_extraction",
        input_tokens=500, output_tokens=200, cache_status="MISS",
    )
    LangfuseTracker.log_llm_generation(
        model="gemini-1.5-flash", operation="rag_synthesis",
        input_tokens=600, output_tokens=300, cache_status="MISS",
    )

    summary = LangfuseTracker.get_cost_summary()
    assert "gemini-2.0-flash" in summary["by_model"]
    assert "gemini-1.5-flash" in summary["by_model"]


# ── Scorecard Cache Tests ──────────────────────────────────────────────────

def test_scorecard_cache_miss_then_hit():
    """Scorecard cache returns None on miss, cached value on hit."""
    cache = ScorecardCache()
    assert cache.get("pkg_test_1") is None

    fake_scorecard = {"overall_score": 85, "readiness_status": "CONDITIONAL_PASS"}
    cache.put("pkg_test_1", fake_scorecard)

    result = cache.get("pkg_test_1")
    assert result is not None
    assert result["overall_score"] == 85


def test_scorecard_cache_invalidation():
    """Invalidation removes a specific package's cached scorecard."""
    cache = ScorecardCache()
    cache.put("pkg_a", {"score": 90})
    cache.put("pkg_b", {"score": 50})

    assert cache.invalidate("pkg_a") is True
    assert cache.get("pkg_a") is None
    assert cache.get("pkg_b") is not None


def test_scorecard_cache_stats():
    """Stats correctly track hits and misses."""
    cache = ScorecardCache()
    cache.get("miss_1")  # miss
    cache.put("hit_1", {"score": 95})
    cache.get("hit_1")  # hit
    cache.get("hit_1")  # hit

    stats = cache.stats()
    assert stats["hits"] == 2
    assert stats["misses"] == 1
    assert stats["hit_rate_pct"] == round(2/3 * 100, 2)


# ── API Endpoint Test ──────────────────────────────────────────────────────

def test_cost_summary_api_endpoint():
    """GET /api/cost/summary returns structured cost data."""
    # Register and get token
    reg = client.post("/api/auth/register", json={
        "name": "Cost Tester",
        "email": "cost_tester@steel.com",
        "password": "Password123!",
        "organization_name": "Cost Org"
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/cost/summary", headers=headers)
    assert response.status_code == 200

    data = response.json()
    assert "total_llm_calls" in data
    assert "total_tokens" in data
    assert "estimated_total_cost_usd" in data
    assert "cache_hit_rate_pct" in data
    assert "extraction_cache" in data
    assert "scorecard_cache" in data
    assert "pricing_table" in data
    assert "by_operation" in data
    assert "by_model" in data
