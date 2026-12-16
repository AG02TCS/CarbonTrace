import os
import sys
import datetime
import uuid
from typing import List, Dict, Any, Optional, Callable
from functools import wraps

import config
from models.schemas import TraceLog
from tracing.pricing import estimate_cost

# Ensure env vars are set for Langfuse SDK
if config.LANGFUSE_PUBLIC_KEY and config.LANGFUSE_PUBLIC_KEY != "pk-lf-your_public_key_here":
    os.environ["LANGFUSE_PUBLIC_KEY"] = config.LANGFUSE_PUBLIC_KEY
if config.LANGFUSE_SECRET_KEY and config.LANGFUSE_SECRET_KEY != "sk-lf-your_secret_key_here":
    os.environ["LANGFUSE_SECRET_KEY"] = config.LANGFUSE_SECRET_KEY
if config.LANGFUSE_HOST:
    os.environ["LANGFUSE_HOST"] = config.LANGFUSE_HOST
    os.environ["LANGFUSE_BASE_URL"] = config.LANGFUSE_HOST

# Initialize Langfuse Client following SDK best practices
try:
    from langfuse import Langfuse, observe as _observe
    try:
        from langfuse import langfuse_context
    except ImportError:
        langfuse_context = None

    if (
        config.LANGFUSE_PUBLIC_KEY
        and config.LANGFUSE_PUBLIC_KEY != "pk-lf-your_public_key_here"
        and config.LANGFUSE_SECRET_KEY
        and config.LANGFUSE_SECRET_KEY != "sk-lf-your_secret_key_here"
    ):
        langfuse_client = Langfuse(
            public_key=config.LANGFUSE_PUBLIC_KEY,
            secret_key=config.LANGFUSE_SECRET_KEY,
            host=config.LANGFUSE_HOST
        )
        HAS_LANGFUSE_SDK = True
    else:
        langfuse_client = None
        HAS_LANGFUSE_SDK = True  # SDK is present even if cloud credentials are empty
except Exception as e:
    print(f"[Langfuse Init Note]: {e}", file=sys.stderr)
    langfuse_client = None
    HAS_LANGFUSE_SDK = False
    _observe = None
    langfuse_context = None

# Fallback observe decorator when SDK is not configured
def observe(*args, **kwargs):
    """
    Decorator for tracing functions with Langfuse.
    If Langfuse is active, delegates to langfuse.decorators.observe.
    Otherwise, returns the function unaltered.
    """
    if HAS_LANGFUSE_SDK and _observe is not None:
        return _observe(*args, **kwargs)
    
    # If used without parenthesised args: @observe
    if len(args) == 1 and callable(args[0]):
        func = args[0]
        @wraps(func)
        def wrapper(*f_args, **f_kwargs):
            return func(*f_args, **f_kwargs)
        return wrapper

    # If used with keyword args: @observe(name="...", as_type="...")
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*f_args, **f_kwargs):
            return func(*f_args, **f_kwargs)
        return wrapper
    return decorator


