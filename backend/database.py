"""
database.py — SQLite Persistence Layer for CarbonTrace CBAM Platform.

Provides durable, thread-safe storage for:
- Organizations (orgs_db)
- Users & Role-Based Access Control (users_db)
- Steel CBAM Compliance Packages (packages_db)
- Audit Readiness Scorecards & Findings (scorecards_db)
- Human-in-the-Loop Review Audit Logs (human_reviews_db)

Provides dict-like MutableMapping wrappers for users_db, orgs_db, and packages_db
to ensure 100% backward-compatibility with all existing FastAPI routes and test suites.
"""

import os
import json
import sqlite3
import threading
import time
from typing import Dict, List, Optional, Any, Iterator
from collections.abc import MutableMapping

import config
from models.auth_schemas import UserRole, UserResponse
from models.schemas import SteelCBAMPackage, ReadinessScorecard

try:
    import psycopg
    from psycopg.rows import dict_row
    HAS_PSYCOPG = True
except Exception:
    psycopg = None
    dict_row = None
    HAS_PSYCOPG = False


def get_database_url() -> Optional[str]:
    """Returns PostgreSQL URL from VCAP_SERVICES or DATABASE_URL when SQLITE_DB_PATH is not forced."""
    if os.getenv("SQLITE_DB_PATH"):
        return None
    vcap_raw = os.getenv("VCAP_SERVICES", "")
    if vcap_raw:
        try:
            vcap = json.loads(vcap_raw)
            for key in ("postgresql-db", "postgresql"):
                entries = vcap.get(key) or []
                if entries and isinstance(entries, list):
                    uri = (entries[0].get("credentials") or {}).get("uri")
                    if uri:
                        return uri
        except Exception:
            pass
    url = (os.getenv("DATABASE_URL") or "").strip()
    if url.startswith(("postgresql://", "postgres://")):
        return url
    return None


def is_postgres_active() -> bool:
    return bool(HAS_PSYCOPG and get_database_url())


def get_db_path() -> str:
    """Returns SQLite database path (configurable via SQLITE_DB_PATH env)."""
    return os.getenv("SQLITE_DB_PATH", os.path.join(os.path.dirname(__file__), "carbontrace.db"))


_lock = threading.RLock()


class _PgCompatConnection:
    """Thin psycopg wrapper matching sqlite3.Connection execute/executemany/context semantics."""

    def __init__(self, conn):
        self._conn = conn

    @staticmethod
    def _translate_sql(sql: str) -> str:
        s = sql.replace("datetime('now')", "CURRENT_TIMESTAMP")
        if "INSERT OR IGNORE INTO" in s:
            s = s.replace("INSERT OR IGNORE INTO", "INSERT INTO")
            if "ON CONFLICT" not in s.upper():
                s = s.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
        return s.replace("?", "%s")

    def execute(self, sql: str, params: tuple = ()):
        return self._conn.execute(self._translate_sql(sql), params)

    def executemany(self, sql: str, seq):
        with self._conn.cursor() as cur:
            cur.executemany(self._translate_sql(sql), seq)
            return cur

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        return False

    def close(self):
        self._conn.close()


