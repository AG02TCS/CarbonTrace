import os
import io
import re
import json
import time
import logging
from typing import Dict, Any, List, Optional
import google.generativeai as genai
from models.schemas import SteelCBAMPackage, ExtractedValue
from parsers.extraction_cache import extraction_cache
from parsers.sap_dox_extractor import SapDocumentAIExtractor
from parsers.number_normalizer import normalize_mass_to_mt, parse_locale_float
from tracing.langfuse_tracker import LangfuseTracker
from verification.input_guardrails import sanitize_untrusted_text

logger = logging.getLogger("GeminiExtractor")

# Configure Gemini API key if present in environment
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
    except Exception as e:
        logger.warning(f"Failed to configure Gemini API: {e}")

class GeminiDocumentExtractor:
    """
    Extracts CBAM audit parameters from uploaded documents (PDF, Images, Excel, CSV)
    using Gemini-1.5-Flash with evidence provenance and structured fallback.

    Cost-optimized with SHA-256 content-based caching and Langfuse token monitoring.
    """

    @staticmethod
    def extract_document_data(
        file_bytes: bytes,
        filename: str,
        file_type: str,
        parsed_text_pages: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Parses document content using Gemini AI (with rate limit handling)
        or falls back to local deterministic regex extraction.

        Cache-first: checks extraction cache before calling Gemini.
        """
        # ── Step 0: Check extraction cache ──────────────────────────────────
        cached_result = extraction_cache.get(file_bytes, filename)
        if cached_result is not None:
            # Log cache hit (zero LLM cost)
            LangfuseTracker.log_llm_generation(
                model=cached_result.get("_model_used", "gemini-2.0-flash"),
                operation="document_extraction",
                input_tokens=0,
                output_tokens=0,
                cache_status="HIT",
                metadata={"filename": filename, "source": "extraction_cache"},
            )
            logger.info(f"Extraction cache HIT for {filename}")
            return cached_result

        # Step 1: Run SAP Document AI OCR/extraction if configured for PDFs/images
        effective_pages = parsed_text_pages
        dox_result: Optional[Dict[str, Any]] = None
        if SapDocumentAIExtractor.is_configured() and SapDocumentAIExtractor.supports_file(filename):
            dox_result = SapDocumentAIExtractor.extract_pages_and_fields(
                file_bytes=file_bytes,
                filename=filename,
                file_type=file_type,
            )
            if dox_result and dox_result.get("pages"):
                effective_pages = dox_result["pages"]

        # Combine extracted text from pages
        combined_text = "\n\n".join([f"--- Page {p['page_num']} ---\n{p['text']}" for p in effective_pages if p.get('text')])

        # Step 2: When SAP Document AI succeeded, run deterministic extraction first (0 Gemini calls),
        # and only invoke Gemini as a safety net if a critical field for that doc_type is missing.
        if dox_result:
            dox_extracted = GeminiDocumentExtractor._regex_fallback_extraction(combined_text, filename)
            dox_extracted["extraction_method"] = "SAP Document AI + Deterministic Parser"
            dox_extracted["_sap_dox_job_id"] = dox_result.get("job_id")
            dox_extracted["_sap_dox_schema"] = dox_result.get("schema_name")

            missing = GeminiDocumentExtractor._missing_critical_fields(dox_extracted)
            if missing and GEMINI_API_KEY:
                logger.info(f"Regex missed {missing} on {filename}; invoking Gemini safety net.")
                ai_result = GeminiDocumentExtractor._try_gemini_extraction(combined_text, filename, file_bytes, file_type)
                if ai_result:
                    for field in ("quantity_mt", "heat_batch_id", "specific_emissions", "production_route", "verifier_accreditation_id"):
                        if not (isinstance(dox_extracted.get(field), dict) and dox_extracted[field].get("value")):
                            if isinstance(ai_result.get(field), dict) and ai_result[field].get("value") is not None:
                                dox_extracted[field] = ai_result[field]
                    dox_extracted["extraction_method"] = f"SAP Document AI + Deterministic Parser + Gemini Fallback ({ai_result.get('_model_used', 'gemini')})"
                    dox_extracted["_model_used"] = ai_result.get("_model_used", "none")

            extraction_cache.put(file_bytes, filename, dox_extracted)
            return dox_extracted

        # Step 3: Try Gemini AI extraction if DOX was unavailable and API key is present
        if GEMINI_API_KEY:
            ai_result = GeminiDocumentExtractor._try_gemini_extraction(combined_text, filename, file_bytes, file_type)
            if ai_result:
                extraction_cache.put(file_bytes, filename, ai_result)
                return ai_result

        # Step 4: Local Deterministic Fallback if AI call skipped or failed
        fallback_result = GeminiDocumentExtractor._regex_fallback_extraction(combined_text, filename)
        extraction_cache.put(file_bytes, filename, fallback_result)
        return fallback_result

    @staticmethod
    def _missing_critical_fields(extracted: Dict[str, Any]) -> List[str]:
        """Return critical fields missing from deterministic extraction for the given doc_type."""
        doc_type = extracted.get("doc_type", "supplier_declaration")
        required_by_type = {
            "supplier_declaration": ("quantity_mt", "heat_batch_id", "specific_emissions"),
            "commercial_invoice": ("quantity_mt", "heat_batch_id"),
            "bill_of_lading": ("quantity_mt", "heat_batch_id"),
            "mill_cert": ("quantity_mt", "heat_batch_id"),
            "verifier_statement": ("verifier_accreditation_id", "specific_emissions"),
        }
        required = required_by_type.get(doc_type, ("quantity_mt", "heat_batch_id"))
        return [
            f for f in required
            if not (isinstance(extracted.get(f), dict) and extracted[f].get("value"))
        ]

    @staticmethod
    def _render_visual_parts(file_bytes: bytes, filename: str, file_type: str) -> List[Dict[str, Any]]:
        """Builds Gemini multimodal image parts for scanned PDFs or image uploads."""
        fn_lower = filename.lower()
        if fn_lower.endswith((".png", ".jpg", ".jpeg")) or file_type in ("png", "jpg", "jpeg"):
            mime = "image/png" if fn_lower.endswith(".png") or file_type == "png" else "image/jpeg"
            return [{"mime_type": mime, "data": file_bytes}]

        if fn_lower.endswith(".pdf") or file_type == "pdf":
            try:
                import fitz
                doc = fitz.open(stream=file_bytes, filetype="pdf")
                parts: List[Dict[str, Any]] = []
                for idx in range(min(3, len(doc))):
                    pix = doc[idx].get_pixmap(dpi=150)
                    parts.append({"mime_type": "image/png", "data": pix.tobytes("png")})
                doc.close()
                return parts
            except Exception as e:
                logger.warning(f"Failed to rasterize scanned PDF {filename}: {e}")
        return []

    @staticmethod
    def _try_gemini_extraction(
        text: str,
        filename: str,
        file_bytes: bytes,
        file_type: str
    ) -> Optional[Dict[str, Any]]:
        """
        Invokes Gemini with structured JSON output (and multimodal vision fallback for scanned PDFs/images).
        Extracts and logs token usage for cost monitoring via Langfuse.
        """
        safe_text = sanitize_untrusted_text(text[:12000])
        visual_parts: List[Dict[str, Any]] = []
        if len(safe_text.strip()) < 40:
            visual_parts = GeminiDocumentExtractor._render_visual_parts(file_bytes, filename, file_type)

        prompt = f"""
You are an expert CBAM (Carbon Border Adjustment Mechanism) document auditor for steel imports (CN 7201-7229, 7301-7326).
Analyze the following document named "{filename}" (may be English or non-English such as German, Dutch, Turkish, or Italian).

Document Text Content:
\"\"\"
{safe_text if safe_text.strip() else "[Scanned or image-based document — inspect attached page image(s).]"}
\"\"\"

Identify which of the 5 CBAM steel compliance document types this is:
- "supplier_declaration": Supplier CBAM Declaration
- "commercial_invoice": Commercial Invoice
- "bill_of_lading": Bill of Lading (B/L)
- "mill_cert": Mill Test Certificate (MTC)
- "verifier_statement": Third-Party Verifier Statement (AVR)

Extract all relevant values with verbatim evidence snippets and page numbers:
- quantity_mt: Total NET mass/weight of steel converted to Metric Tons (if multiple steel line items exist, sum their net weights; NEVER use gross or tare weight if net weight is present; convert kg to MT by dividing by 1000, e.g. "1250.0 MT")
- heat_batch_id: Heat/Batch/Lot/Cast/Melt/Charge traceability number (string, e.g. "HEAT-88492-X")
- specific_emissions: Specific direct emissions in tCO2e/t steel (float value, e.g. "1.85 tCO2e/t")
- production_route: Steelmaking route, either "EAF" (Electric Arc Furnace) or "BF-BOF" (Blast Furnace-Basic Oxygen Furnace)
- verifier_accreditation_id: Verifier ISO 14065 / EU accreditation ID (string, e.g. "EU-ACC-VER-99824")

Return ONLY a valid JSON object matching this schema:
{{
  "doc_type": "supplier_declaration | commercial_invoice | bill_of_lading | mill_cert | verifier_statement",
  "quantity_mt": {{"value": "1250.0 MT", "snippet": "...text snippet...", "page_num": 1, "confidence": 0.95}},
  "heat_batch_id": {{"value": "HEAT-88492-X", "snippet": "...text snippet...", "page_num": 1, "confidence": 0.98}},
  "specific_emissions": {{"value": "1.85 tCO2e/t", "snippet": "...text snippet...", "page_num": 1, "confidence": 0.92}},
  "production_route": {{"value": "EAF", "snippet": "...text snippet...", "page_num": 1, "confidence": 0.90}},
  "verifier_accreditation_id": {{"value": "EU-ACC-VER-99824", "snippet": "...text snippet...", "page_num": 1, "confidence": 0.95}}
}}
"""
        candidate_models = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]

        for model_name in candidate_models:
            try:
                model = genai.GenerativeModel(model_name)
                contents: Any = [prompt, *visual_parts] if visual_parts else prompt
                response = model.generate_content(
                    contents,
                    generation_config={"response_mime_type": "application/json"}
                )
                
                if response and response.text:
                    parsed_json = json.loads(response.text)
                    qty_field = parsed_json.get("quantity_mt")
                    if isinstance(qty_field, dict) and qty_field.get("value"):
                        norm_mt = normalize_mass_to_mt(str(qty_field["value"]))
                        if norm_mt is not None:
                            qty_field["value"] = f"{norm_mt} MT"
                    parsed_json["extraction_method"] = f"Gemini AI{' Vision' if visual_parts else ''} ({model_name})"
                    parsed_json["_model_used"] = model_name

                    # ── Extract token usage from response metadata ──────────
                    input_tokens = 0
                    output_tokens = 0
                    try:
                        usage = getattr(response, "usage_metadata", None)
                        if usage:
                            input_tokens = getattr(usage, "prompt_token_count", 0) or 0
                            output_tokens = getattr(usage, "candidates_token_count", 0) or 0
                    except Exception:
                        pass  # Gracefully handle missing token metadata

                    # Log generation with token counts to Langfuse
                    LangfuseTracker.log_llm_generation(
                        model=model_name,
                        operation="document_extraction",
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        cache_status="MISS",
                        metadata={
                            "filename": filename,
                            "prompt_preview": prompt[:200],
                            "response_preview": response.text[:200],
                        },
                    )

                    return parsed_json
            except Exception as e:
                err_str = str(e)
                logger.warning(f"Gemini API ({model_name}) failed for {filename}: {err_str}")
                continue

        return None

    @staticmethod
    def _regex_fallback_extraction(text: str, filename: str) -> Dict[str, Any]:
        """
        Deterministic regex parser used as a fallback if Gemini is offline or rate-limited.
        """
        fn_lower = filename.lower()
        
        # 1. Classify doc type by filename or content keywords
        doc_type = "supplier_declaration"
        if "invoice" in fn_lower or "inv" in fn_lower:
            doc_type = "commercial_invoice"
        elif "lading" in fn_lower or "bl" in fn_lower or "bol" in fn_lower:
            doc_type = "bill_of_lading"
        elif "mill" in fn_lower or "mtc" in fn_lower or "cert" in fn_lower:
            doc_type = "mill_cert"
        elif "verifier" in fn_lower or "avr" in fn_lower or "report" in fn_lower:
            doc_type = "verifier_statement"
        elif "declaration" in fn_lower or "dec" in fn_lower:
            doc_type = "supplier_declaration"
        else:
            # Check text content keywords
            if "bill of lading" in text.lower() or "ocean bill" in text.lower():
                doc_type = "bill_of_lading"
            elif "commercial invoice" in text.lower() or "invoice no" in text.lower():
                doc_type = "commercial_invoice"
            elif "mill test" in text.lower() or "chemical composition" in text.lower():
                doc_type = "mill_cert"
            elif "verifier" in text.lower() or "accreditation" in text.lower():
                doc_type = "verifier_statement"

        result: Dict[str, Any] = {
            "doc_type": doc_type,
            "extraction_method": "Deterministic Parser (Local Fallback)",
            "_model_used": "none",
        }

        # 2. Extract Quantity (supports US/EU decimals + kg/lbs/MT unit conversion)
        qty_match = re.search(
            r'(?:total\s*net\s*mass|net\s*mass|net\s*weight|gross\s*weight|shipped\s*weight|delivered\s*qty|billed\s*qty|quantity|weight|mass)\s*(?:/\s*weight)?\s*[:=]?\s*([0-9][0-9\s.,]*[0-9]|[0-9]+)\s*(kilograms?|kgs?|metric\s+tonnes?|metric\s+tons?|tonnes?|tons?|lbs?|pounds?|mt|t)?',
            text,
            re.IGNORECASE,
        )
        if not qty_match:
            qty_match = re.search(
                r'([0-9][0-9\s.,]*[0-9]|[0-9]+)\s*(kilograms?|kgs?|metric\s+tonnes?|metric\s+tons?|tonnes?|tons?|mt)\b',
                text,
                re.IGNORECASE,
            )

        if qty_match:
            raw_num = qty_match.group(1)
            unit_str = qty_match.group(2) or ""
            norm_mt = normalize_mass_to_mt(raw_num, unit_hint=unit_str)
            if norm_mt is not None:
                start_idx = max(0, qty_match.start() - 20)
                end_idx = min(len(text), qty_match.end() + 30)
                result["quantity_mt"] = {
                    "value": f"{norm_mt} MT",
                    "snippet": text[start_idx:end_idx].strip(),
                    "page_num": 1,
                    "confidence": 0.85
                }

        # 3. Extract Heat/Batch ID
        heat_match = re.search(r'\b(HT-[A-Z0-9\-]+|HEAT-[A-Z0-9\-]+|BATCH-[A-Z0-9\-]+)\b', text, re.IGNORECASE)
        if not heat_match:
            heat_match = re.search(
                r'(?:heat|batch|lot|cast|melt|charge|coil)(?:\s*(?:id|no\.?|number|#))?(?:[^\n:]*?)[:=]\s*([A-Z0-9][A-Z0-9\-/]+)',
                text,
                re.IGNORECASE,
            )

        if heat_match:
            start_idx = max(0, heat_match.start() - 20)
            end_idx = min(len(text), heat_match.end() + 30)
            result["heat_batch_id"] = {
                "value": heat_match.group(1),
                "snippet": text[start_idx:end_idx].strip(),
                "page_num": 1,
                "confidence": 0.90
            }

        # 4. Extract Specific Emissions (supports both '.' and ',' decimals)
        emissions_match = re.search(r'([0-9]+[.,][0-9]+)\s*(?:tco2e/t|tco2/t|co2e?|emissions)', text, re.IGNORECASE)
        if emissions_match:
            em_val = parse_locale_float(emissions_match.group(1))
            if em_val is not None:
                start_idx = max(0, emissions_match.start() - 20)
                end_idx = min(len(text), emissions_match.end() + 30)
                result["specific_emissions"] = {
                    "value": f"{em_val} tCO2e/t",
                    "snippet": text[start_idx:end_idx].strip(),
                    "page_num": 1,
                    "confidence": 0.88
                }

        # 5. Extract Production Route
        if "BF-BOF" in text or "Blast Furnace" in text:
            result["production_route"] = {
                "value": "BF-BOF",
                "snippet": "Production Route: BF-BOF (Blast Furnace)",
                "page_num": 1,
                "confidence": 0.90
            }
        elif "EAF" in text or "Electric Arc" in text:
            result["production_route"] = {
                "value": "EAF",
                "snippet": "Production Route: EAF (Electric Arc Furnace)",
                "page_num": 1,
                "confidence": 0.90
            }

        # 6. Extract Verifier ID
        ver_match = re.search(r'(?:EU-ACC-[A-Z0-9\-]+|ISO-14065-[A-Z0-9\-]+|VER-[0-9]{4}-[0-9]+|AVR-[A-Z0-9\-]+)', text, re.IGNORECASE)
        if ver_match:
            start_idx = max(0, ver_match.start() - 20)
            end_idx = min(len(text), ver_match.end() + 30)
            result["verifier_accreditation_id"] = {
                "value": ver_match.group(0),
                "snippet": text[start_idx:end_idx].strip(),
                "page_num": 1,
                "confidence": 0.92
            }

        return result
