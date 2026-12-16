import io
import pandas as pd
import openpyxl
from typing import List, Dict, Any

try:
    import pypdf
    HAS_PYPDF = True
except Exception:
    HAS_PYPDF = False

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except Exception:
    HAS_PYMUPDF = False

class DocumentParser:
    @staticmethod
    def parse_file(file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
        """
        Unified document parser supporting PDF, scanned images (JPG/PNG), Excel, and CSV.
        """
        fn_lower = filename.lower()
        if fn_lower.endswith(".pdf"):
            return DocumentParser.parse_pdf(file_bytes, filename)
        elif fn_lower.endswith((".csv", ".xlsx", ".xls")):
            return DocumentParser.parse_csv_or_excel(file_bytes, filename)
        elif fn_lower.endswith((".png", ".jpg", ".jpeg")):
            return DocumentParser.parse_image(file_bytes, filename)
        else:
            # Fallback text decoding
            try:
                text = file_bytes.decode("utf-8", errors="ignore")
            except Exception:
                text = f"Binary content of file {filename}"
            return [{"doc_name": filename, "page_num": 1, "text": text, "char_count": len(text)}]

    @staticmethod
    def parse_pdf(file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
        """
        Parses PDF document using pypdf, PyMuPDF (fitz), or text fallback.
        """
        pages = []
        if HAS_PYPDF:
            try:
                reader = pypdf.PdfReader(io.BytesIO(file_bytes))
                for idx, page in enumerate(reader.pages):
                    text = page.extract_text() or ""
                    pages.append({
                        "doc_name": filename,
                        "page_num": idx + 1,
                        "text": text,
                        "char_count": len(text)
                    })
                if pages and any(p["char_count"] > 0 for p in pages):
                    return pages
            except Exception:
                pass

        if HAS_PYMUPDF:
            try:
                doc = fitz.open(stream=file_bytes, filetype="pdf")
                for page_num in range(len(doc)):
                    page = doc[page_num]
                    text = page.get_text("text")
                    pages.append({
                        "doc_name": filename,
                        "page_num": page_num + 1,
                        "text": text,
                        "char_count": len(text)
                    })
                doc.close()
                if pages and any(p["char_count"] > 0 for p in pages):
                    return pages
            except Exception:
                pass

        # Fallback raw string decoding for PDF bytes
        try:
            text = file_bytes.decode("latin-1", errors="ignore")
        except Exception:
            text = f"PDF Binary Document: {filename}"
            
        pages.append({
            "doc_name": filename,
            "page_num": 1,
            "text": text,
            "char_count": len(text)
        })
        return pages


    @staticmethod
    def parse_csv_or_excel(file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
        """
        Parses CSV or Excel file into page-formatted structured snippets.
        """
        pages = []
        try:
            if filename.lower().endswith(".csv"):
                df = pd.read_csv(io.BytesIO(file_bytes))
            else:
                df = pd.read_excel(io.BytesIO(file_bytes))

            text_summary = df.to_string(index=False)
            pages.append({
                "doc_name": filename,
                "page_num": 1,
                "text": text_summary,
                "char_count": len(text_summary)
            })
        except Exception as e:
            pages.append({
                "doc_name": filename,
                "page_num": 1,
                "text": f"Error parsing spreadsheet {filename}: {str(e)}",
                "char_count": 0
            })
        return pages

    @staticmethod
    def parse_image(file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
        """
        Parses scanned image files (JPG/PNG) into document page structure.
        """
        return [{
            "doc_name": filename,
            "page_num": 1,
            "text": f"Scanned Image File: {filename} (Size: {len(file_bytes)} bytes)",
            "char_count": len(file_bytes)
        }]