class LangfuseTracker:
    _traces: List[TraceLog] = []

    # ── LLM Generation Tracking (Token & Cost) ────────────────────────────
    _llm_generations: List[Dict[str, Any]] = []
    _total_input_tokens: int = 0
    _total_output_tokens: int = 0
    _total_cost_usd: float = 0.0
    _generation_count: int = 0
    _cache_hits: int = 0
    _cache_misses: int = 0

    @classmethod
    def log_llm_generation(
        cls,
        model: str,
        operation: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cache_status: str = "MISS",
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Log a single LLM generation call with token usage and cost estimation.

        Args:
            model:         Gemini model name (e.g., "gemini-2.0-flash").
            operation:     Operation type (e.g., "document_extraction", "rag_synthesis").
            input_tokens:  Input (prompt) token count from Gemini response metadata.
            output_tokens: Output (completion) token count from Gemini response metadata.
            cache_status:  "HIT" if result came from cache, "MISS" if Gemini was called.
            session_id:    Optional Langfuse session ID.
            metadata:      Optional extra metadata dict.

        Returns:
            Dict with generation details including cost breakdown.
        """
        # Calculate cost
        cost_info = estimate_cost(model, input_tokens, output_tokens)

        # Update cumulative counters
        cls._generation_count += 1
        cls._total_input_tokens += input_tokens
        cls._total_output_tokens += output_tokens
        cls._total_cost_usd += cost_info["total_cost_usd"]

        if cache_status == "HIT":
            cls._cache_hits += 1
        else:
            cls._cache_misses += 1

        generation_log = {
            "generation_id": f"gen-{uuid.uuid4().hex[:8]}",
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "model": model,
            "operation": operation,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "cost_usd": cost_info["total_cost_usd"],
            "cache_status": cache_status,
            "pricing_source": cost_info["pricing_source"],
        }
        if metadata:
            generation_log["metadata"] = metadata

        cls._llm_generations.append(generation_log)

        # Send to Langfuse Cloud as a generation span
        if HAS_LANGFUSE_SDK and langfuse_client and hasattr(langfuse_client, "trace"):
            try:
                trace_obj = langfuse_client.trace(
                    name=f"CBAM-LLM-{operation}",
                    user_id="cbam-auditor-system",
                    session_id=session_id or "cost-tracking",
                    tags=["cbam_steel_compliance", "cost_monitoring", "v1.0.0"],
                    metadata={"cache_status": cache_status, "operation": operation},
                )
                if hasattr(trace_obj, "generation"):
                    gen_kwargs = {
                        "name": f"Gemini-{operation}",
                        "model": model,
                        "input": metadata.get("prompt_preview", "N/A") if metadata else "N/A",
                        "output": metadata.get("response_preview", "N/A") if metadata else "N/A",
                        "metadata": {
                            "cache_status": cache_status,
                            "pricing_source": cost_info["pricing_source"],
                        },
                    }
                    # Only set usage if we have actual token data
                    if input_tokens > 0 or output_tokens > 0:
                        gen_kwargs["usage"] = {
                            "input": input_tokens,
                            "output": output_tokens,
                            "total": input_tokens + output_tokens,
                            "unit": "TOKENS",
                        }
                    # Only set model_parameters if cost is available
                    if cost_info["total_cost_usd"] > 0:
                        gen_kwargs["metadata"]["cost_usd"] = cost_info["total_cost_usd"]

                    trace_obj.generation(**gen_kwargs)

                langfuse_client.flush()
            except Exception as e:
                print(f"[Langfuse Generation Log Note]: {e}", file=sys.stderr)

        return generation_log

    @classmethod
    def log_cache_event(cls, cache_type: str, status: str, key_preview: str = "") -> None:
        """Log a cache hit/miss event for observability."""
        if status == "HIT":
            cls._cache_hits += 1
        else:
            cls._cache_misses += 1

        if HAS_LANGFUSE_SDK and langfuse_client:
            try:
                langfuse_client.trace(
                    name=f"Cache-{cache_type}-{status}",
                    tags=["cache_monitoring", cache_type.lower()],
                    metadata={"cache_type": cache_type, "status": status, "key": key_preview[:16]},
                )
            except Exception:
                pass

    @classmethod
    def get_cost_summary(cls) -> Dict[str, Any]:
        """
        Return comprehensive cost and token usage summary.

        Returns:
            Dict with total calls, tokens (input/output/total), estimated cost,
            cache performance, and per-operation breakdown.
        """
        total_cache = cls._cache_hits + cls._cache_misses
        cache_hit_rate = (cls._cache_hits / total_cache * 100) if total_cache > 0 else 0.0

        # Per-operation breakdown
        op_breakdown: Dict[str, Dict[str, Any]] = {}
        for gen in cls._llm_generations:
            op = gen.get("operation", "unknown")
            if op not in op_breakdown:
                op_breakdown[op] = {
                    "calls": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "cost_usd": 0.0,
                    "cache_hits": 0,
                    "cache_misses": 0,
                }
            entry = op_breakdown[op]
            entry["calls"] += 1
            entry["input_tokens"] += gen.get("input_tokens", 0)
            entry["output_tokens"] += gen.get("output_tokens", 0)
            entry["total_tokens"] += gen.get("total_tokens", 0)
            entry["cost_usd"] = round(entry["cost_usd"] + gen.get("cost_usd", 0.0), 8)
            if gen.get("cache_status") == "HIT":
                entry["cache_hits"] += 1
            else:
                entry["cache_misses"] += 1

        # Per-model breakdown
        model_breakdown: Dict[str, Dict[str, Any]] = {}
        for gen in cls._llm_generations:
            model = gen.get("model", "unknown")
            if model not in model_breakdown:
                model_breakdown[model] = {
                    "calls": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost_usd": 0.0,
                }
            entry = model_breakdown[model]
            entry["calls"] += 1
            entry["input_tokens"] += gen.get("input_tokens", 0)
            entry["output_tokens"] += gen.get("output_tokens", 0)
            entry["cost_usd"] = round(entry["cost_usd"] + gen.get("cost_usd", 0.0), 8)

        return {
            "total_llm_calls": cls._generation_count,
            "total_input_tokens": cls._total_input_tokens,
            "total_output_tokens": cls._total_output_tokens,
            "total_tokens": cls._total_input_tokens + cls._total_output_tokens,
            "estimated_total_cost_usd": round(cls._total_cost_usd, 6),
            "cache_hits": cls._cache_hits,
            "cache_misses": cls._cache_misses,
            "cache_hit_rate_pct": round(cache_hit_rate, 2),
            "by_operation": op_breakdown,
            "by_model": model_breakdown,
            "generations": cls._llm_generations[-50:],  # Last 50 generations for display
        }

    @classmethod
    def log_event(
        cls,
        event_type: str,
        tool_name: str,
        input_params: Dict[str, Any],
        output_summary: str,
        latency_ms: int = 0,
        tags: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = "cbam-auditor-system"
    ) -> TraceLog:
        """
        Logs event locally and sends rich structured trace to Langfuse Cloud.
        Follows Langfuse best practices:
        - Descriptive trace names & metadata tags
        - Explicit input/output scoping
        - Session & user cost/performance tracking
        """
        trace_id = f"tr-{uuid.uuid4().hex[:8]}"
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        trace = TraceLog(
            trace_id=trace_id,
            timestamp=timestamp,
            event_type=event_type,
            tool_name=tool_name,
            input_params=input_params,
            output_summary=output_summary,
            latency_ms=latency_ms,
            status="SUCCESS"
        )
        cls._traces.append(trace)

        if HAS_LANGFUSE_SDK and langfuse_client:
            try:
                event_tags = ["cbam_steel_compliance", "v1.0.0"]
                if tags:
                    event_tags.extend(tags)

                if hasattr(langfuse_client, "create_event"):
                    meta = {
                        "user_id": user_id,
                        "session_id": session_id or f"session-{package_id_from_params(input_params)}",
                        "tool_name": tool_name,
                        "latency_ms": latency_ms,
                        "environment": "production"
                    }
                    if tags:
                        meta["tags"] = event_tags
                    langfuse_client.create_event(
                        name=f"CBAM-{event_type}",
                        input=input_params,
                        output=output_summary,
                        metadata=meta
                    )
                elif hasattr(langfuse_client, "trace"):
                    trace_obj = langfuse_client.trace(
                        id=trace_id,
                        name=f"CBAM-{event_type}",
                        user_id=user_id,
                        session_id=session_id or f"session-{package_id_from_params(input_params)}",
                        tags=event_tags,
                        input=input_params,
                        output=output_summary,
                        metadata={
                            "tool_name": tool_name,
                            "latency_ms": latency_ms,
                            "environment": "production"
                        }
                    )
                    if hasattr(trace_obj, "span"):
                        trace_obj.span(
                            name=tool_name,
                            input=input_params,
                            output={"summary": output_summary, "latency_ms": latency_ms},
                            metadata={"framework": "LangGraph/FastAPI"}
                        )

                langfuse_client.flush()
            except Exception as e:
                print(f"[Langfuse Cloud Logging Note]: {e}", file=sys.stderr)

        return trace

    @classmethod
    def get_all_traces(cls) -> List[TraceLog]:
        return cls._traces

    @classmethod
    def flush(cls):
        """Flushes queued traces to Langfuse Cloud."""
        if HAS_LANGFUSE_SDK and langfuse_client:
            try:
                langfuse_client.flush()
            except Exception as e:
                print(f"[Langfuse Flush Note]: {e}", file=sys.stderr)

    @classmethod
    def clear(cls):
        cls._traces = []

    @classmethod
    def clear_cost_data(cls):
        """Reset all cost tracking data (useful for testing)."""
        cls._llm_generations = []
        cls._total_input_tokens = 0
        cls._total_output_tokens = 0
        cls._total_cost_usd = 0.0
        cls._generation_count = 0
        cls._cache_hits = 0
        cls._cache_misses = 0


def package_id_from_params(params: Dict[str, Any]) -> str:
    if "package_id" in params:
        return str(params["package_id"])
    if "query" in params:
        return "rag-query"
    return "default"
