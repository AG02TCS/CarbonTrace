"""
sap_dox_extractor.py — SAP Document AI (Document Information Extraction) Client.

Authenticates via BTP XSUAA client_credentials, submits PDF/image documents to
SAP Document Information Extraction (/document-information-extraction/v1),
polls for completion, and returns page-by-page OCR text + extracted fields.
"""

import base64
import hashlib
import json
import logging
import ssl
import time
import uuid
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

import config
from database import db_get_dox_document, db_save_dox_document
from tracing.langfuse_tracker import LangfuseTracker

logger = logging.getLogger("SapDocumentAIExtractor")

_SUPPORTED_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff")


def _ssl_context() -> ssl.SSLContext:
    """Create SSL context resilient to Windows corporate CRL offline checks."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


class SapDocumentAIExtractor:
    """Client for SAP BTP Document Information Extraction (DOX) REST API."""

    _cached_token: Optional[str] = None
    _token_expires_at: float = 0.0
    _schema_cache: Dict[str, str] = {}

    @classmethod
    def is_configured(cls) -> bool:
        """Return True if all required SAP DOX environment variables are set."""
        return bool(
            config.SAP_DOX_URL
            and config.SAP_DOX_UAA_URL
            and config.SAP_DOX_CLIENT_ID
            and config.SAP_DOX_CLIENT_SECRET
        )

    @classmethod
    def supports_file(cls, filename: str) -> bool:
        """Return True if SAP Document AI supports the file extension."""
        return filename.lower().endswith(_SUPPORTED_EXTENSIONS)

    @classmethod
    def _get_access_token(cls) -> Optional[str]:
        """Fetch and cache an OAuth2 bearer token from BTP UAA."""
        if cls._cached_token and time.time() < cls._token_expires_at:
            return cls._cached_token

        try:
            credentials = f"{config.SAP_DOX_CLIENT_ID}:{config.SAP_DOX_CLIENT_SECRET}".encode("utf-8")
            basic_auth = base64.b64encode(credentials).decode("ascii")
            req = urllib.request.Request(
                f"{config.SAP_DOX_UAA_URL}/oauth/token",
                data=b"grant_type=client_credentials",
                headers={
                    "Authorization": f"Basic {basic_auth}",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            with urllib.request.urlopen(req, context=_ssl_context(), timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                token = data.get("access_token")
                expires_in = int(data.get("expires_in", 3600))
                if token:
                    cls._cached_token = token
                    cls._token_expires_at = time.time() + max(60, expires_in - 60)
                    return token
        except Exception as e:
            logger.warning(f"SAP DOX OAuth token fetch failed: {e}")
        return None

    @classmethod
    def _get_schema_id(cls, token: str, schema_name: str) -> Optional[str]:
        """Look up and cache a SAP Document AI schema ID by name."""
        if schema_name in cls._schema_cache:
            return cls._schema_cache[schema_name]

        try:
            url = (
                f"{config.SAP_DOX_URL}/document-information-extraction/v1/schemas"
                f"?clientId={config.SAP_DOX_CLIENT_NAME}"
            )
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, context=_ssl_context(), timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for schema in data.get("schemas", []):
                    name = schema.get("name")
                    sid = schema.get("id")
                    if name and sid:
                        cls._schema_cache[name] = sid
                return cls._schema_cache.get(schema_name)
        except Exception as e:
            logger.warning(f"SAP DOX schema lookup failed: {e}")
        return None

    @staticmethod
    def _build_multipart_body(
        file_bytes: bytes,
        filename: str,
        file_type: str,
        options: Dict[str, Any],
    ) -> Tuple[bytes, str]:
        """Build multipart/form-data payload for /document/jobs."""
        boundary = f"----CarbonTraceDOX{uuid.uuid4().hex}"
        opts_json = json.dumps(options)
        safe_mime = file_type if file_type and "/" in file_type else "application/pdf"

        parts = [
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="options"\r\n\r\n'
            f"{opts_json}\r\n".encode("utf-8"),
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {safe_mime}\r\n\r\n".encode("utf-8"),
            file_bytes,
            f"\r\n--{boundary}--\r\n".encode("utf-8"),
        ]
        return b"".join(parts), f"multipart/form-data; boundary={boundary}"

    @classmethod
    def _fetch_pages_text(cls, token: str, job_id: str) -> List[Dict[str, Any]]:
        """Retrieve page-by-page OCR text from a completed SAP DOX job."""
        url = f"{config.SAP_DOX_URL}/document-information-extraction/v1/document/jobs/{job_id}/pages/text"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, context=_ssl_context(), timeout=10) as resp:
            raw = resp.read().decode("utf-8")

        data = json.loads(raw) if raw.strip().startswith("{") or raw.strip().startswith("[") else raw
        pages: List[Dict[str, Any]] = []

        if isinstance(data, dict):
            # DOX /pages/text returns {"results": {"1": [{"word_boxes": [{"content": "..."}]}]}}
            results = data.get("results") or data.get("pages")
            if isinstance(results, dict):
                for page_key in sorted(results.keys(), key=lambda k: int(k) if str(k).isdigit() else 0):
                    lines_raw = results[page_key]
                    line_texts: List[str] = []
                    if isinstance(lines_raw, list):
                        for line in lines_raw:
                            if isinstance(line, dict):
                                words = [
                                    wb.get("content", "")
                                    for wb in line.get("word_boxes", [])
                                    if isinstance(wb, dict) and wb.get("content")
                                ]
                                if words:
                                    line_texts.append(" ".join(words))
                                elif line.get("content") or line.get("text"):
                                    line_texts.append(str(line.get("content") or line.get("text")).strip())
                            elif isinstance(line, str) and line.strip():
                                line_texts.append(line.strip())
                    elif isinstance(lines_raw, str) and lines_raw.strip():
                        line_texts.append(lines_raw.strip())
                    page_text = "\n".join(line_texts).strip()
                    if page_text:
                        pnum = int(page_key) if str(page_key).isdigit() else 1
                        pages.append({"page_num": pnum, "text": page_text})
            elif isinstance(results, list):
                for idx, item in enumerate(results, start=1):
                    if isinstance(item, dict):
                        pnum = int(item.get("page") or item.get("pageNo") or idx)
                        text = item.get("content") or item.get("text") or ""
                        if text.strip():
                            pages.append({"page_num": pnum, "text": text.strip()})
                    elif isinstance(item, str) and item.strip():
                        pages.append({"page_num": idx, "text": item.strip()})
        elif isinstance(data, list):
            for idx, item in enumerate(data, start=1):
                if isinstance(item, dict):
                    pnum = int(item.get("page") or item.get("pageNo") or idx)
                    text = item.get("content") or item.get("text") or ""
                    if text.strip():
                        pages.append({"page_num": pnum, "text": text.strip()})
                elif isinstance(item, str) and item.strip():
                    pages.append({"page_num": idx, "text": item.strip()})
        elif isinstance(data, str) and data.strip():
            pages.append({"page_num": 1, "text": data.strip()})

        return pages

    @classmethod
    def extract_pages_and_fields(
        cls,
        file_bytes: bytes,
        filename: str,
        file_type: str = "application/pdf",
        timeout_seconds: float = 50.0,
    ) -> Optional[Dict[str, Any]]:
        """
        Submit a document to SAP Document AI, poll for completion, and return
        OCR pages plus any structured extraction output.
        """
        if not cls.is_configured() or not cls.supports_file(filename):
            return None

        t0 = time.time()
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        # Check persistent SQLite store first to avoid duplicate SAP DOX job submissions
        existing = db_get_dox_document(file_hash)
        if existing and existing.get("job_id"):
            existing_job_id = existing["job_id"]
            pages = existing.get("pages") or []
            if not pages:
                token = cls._get_access_token()
                if token:
                    try:
                        pages = cls._fetch_pages_text(token, existing_job_id)
                    except Exception:
                        pages = []
            if pages:
                latency_ms = int((time.time() - t0) * 1000)
                LangfuseTracker.log_event(
                    event_type="SAP_DOX_DEDUP_HIT",
                    tool_name="SapDocumentAIExtractor",
                    input_params={"filename": filename, "file_hash": file_hash[:12], "job_id": existing_job_id},
                    output_summary=f"Reused existing SAP Document AI job {existing_job_id} (avoided duplicate submission).",
                    latency_ms=latency_ms,
                )
                return {
                    "job_id": existing_job_id,
                    "schema_name": existing.get("schema_name", "SAP_OCROnly_schema"),
                    "pages": pages,
                    "extraction": existing.get("extraction", {}),
                    "latency_ms": latency_ms,
                    "reused": True,
                }

        token = cls._get_access_token()
        if not token:
            return None

        # Use SAP_invoice_schema for commercial invoices, SAP_OCROnly_schema for all other CBAM docs
        fn_lower = filename.lower()
        schema_name = "SAP_invoice_schema" if ("invoice" in fn_lower or "inv" in fn_lower) else "SAP_OCROnly_schema"
        schema_id = cls._get_schema_id(token, schema_name) or cls._get_schema_id(token, "SAP_OCROnly_schema")
        if not schema_id:
            return None

        options = {
            "clientId": config.SAP_DOX_CLIENT_NAME,
            "schemaId": schema_id,
        }
        body, content_type = cls._build_multipart_body(file_bytes, filename, file_type, options)

        try:
            submit_req = urllib.request.Request(
                f"{config.SAP_DOX_URL}/document-information-extraction/v1/document/jobs",
                data=body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": content_type,
                },
            )
            with urllib.request.urlopen(submit_req, context=_ssl_context(), timeout=20) as resp:
                job_resp = json.loads(resp.read().decode("utf-8"))

            job_id = job_resp.get("id")
            if not job_id:
                return None

            job_result: Optional[Dict[str, Any]] = None
            deadline = time.time() + timeout_seconds
            poll_url = f"{config.SAP_DOX_URL}/document-information-extraction/v1/document/jobs/{job_id}"

            while time.time() < deadline:
                poll_req = urllib.request.Request(poll_url, headers={"Authorization": f"Bearer {token}"})
                with urllib.request.urlopen(poll_req, context=_ssl_context(), timeout=10) as resp:
                    job_result = json.loads(resp.read().decode("utf-8"))
                status = job_result.get("status")
                if status == "DONE":
                    break
                if status == "FAILED":
                    logger.warning(f"SAP DOX job {job_id} failed for {filename}: {job_result}")
                    return None
                time.sleep(1.2)

            if not job_result or job_result.get("status") != "DONE":
                logger.warning(f"SAP DOX job {job_id} timed out for {filename}")
                return None

            pages = cls._fetch_pages_text(token, job_id)
            extraction_payload = job_result.get("extraction", {})
            latency_ms = int((time.time() - t0) * 1000)

            # Persist job_id + OCR pages by SHA-256 hash to prevent duplicate DOX submissions
            if pages:
                db_save_dox_document(
                    file_hash=file_hash,
                    job_id=job_id,
                    filename=filename,
                    schema_name=schema_name,
                    pages=pages,
                    extraction=extraction_payload,
                )

            LangfuseTracker.log_event(
                event_type="SAP_DOX_EXTRACTION",
                tool_name="SapDocumentAIExtractor",
                input_params={"filename": filename, "schema": schema_name, "job_id": job_id},
                output_summary=f"Extracted {len(pages)} OCR page(s) via SAP Document AI ({schema_name}).",
                latency_ms=latency_ms,
            )

            return {
                "job_id": job_id,
                "schema_name": schema_name,
                "pages": pages,
                "extraction": extraction_payload,
                "latency_ms": latency_ms,
                "reused": False,
            }
        except Exception as e:
            logger.warning(f"SAP DOX extraction failed for {filename}: {e}")
            return None
