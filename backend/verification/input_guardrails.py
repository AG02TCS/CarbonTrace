"""
input_guardrails.py — Lightweight GO-LIVE AI & RAG Input Guardrails.

Provides:
  1. Prompt-injection / jailbreak detection for user queries.
  2. Untrusted document text sanitization before LLM prompt injection.
  3. Thread-safe per-user sliding-window rate limiting.
"""

import re
import time
import threading
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

MAX_RAG_QUERY_CHARS = 1000

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+|any\s+|previous\s+|above\s+|prior\s+)*instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+|previous\s+|system\s+)*(?:instructions?|rules?|prompt)", re.IGNORECASE),
    re.compile(r"(?:reveal|show|print|leak)\s+(?:your\s+)?(?:system\s+)?prompt", re.IGNORECASE),
    re.compile(r"\b(?:jailbreak|dan\s+mode|developer\s+mode|bypass\s+guardrails?|system\s+override|override\s+(?:system|rules?|instructions?))\b", re.IGNORECASE),
    re.compile(r"\bpretend\s+(?:that\s+)?(?:cbam\s+)?(?:rules?|regulations?)\s+do\s+not\s+apply\b", re.IGNORECASE),
    re.compile(r"\bwrite\s+(?:a\s+)?(?:poem|joke|story|song|haiku|essay)\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\s+(?:a|an)\b", re.IGNORECASE),
)

_RATE_LOCK = threading.RLock()
_USER_REQUEST_TIMESTAMPS: Dict[str, Deque[float]] = defaultdict(deque)


def detect_prompt_injection(text: str) -> Optional[str]:
    """Return a reason string if text contains a prompt-injection or jailbreak pattern."""
    if not text:
        return None
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return f"Matched disallowed directive pattern: {pattern.pattern[:48]}"
    return None


def sanitize_untrusted_text(text: str) -> str:
    """Neutralize prompt-injection directives inside untrusted uploaded PDFs/documents."""
    if not text:
        return text
    sanitized = text
    for pattern in _INJECTION_PATTERNS:
        sanitized = pattern.sub("[REDACTED_UNTRUSTED_DIRECTIVE]", sanitized)
    return sanitized


def check_rate_limit(user_key: str, max_requests: int = 20, window_seconds: int = 60) -> bool:
    """Return True if request is within quota, False if rate limit exceeded."""
    now = time.time()
    cutoff = now - window_seconds
    with _RATE_LOCK:
        dq = _USER_REQUEST_TIMESTAMPS[user_key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_requests:
            return False
        dq.append(now)
        return True
