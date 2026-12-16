import pytest
from fastapi.testclient import TestClient
from main import app, packages_db
from parsers.doc_parser import DocumentParser
from parsers.gemini_extractor import GeminiDocumentExtractor

client = TestClient(app)

def test_document_parser_csv():
    csv_content = b"header1,header2,Quantity\nval1,val2,500.0 MT"
    pages = DocumentParser.parse_file(csv_content, "sample_invoice.csv")
    assert len(pages) == 1
    assert "sample_invoice.csv" in pages[0]["doc_name"]
    assert "500.0 MT" in pages[0]["text"]

def test_document_parser_image():
    img_content = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00"
    pages = DocumentParser.parse_file(img_content, "scanned_declaration.png")
    assert len(pages) == 1
    assert pages[0]["doc_name"] == "scanned_declaration.png"

def test_gemini_extractor_regex_fallback():
    sample_text = """
    COMMERCIAL INVOICE
    Invoice No: INV-2026-991
    Quantity Net Weight: 1,450.5 MT
    Heat No: HEAT-99421-Z
    Production Route: EAF
    Specific Emissions: 1.65 tCO2e/t
    Verifier ID: EU-ACC-VER-99824
    """
    res = GeminiDocumentExtractor._regex_fallback_extraction(sample_text, "Commercial_Invoice_INV.pdf")
    assert res["doc_type"] == "commercial_invoice"
    assert "1450.5" in res["quantity_mt"]["value"]
    assert res["heat_batch_id"]["value"] == "HEAT-99421-Z"
    assert res["production_route"]["value"] == "EAF"

def test_upload_package_endpoint():
    reg = client.post("/api/auth/register", json={
        "name": "Upload Tester",
        "email": "tester@steel.com",
        "password": "Password123!",
        "organization_name": "Test Org"
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    file1 = ("supplier_dec.csv", b"Supplier Declaration\nQuantity: 1200 MT\nHeat ID: HEAT-1100\nRoute: BF-BOF", "text/csv")
    file2 = ("commercial_invoice.csv", b"Commercial Invoice\nQuantity Net: 1200 MT\nHeat Batch: HEAT-1100", "text/csv")
    
    response = client.post(
        "/api/packages/upload",
        data={
            "package_name": "Test Upload Package",
            "supplier_name": "Apex Steel Co",
            "cn_code": "7207.11"
        },
        files=[
            ("files", file1),
            ("files", file2)
        ],
        headers=headers
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "package_id" in data
    assert data["package"]["supplier_name"] == "Apex Steel Co"
    assert data["scorecard"]["package_id"] == data["package_id"]
    assert data["package_id"] in packages_db

def test_review_package_api_endpoint():
    reg = client.post("/api/auth/register", json={
        "name": "Compliance Reviewer",
        "email": "reviewer@steel.com",
        "password": "Password123!",
        "organization_name": "Review Org"
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    file1 = ("supplier_dec.csv", b"Supplier Declaration\nQuantity: 1000 MT\nHeat ID: HEAT-9999\nRoute: EAF", "text/csv")
    upload_res = client.post(
        "/api/packages/upload",
        data={
            "package_name": "Review Test Package",
            "supplier_name": "Review Steel Co",
            "cn_code": "7207.11"
        },
        files=[("files", file1)],
        headers=headers
    ).json()

    pkg_id = upload_res["package_id"]
    assert upload_res["scorecard"]["readiness_status"] == "HUMAN_REVIEW_REQUIRED"
    assert upload_res["scorecard"]["requires_human_review"] is True

    # Submit Compliance Officer Review
    review_res = client.post(
        f"/api/packages/{pkg_id}/review",
        json={
            "action": "ACKNOWLEDGE_AND_OVERRIDE",
            "comments": "Audited with physical records. Exemption acknowledged."
        },
        headers=headers
    )
    assert review_res.status_code == 200
    review_data = review_res.json()
    assert review_data["scorecard"]["is_human_reviewed"] is True
    assert review_data["human_review_log"]["action"] == "ACKNOWLEDGE_AND_OVERRIDE"
    assert review_data["human_review_log"]["reviewer_email"] == "reviewer@steel.com"

