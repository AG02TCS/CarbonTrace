"""
conftest.py — Shared pytest fixtures for the CBT-ERU test suite.

This module provides a session-scoped autouse fixture that ensures all
in-memory stores (packages_db, users_db, orgs_db, scorecard_cache,
extraction_cache) are fully cleared between every test, regardless of
which test file the test lives in.

This prevents cross-file state leakage between test modules that do not
define their own isolation fixtures (e.g. test_upload_and_extraction.py,
test_cost_tracking.py, test_audit.py).
"""

import sys
import os

# Isolate test database from development carbontrace.db
os.environ["SQLITE_DB_PATH"] = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_carbontrace.db"))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from main import packages_db
from auth.store import users_db, orgs_db
from database import clear_all_tables, seed_default_users_if_missing
from tracing.langfuse_tracker import LangfuseTracker
from verification.scorecard_cache import scorecard_cache
from parsers.extraction_cache import ExtractionCache


@pytest.fixture(autouse=True, scope="function")
def global_db_reset():
    """
    Global isolation fixture — runs before every test function in ALL test files.

    Clears:
    - packages_db (in-memory package store)
    - users_db (in-memory user store)
    - orgs_db (in-memory organization store)
    - scorecard_cache (in-memory scorecard cache)
    - LangfuseTracker cost data

    This prevents state from leaking between test files that lack their own
    isolation fixtures.
    """
    # ── SETUP: clear all stores before each test ──────────────────────────
    clear_all_tables()
    packages_db.clear()
    users_db.clear()
    orgs_db.clear()
    scorecard_cache.clear()
    LangfuseTracker.clear_cost_data()

    yield

    # ── TEARDOWN: clear again after each test and restore default seed users ──
    clear_all_tables()
    packages_db.clear()
    users_db.clear()
    orgs_db.clear()
    scorecard_cache.clear()
    LangfuseTracker.clear_cost_data()
    seed_default_users_if_missing()
