"""Tests for RAG multi-tenant cache isolation, overlapping chunking, and guardrails."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from rag.cbam_steel_rag import (
    SteelRegulatoryRAG,
    _UPLOADED_CHUNKS_BY_ORG,
    _QUERY_SYNTHESIS_CACHE,
    _split_overlapping_chunks,
)


def test_overlapping_chunking_preserves_full_page_text():
    long_text = "A" * 900 + "BOUNDARY_TOKEN" + "B" * 900
    chunks = _split_overlapping_chunks(long_text, chunk_size=1000, overlap=150)
    assert len(chunks) >= 2
    assert any("BOUNDARY_TOKEN" in c for c in chunks)
    assert chunks[-1].endswith("B" * 50)


def test_recursive_chunking_keeps_lines_intact():
    lines = [f"Line {i}: Net Mass = {1200 + i}.0 MT | Heat ID = HT-{1000 + i}" for i in range(40)]
    doc = "\n".join(lines)
    chunks = _split_overlapping_chunks(doc, chunk_size=500, overlap=80)
    assert len(chunks) > 1
    assert any("Line 10: Net Mass = 1210.0 MT | Heat ID = HT-1010" in c for c in chunks)


def test_rag_query_cache_is_tenant_isolated(monkeypatch):
    _UPLOADED_CHUNKS_BY_ORG.clear()
    _QUERY_SYNTHESIS_CACHE.clear()

    SteelRegulatoryRAG.index_uploaded_pages(
        org_id="org_alpha",
        package_id="pkg_alpha",
        filename="alpha_invoice.pdf",
        pages=[{"page_num": 1, "text": "Invoice net mass 500.0 MT heat HT-ALPHA-1"}],
    )
    SteelRegulatoryRAG.index_uploaded_pages(
        org_id="org_beta",
        package_id="pkg_beta",
        filename="beta_invoice.pdf",
        pages=[{"page_num": 1, "text": "Invoice net mass 900.0 MT heat HT-BETA-9"}],
    )

    monkeypatch.setattr(
        SteelRegulatoryRAG,
        "_call_gemini_api_direct",
        staticmethod(lambda prompt: ("Answer: " + ("HT-ALPHA-1" if "HT-ALPHA-1" in prompt else "HT-BETA-9"), "gemini-3.5-flash-lite", 10, 5)),
    )

    res_a = SteelRegulatoryRAG.query("What is the heat ID in my uploaded invoice?", org_id="org_alpha", package_id="pkg_alpha")
    res_b = SteelRegulatoryRAG.query("What is the heat ID in my uploaded invoice?", org_id="org_beta", package_id="pkg_beta")

    assert "HT-ALPHA-1" in res_a.answer
    assert "HT-BETA-9" in res_b.answer
    assert "HT-ALPHA-1" not in res_b.answer


def test_rag_cache_invalidation_on_org_upload():
    _QUERY_SYNTHESIS_CACHE.clear()
    _QUERY_SYNTHESIS_CACHE[("org_alpha", "all", "test query")] = ("stale", "gemini-3.5-flash-lite", 9999999999.0)
    _QUERY_SYNTHESIS_CACHE[("org_beta", "all", "test query")] = ("other", "gemini-3.5-flash-lite", 9999999999.0)

    SteelRegulatoryRAG.invalidate_org_cache("org_alpha")

    assert ("org_alpha", "all", "test query") not in _QUERY_SYNTHESIS_CACHE
    assert ("org_beta", "all", "test query") in _QUERY_SYNTHESIS_CACHE
