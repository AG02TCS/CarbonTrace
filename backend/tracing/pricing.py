"""
Gemini Model Pricing Table — Configurable cost estimation for token usage.

Used by LangfuseTracker.log_llm_generation() to calculate per-call cost_usd.
Pricing is based on Google's published rates per 1M tokens.
"""

from typing import Dict, Any, Optional

# ── Configurable Pricing Table (per 1M tokens, USD) ─────────────────────────
# Update these values when Google publishes new pricing.
# Source: https://ai.google.dev/pricing
GEMINI_PRICING: Dict[str, Dict[str, float]] = {
    "gemini-3.5-flash": {
        "input_per_1m": 0.10,
        "output_per_1m": 0.40,
    },
    "gemini-3.5-flash-lite": {
        "input_per_1m": 0.075,
        "output_per_1m": 0.30,
    },
    "gemini-flash-lite-latest": {
        "input_per_1m": 0.075,
        "output_per_1m": 0.30,
    },
    "gemini-2.0-flash": {
        "input_per_1m": 0.10,
        "output_per_1m": 0.40,
    },
    "gemini-1.5-flash": {
        "input_per_1m": 0.075,
        "output_per_1m": 0.30,
    },
    "gemini-1.5-pro": {
        "input_per_1m": 1.25,
        "output_per_1m": 5.00,
    },
    "gemini-2.0-flash-lite": {
        "input_per_1m": 0.075,
        "output_per_1m": 0.30,
    },
}

# Fallback pricing for unknown models
DEFAULT_PRICING: Dict[str, float] = {
    "input_per_1m": 0.10,
    "output_per_1m": 0.40,
}


def estimate_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
) -> Dict[str, Any]:
    """
    Estimate the USD cost for a single Gemini API call.

    Args:
        model:         Gemini model name (e.g., "gemini-2.0-flash").
        input_tokens:  Number of input (prompt) tokens.
        output_tokens: Number of output (completion) tokens.

    Returns:
        Dict with input_cost, output_cost, total_cost (all in USD),
        and the pricing table used.
    """
    pricing = GEMINI_PRICING.get(model, DEFAULT_PRICING)

    input_cost = (input_tokens / 1_000_000) * pricing["input_per_1m"]
    output_cost = (output_tokens / 1_000_000) * pricing["output_per_1m"]
    total_cost = input_cost + output_cost

    return {
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "input_cost_usd": round(input_cost, 8),
        "output_cost_usd": round(output_cost, 8),
        "total_cost_usd": round(total_cost, 8),
        "pricing_source": "configured" if model in GEMINI_PRICING else "default_fallback",
    }


def get_pricing_table() -> Dict[str, Dict[str, float]]:
    """Return the full pricing table for display/API purposes."""
    return {**GEMINI_PRICING, "_default": DEFAULT_PRICING}