def get_db_connection():
    """Creates a thread-safe PostgreSQL (when DATABASE_URL is set) or SQLite connection."""
    pg_url = get_database_url()
    if pg_url and HAS_PSYCOPG:
        conn = psycopg.connect(pg_url, row_factory=dict_row)
        return _PgCompatConnection(conn)

    conn = sqlite3.connect(get_db_path(), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


_PG_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS organizations (
        org_id TEXT PRIMARY KEY,
        org_name TEXT UNIQUE NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        org_id TEXT NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
        org_name TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS packages (
        package_id TEXT PRIMARY KEY,
        package_name TEXT NOT NULL,
        supplier_name TEXT NOT NULL,
        cn_code TEXT NOT NULL,
        org_id TEXT NOT NULL,
        uploaded_by TEXT,
        package_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scorecards (
        package_id TEXT PRIMARY KEY REFERENCES packages(package_id) ON DELETE CASCADE,
        overall_score INTEGER,
        risk_level TEXT,
        scorecard_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS human_reviews (
        id SERIAL PRIMARY KEY,
        package_id TEXT NOT NULL REFERENCES packages(package_id) ON DELETE CASCADE,
        reviewer_id TEXT NOT NULL,
        reviewer_email TEXT NOT NULL,
        role TEXT NOT NULL,
        action TEXT NOT NULL,
        comments TEXT NOT NULL,
        triggers_json TEXT NOT NULL,
        reviewed_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sbpa_workflows (
        package_id TEXT PRIMARY KEY REFERENCES packages(package_id) ON DELETE CASCADE,
        workflow_instance_id TEXT NOT NULL,
        definition_id TEXT NOT NULL,
        reviewer_email TEXT NOT NULL,
        status TEXT NOT NULL,
        decision TEXT,
        comments TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS dox_documents (
        file_hash TEXT PRIMARY KEY,
        job_id TEXT NOT NULL,
        filename TEXT NOT NULL,
        schema_name TEXT NOT NULL,
        pages_json TEXT NOT NULL,
        extraction_json TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rag_embeddings (
        chunk_id TEXT NOT NULL,
        org_id TEXT NOT NULL,
        content_hash TEXT NOT NULL,
        model TEXT NOT NULL,
        embedding_blob BYTEA NOT NULL,
        dim INTEGER NOT NULL,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (chunk_id, org_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
    "CREATE INDEX IF NOT EXISTS idx_users_org ON users(org_id)",
    "CREATE INDEX IF NOT EXISTS idx_packages_org ON packages(org_id)",
    "CREATE INDEX IF NOT EXISTS idx_rag_embeddings_org ON rag_embeddings(org_id)",
)


def init_db():
    """Initializes PostgreSQL or SQLite database schema and tables if they do not exist."""
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                if isinstance(conn, _PgCompatConnection):
                    for stmt in _PG_SCHEMA_STATEMENTS:
                        conn.execute(stmt)
                else:
                    conn.executescript("""
                    CREATE TABLE IF NOT EXISTS organizations (
                        org_id TEXT PRIMARY KEY,
                        org_name TEXT UNIQUE NOT NULL,
                        created_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS users (
                        user_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        email TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        role TEXT NOT NULL,
                        org_id TEXT NOT NULL,
                        org_name TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS packages (
                        package_id TEXT PRIMARY KEY,
                        package_name TEXT NOT NULL,
                        supplier_name TEXT NOT NULL,
                        cn_code TEXT NOT NULL,
                        org_id TEXT NOT NULL,
                        uploaded_by TEXT,
                        package_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS scorecards (
                        package_id TEXT PRIMARY KEY,
                        overall_score INTEGER,
                        risk_level TEXT,
                        scorecard_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        FOREIGN KEY (package_id) REFERENCES packages(package_id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS human_reviews (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        package_id TEXT NOT NULL,
                        reviewer_id TEXT NOT NULL,
                        reviewer_email TEXT NOT NULL,
                        role TEXT NOT NULL,
                        action TEXT NOT NULL,
                        comments TEXT NOT NULL,
                        triggers_json TEXT NOT NULL,
                        reviewed_at TEXT NOT NULL,
                        FOREIGN KEY (package_id) REFERENCES packages(package_id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS sbpa_workflows (
                        package_id TEXT PRIMARY KEY,
                        workflow_instance_id TEXT NOT NULL,
                        definition_id TEXT NOT NULL,
                        reviewer_email TEXT NOT NULL,
                        status TEXT NOT NULL,
                        decision TEXT,
                        comments TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        FOREIGN KEY (package_id) REFERENCES packages(package_id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS dox_documents (
                        file_hash TEXT PRIMARY KEY,
                        job_id TEXT NOT NULL,
                        filename TEXT NOT NULL,
                        schema_name TEXT NOT NULL,
                        pages_json TEXT NOT NULL,
                        extraction_json TEXT,
                        created_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS rag_embeddings (
                        chunk_id TEXT NOT NULL,
                        org_id TEXT NOT NULL,
                        content_hash TEXT NOT NULL,
                        model TEXT NOT NULL,
                        embedding_blob BLOB NOT NULL,
                        dim INTEGER NOT NULL,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (chunk_id, org_id)
                    );

                    CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
                    CREATE INDEX IF NOT EXISTS idx_users_org ON users(org_id);
                    CREATE INDEX IF NOT EXISTS idx_packages_org ON packages(org_id);
                    CREATE INDEX IF NOT EXISTS idx_rag_embeddings_org ON rag_embeddings(org_id);
                """)
        finally:
            conn.close()
        
        # Ensure default admin and compliance officer accounts are seeded
        seed_default_users_if_missing()


def seed_default_users_if_missing():
    """
    Guarantees that default administrative (admin@gmail.com / admin123) and
    compliance officer (aritra@gmail.com / password123) credentials exist
    persistently in SQLite. Auto-restores them if ever missing.
    """
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                # 1. Seed default orgs
                conn.execute("""
                    INSERT OR IGNORE INTO organizations (org_id, org_name, created_at)
                    VALUES ('org_admin', 'CarbonTrace Global Admin Org', datetime('now'))
                """)
                conn.execute("""
                    INSERT OR IGNORE INTO organizations (org_id, org_name, created_at)
                    VALUES ('org_default', 'Default Organization', datetime('now'))
                """)

                # 2. Seed / check default admin
                row_admin = conn.execute("SELECT user_id, password_hash FROM users WHERE LOWER(email) = 'admin@gmail.com'").fetchone()
                try:
                    from auth.security import hash_password, verify_password
                    if not row_admin:
                        conn.execute("""
                            INSERT INTO users (user_id, name, email, password_hash, role, org_id, org_name, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                        """, ('usr_admin_default', 'System Admin', 'admin@gmail.com', hash_password('admin123'), 'Admin', 'org_admin', 'CarbonTrace Global Admin Org'))
                    elif not verify_password('admin123', row_admin['password_hash']):
                        conn.execute("UPDATE users SET password_hash = ? WHERE LOWER(email) = 'admin@gmail.com'", (hash_password('admin123'),))

                    # 3. Seed / check default compliance officer
                    row_aritra = conn.execute("SELECT user_id, password_hash FROM users WHERE LOWER(email) = 'aritra@gmail.com'").fetchone()
                    if not row_aritra:
                        conn.execute("""
                            INSERT INTO users (user_id, name, email, password_hash, role, org_id, org_name, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                        """, ('usr_aritra_default', 'Aritra (Compliance Officer)', 'aritra@gmail.com', hash_password('password123'), 'Compliance Officer', 'org_default', 'Default Organization'))
                    else:
                        conn.execute("UPDATE users SET role = 'Compliance Officer' WHERE LOWER(email) = 'aritra@gmail.com' AND role = 'Compliance_Officer'")
                except Exception as ex:
                    print(f"[DB Auto-Seed Notice]: {ex}")
        finally:
            conn.close()


# Initialize tables and seed on import
init_db()


# ── Organization Operations ─────────────────────────────────────────────────────

def db_get_org_by_id(org_id: str) -> Optional[Dict[str, Any]]:
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT * FROM organizations WHERE org_id = ?", (org_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def db_get_org_by_name(org_name: str) -> Optional[Dict[str, Any]]:
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT * FROM organizations WHERE LOWER(org_name) = LOWER(?)", (org_name.strip(),)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def db_save_org(org_id: str, org_name: str, created_at: str) -> Dict[str, Any]:
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO organizations (org_id, org_name, created_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(org_id) DO UPDATE SET
                        org_name=excluded.org_name
                """, (org_id, org_name.strip(), created_at))
            return {"org_id": org_id, "org_name": org_name.strip(), "created_at": created_at}
        finally:
            conn.close()


def db_list_orgs() -> List[Dict[str, Any]]:
    with _lock:
        conn = get_db_connection()
        try:
            rows = conn.execute("SELECT * FROM organizations ORDER BY created_at ASC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def db_delete_org(org_id: str) -> bool:
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM organizations WHERE org_id = ?", (org_id,))
                return cursor.rowcount > 0
        finally:
            conn.close()


# ── User Operations ─────────────────────────────────────────────────────────────

def db_get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def db_get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    with _lock:
        conn = get_db_connection()
        try:
            clean_email = email.strip().lower()
            row = conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (clean_email,)).fetchone()
            if not row and clean_email in ("admin@gmail.com", "aritra@gmail.com"):
                seed_default_users_if_missing()
                row = conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (clean_email,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def db_save_user(user_data: Dict[str, Any]) -> Dict[str, Any]:
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO users (user_id, name, email, password_hash, role, org_id, org_name, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        name=excluded.name,
                        email=excluded.email,
                        password_hash=excluded.password_hash,
                        role=excluded.role,
                        org_id=excluded.org_id,
                        org_name=excluded.org_name
                """, (
                    user_data["user_id"],
                    user_data["name"].strip(),
                    user_data["email"].strip().lower(),
                    user_data["password_hash"],
                    user_data["role"].value if hasattr(user_data["role"], "value") else str(user_data["role"]),
                    user_data["org_id"],
                    user_data["org_name"],
                    user_data["created_at"]
                ))
            return user_data
        finally:
            conn.close()


def db_list_users() -> List[Dict[str, Any]]:
    with _lock:
        conn = get_db_connection()
        try:
            rows = conn.execute("SELECT * FROM users ORDER BY created_at ASC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def db_delete_user(user_id: str) -> bool:
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
                return cursor.rowcount > 0
        finally:
            conn.close()


# ── Package Operations ──────────────────────────────────────────────────────────

def db_get_package(package_id: str) -> Optional[SteelCBAMPackage]:
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT package_json FROM packages WHERE package_id = ?", (package_id,)).fetchone()
            if row:
                data = json.loads(row["package_json"])
                return SteelCBAMPackage(**data)
            return None
        finally:
            conn.close()


def db_save_package(package: SteelCBAMPackage) -> SteelCBAMPackage:
    with _lock:
        conn = get_db_connection()
        now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        pkg_json = package.model_dump_json() if hasattr(package, "model_dump_json") else json.dumps(package.dict())
        org_id = getattr(package, "org_id", "org_default") or "org_default"
        uploaded_by = getattr(package, "uploaded_by", None)

        try:
            with conn:
                conn.execute("""
                    INSERT INTO packages (package_id, package_name, supplier_name, cn_code, org_id, uploaded_by, package_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(package_id) DO UPDATE SET
                        package_name=excluded.package_name,
                        supplier_name=excluded.supplier_name,
                        cn_code=excluded.cn_code,
                        org_id=excluded.org_id,
                        uploaded_by=excluded.uploaded_by,
                        package_json=excluded.package_json,
                        updated_at=excluded.updated_at
                """, (
                    package.package_id,
                    package.package_name,
                    package.supplier_name,
                    package.cn_code,
                    org_id,
                    uploaded_by,
                    pkg_json,
                    now_str,
                    now_str
                ))
            return package
        finally:
            conn.close()


def db_list_packages() -> List[SteelCBAMPackage]:
    with _lock:
        conn = get_db_connection()
        try:
            rows = conn.execute("SELECT package_json FROM packages ORDER BY created_at DESC").fetchall()
            result = []
            for r in rows:
                data = json.loads(r["package_json"])
                result.append(SteelCBAMPackage(**data))
            return result
        finally:
            conn.close()


def db_delete_package(package_id: str) -> bool:
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM packages WHERE package_id = ?", (package_id,))
                return cursor.rowcount > 0
        finally:
            conn.close()


# ── Scorecard Operations ────────────────────────────────────────────────────────

def db_get_scorecard(package_id: str) -> Optional[Any]:
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT scorecard_json FROM scorecards WHERE package_id = ?", (package_id,)).fetchone()
            if row:
                data = json.loads(row["scorecard_json"])
                return data
            return None
        finally:
            conn.close()


def db_save_scorecard(package_id: str, scorecard_data: Any) -> None:
    with _lock:
        conn = get_db_connection()
        now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if hasattr(scorecard_data, "model_dump_json"):
            sc_json = scorecard_data.model_dump_json()
            score = getattr(scorecard_data, "overall_score", 0)
            risk = getattr(scorecard_data, "risk_level", "UNKNOWN")
        elif isinstance(scorecard_data, dict):
            sc_json = json.dumps(scorecard_data)
            score = scorecard_data.get("overall_score", 0)
            risk = scorecard_data.get("risk_level", "UNKNOWN")
        else:
            sc_json = json.dumps(scorecard_data.__dict__)
            score = getattr(scorecard_data, "overall_score", 0)
            risk = getattr(scorecard_data, "risk_level", "UNKNOWN")

        try:
            with conn:
                conn.execute("""
                    INSERT INTO scorecards (package_id, overall_score, risk_level, scorecard_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(package_id) DO UPDATE SET
                        overall_score=excluded.overall_score,
                        risk_level=excluded.risk_level,
                        scorecard_json=excluded.scorecard_json,
                        updated_at=excluded.updated_at
                """, (package_id, score, risk, sc_json, now_str, now_str))
        finally:
            conn.close()


def db_delete_scorecard(package_id: str) -> bool:
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM scorecards WHERE package_id = ?", (package_id,))
                return cursor.rowcount > 0
        finally:
            conn.close()


# ── Global Reset (for Testing / conftest.py) ────────────────────────────────────

def clear_all_tables():
    """Wipes all rows from all tables. Used by test isolation fixtures."""
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                conn.execute("DELETE FROM human_reviews;")
                conn.execute("DELETE FROM scorecards;")
                conn.execute("DELETE FROM packages;")
                conn.execute("DELETE FROM users;")
                conn.execute("DELETE FROM organizations;")
        finally:
            conn.close()


# ── Dict-like Facades for Backward Compatibility ───────────────────────────────

class PackagesDbFacade(MutableMapping):
    """Facade that provides dict-like interface over packages SQLite table."""

    def __getitem__(self, key: str) -> SteelCBAMPackage:
        pkg = db_get_package(key)
        if pkg is None:
            raise KeyError(key)
        return pkg

    def __setitem__(self, key: str, value: SteelCBAMPackage):
        if not isinstance(value, SteelCBAMPackage):
            if isinstance(value, dict):
                value = SteelCBAMPackage(**value)
        value.package_id = key
        db_save_package(value)

    def __delitem__(self, key: str):
        if not db_delete_package(key):
            raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        pkgs = db_list_packages()
        return iter([p.package_id for p in pkgs])

    def __len__(self) -> int:
        with _lock:
            conn = get_db_connection()
            try:
                row = conn.execute("SELECT COUNT(*) as count FROM packages").fetchone()
                return row["count"] if row else 0
            finally:
                conn.close()

    def clear(self):
        with _lock:
            conn = get_db_connection()
            try:
                with conn:
                    conn.execute("DELETE FROM scorecards;")
                    conn.execute("DELETE FROM packages;")
            finally:
                conn.close()


class OrgsDbFacade(MutableMapping):
    """Facade that provides dict-like interface over organizations SQLite table."""

    def __getitem__(self, key: str) -> Any:
        from auth.store import OrgRecord
        org_data = db_get_org_by_id(key)
        if not org_data:
            raise KeyError(key)
        return OrgRecord(**org_data)

    def __setitem__(self, key: str, value: Any):
        org_name = getattr(value, "org_name", value.get("org_name", "")) if not isinstance(value, str) else value
        created_at = getattr(value, "created_at", value.get("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))) if not isinstance(value, str) else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        db_save_org(key, org_name, created_at)

    def __delitem__(self, key: str):
        if not db_delete_org(key):
            raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        orgs = db_list_orgs()
        return iter([o["org_id"] for o in orgs])

    def __len__(self) -> int:
        with _lock:
            conn = get_db_connection()
            try:
                row = conn.execute("SELECT COUNT(*) as count FROM organizations").fetchone()
                return row["count"] if row else 0
            finally:
                conn.close()

    def clear(self):
        with _lock:
            conn = get_db_connection()
            try:
                with conn:
                    conn.execute("DELETE FROM organizations;")
            finally:
                conn.close()


class UsersDbFacade(MutableMapping):
    """Facade that provides dict-like interface over users SQLite table."""

    def __getitem__(self, key: str) -> Any:
        from auth.store import UserRecord, parse_user_role
        u_data = db_get_user_by_id(key)
        if not u_data:
            raise KeyError(key)
        return UserRecord(
            user_id=u_data["user_id"],
            name=u_data["name"],
            email=u_data["email"],
            password_hash=u_data["password_hash"],
            role=parse_user_role(u_data["role"]),
            org_id=u_data["org_id"],
            org_name=u_data["org_name"],
            created_at=u_data["created_at"]
        )

    def __setitem__(self, key: str, value: Any):
        user_dict = {
            "user_id": key,
            "name": getattr(value, "name", value.get("name")),
            "email": getattr(value, "email", value.get("email")),
            "password_hash": getattr(value, "password_hash", value.get("password_hash")),
            "role": getattr(value, "role", value.get("role")),
            "org_id": getattr(value, "org_id", value.get("org_id")),
            "org_name": getattr(value, "org_name", value.get("org_name")),
            "created_at": getattr(value, "created_at", value.get("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
        }
        db_save_user(user_dict)

    def __delitem__(self, key: str):
        if not db_delete_user(key):
            raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        users = db_list_users()
        return iter([u["user_id"] for u in users])

    def __len__(self) -> int:
        with _lock:
            conn = get_db_connection()
            try:
                row = conn.execute("SELECT COUNT(*) as count FROM users").fetchone()
                return row["count"] if row else 0
            finally:
                conn.close()

    def clear(self):
        with _lock:
            conn = get_db_connection()
            try:
                with conn:
                    conn.execute("DELETE FROM users;")
            finally:
                conn.close()


def db_save_sbpa_workflow(
    package_id: str,
    workflow_instance_id: str,
    definition_id: str,
    reviewer_email: str,
    status: str = "RUNNING",
    decision: Optional[str] = None,
    comments: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist or update the SBPA workflow instance linked to a package."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO sbpa_workflows (
                        package_id, workflow_instance_id, definition_id,
                        reviewer_email, status, decision, comments, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(package_id) DO UPDATE SET
                        workflow_instance_id=excluded.workflow_instance_id,
                        definition_id=excluded.definition_id,
                        reviewer_email=excluded.reviewer_email,
                        status=excluded.status,
                        decision=COALESCE(excluded.decision, sbpa_workflows.decision),
                        comments=COALESCE(excluded.comments, sbpa_workflows.comments),
                        updated_at=excluded.updated_at
                """, (package_id, workflow_instance_id, definition_id, reviewer_email, status, decision, comments, now, now))
        finally:
            conn.close()
    return {
        "package_id": package_id,
        "workflow_instance_id": workflow_instance_id,
        "definition_id": definition_id,
        "reviewer_email": reviewer_email,
        "status": status,
        "decision": decision,
        "comments": comments,
        "updated_at": now,
    }


def db_get_sbpa_workflow(package_id: str) -> Optional[Dict[str, Any]]:
    """Fetch the SBPA workflow record for a package, if any."""
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute(
                "SELECT * FROM sbpa_workflows WHERE package_id = ?",
                (package_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def db_get_dox_document(file_hash: str) -> Optional[Dict[str, Any]]:
    """Look up an already-submitted SAP Document AI job by SHA-256 file hash."""
    with _lock:
        conn = get_db_connection()
        try:
            row = conn.execute(
                "SELECT * FROM dox_documents WHERE file_hash = ?",
                (file_hash,),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["pages"] = json.loads(d.get("pages_json") or "[]")
            d["extraction"] = json.loads(d.get("extraction_json") or "{}")
            return d
        finally:
            conn.close()


def db_save_dox_document(
    file_hash: str,
    job_id: str,
    filename: str,
    schema_name: str,
    pages: List[Dict[str, Any]],
    extraction: Optional[Dict[str, Any]] = None,
) -> None:
    """Persist SAP Document AI job ID and OCR output by SHA-256 file hash to prevent duplicate submissions."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO dox_documents (
                        file_hash, job_id, filename, schema_name, pages_json, extraction_json, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(file_hash) DO UPDATE SET
                        job_id=excluded.job_id,
                        filename=excluded.filename,
                        schema_name=excluded.schema_name,
                        pages_json=excluded.pages_json,
                        extraction_json=excluded.extraction_json
                """, (
                    file_hash,
                    job_id,
                    filename,
                    schema_name,
                    json.dumps(pages),
                    json.dumps(extraction or {}),
                    now,
                ))
        finally:
            conn.close()


def db_get_rag_embeddings(org_ids: List[str], model: str) -> Dict[tuple, tuple]:
    """Load persisted RAG embeddings keyed by (chunk_id, org_id) -> (content_hash, embedding_blob, dim)."""
    if not org_ids:
        return {}
    placeholders = ",".join(["?"] * len(org_ids))
    with _lock:
        conn = get_db_connection()
        try:
            rows = conn.execute(
                f"""
                SELECT chunk_id, org_id, content_hash, embedding_blob, dim
                FROM rag_embeddings
                WHERE org_id IN ({placeholders}) AND model = ?
                """,
                (*org_ids, model),
            ).fetchall()
            return {
                (r["chunk_id"], r["org_id"]): (r["content_hash"], bytes(r["embedding_blob"]), r["dim"])
                for r in rows
            }
        finally:
            conn.close()


def db_save_rag_embeddings_batch(records: List[tuple]) -> None:
    """Batch-upsert RAG embeddings: [(chunk_id, org_id, content_hash, model, embedding_blob, dim)]."""
    if not records:
        return
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with _lock:
        conn = get_db_connection()
        try:
            with conn:
                conn.executemany(
                    """
                    INSERT INTO rag_embeddings (
                        chunk_id, org_id, content_hash, model, embedding_blob, dim, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chunk_id, org_id) DO UPDATE SET
                        content_hash=excluded.content_hash,
                        model=excluded.model,
                        embedding_blob=excluded.embedding_blob,
                        dim=excluded.dim,
                        updated_at=excluded.updated_at
                    """,
                    [(cid, oid, ch, m, blob, dim, now) for (cid, oid, ch, m, blob, dim) in records],
                )
        finally:
            conn.close()
