from models.schemas import SteelCBAMPackage, ExtractedValue

def get_demo_packages():
    # Package A: PASS / Audit-Ready
    package_a = SteelCBAMPackage(
        package_id="pkg_steel_a",
        package_name="Acme Steel Corp - CN 7207 Steel Billets (Audit-Ready / PASS)",
        supplier_name="Acme Steel International Ltd. (Turkey)",
        cn_code="7207.11.00 (Semi-finished products of iron or non-alloy steel)",
        declared_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Supplier_Declaration_Acme_7207.pdf",
            page_num=1,
            snippet="Total Net Quantity: 1,250.00 Metric Tons of CN 7207.11 Steel Billets",
            confidence=0.98
        ),
        invoice_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Commercial_Invoice_INV-2024-889.pdf",
            page_num=1,
            snippet="Line Item 1: Steel Billets Grade Q235, Quantity: 1,250.00 MT @ $680/MT",
            confidence=0.99
        ),
        bol_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Bill_of_Lading_BL-MED-9941.pdf",
            page_num=1,
            snippet="Gross Weight: 1,258.5 MT | Net Weight: 1,250.00 MT",
            confidence=0.97
        ),
        mill_cert_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Mill_Test_Certificate_MTC-88492.pdf",
            page_num=2,
            snippet="Batch Inspection Summary: Total Certified Quantity 1,250.00 MT",
            confidence=0.96
        ),
        heat_batch_ids={
            "supplier_declaration": ExtractedValue(
                value="HEAT-88492-X",
                doc_name="Supplier_Declaration_Acme_7207.pdf",
                page_num=1,
                snippet="Production Heat/Batch reference: HEAT-88492-X",
                confidence=0.99
            ),
            "commercial_invoice": ExtractedValue(
                value="HEAT-88492-X",
                doc_name="Commercial_Invoice_INV-2024-889.pdf",
                page_num=1,
                snippet="Ref Batch / Heat Number: HEAT-88492-X",
                confidence=0.98
            ),
            "bill_of_lading": ExtractedValue(
                value="HEAT-88492-X",
                doc_name="Bill_of_Lading_BL-MED-9941.pdf",
                page_num=1,
                snippet="Cargo Marks: HEAT-88492-X / ACME BILLET 7207",
                confidence=0.95
            ),
            "mill_cert": ExtractedValue(
                value="HEAT-88492-X",
                doc_name="Mill_Test_Certificate_MTC-88492.pdf",
                page_num=1,
                snippet="Heat No: HEAT-88492-X | Chemical Composition Verified",
                confidence=0.99
            ),
            "verifier_statement": ExtractedValue(
                value="HEAT-88492-X",
                doc_name="Accredited_Verifier_Report_AVR-2024-11.pdf",
                page_num=1,
                snippet="Verified Batch Traceability ID: HEAT-88492-X",
                confidence=0.99
            )
        },
        has_supplier_declaration=True,
        has_mill_cert=True,
        has_invoice=True,
        has_bol=True,
        has_verifier_statement=True,
        verifier_accreditation_id=ExtractedValue(
            value="EU-VER-88391-TUR",
            doc_name="Accredited_Verifier_Report_AVR-2024-11.pdf",
            page_num=1,
            snippet="Accreditation Body Ref: ISO 14065 / EU-VER-88391-TUR",
            confidence=0.99
        ),
        specific_emissions_tco2e_t=ExtractedValue(
            value="1.82 tCO2e/t",
            doc_name="Supplier_Declaration_Acme_7207.pdf",
            page_num=2,
            snippet="Direct Specific Embedded Emissions: 1.82 t CO2e / ton steel",
            confidence=0.96
        ),
        production_route=ExtractedValue(
            value="Blast Furnace (BF-BOF)",
            doc_name="Mill_Test_Certificate_MTC-88492.pdf",
            page_num=1,
            snippet="Primary Production Process: Integrated BF-BOF Route",
            confidence=0.97
        )
    )

    # Package B: FAIL / Quantity & Heat Chain Discrepancy
    package_b = SteelCBAMPackage(
        package_id="pkg_steel_b",
        package_name="Global Steel Co - CN 7208 Hot-Rolled Coils (Discrepancies / FAIL)",
        supplier_name="Global Steel Mills Inc. (India)",
        cn_code="7208.38.00 (Flat-rolled products of iron or non-alloy steel, hot-rolled)",
        declared_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Supplier_Declaration_Global_7208.pdf",
            page_num=1,
            snippet="Declared Total Quantity: 1,250.00 Metric Tons",
            confidence=0.98
        ),
        invoice_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Invoice_GSM-9901.pdf",
            page_num=1,
            snippet="Shipped Hot-Rolled Steel Coils: 1,250.00 MT",
            confidence=0.99
        ),
        bol_quantity_mt=ExtractedValue(
            value="1100.0 MT",
            doc_name="Bill_of_Lading_BOL-IND-4412.pdf",
            page_num=1,
            snippet="Consignment Net Weight: 1,100.00 MT (50 Coils)",
            confidence=0.96
        ),
        mill_cert_quantity_mt=ExtractedValue(
            value="1250.0 MT",
            doc_name="Mill_Certificate_MTC-77301.pdf",
            page_num=1,
            snippet="Certified Production Lot Net Weight: 1,250.00 MT",
            confidence=0.97
        ),
        heat_batch_ids={
            "supplier_declaration": ExtractedValue(
                value="HEAT-77301-A",
                doc_name="Supplier_Declaration_Global_7208.pdf",
                page_num=1,
                snippet="Batch Identification: HEAT-77301-A",
                confidence=0.98
            ),
            "commercial_invoice": ExtractedValue(
                value="HEAT-77301-A",
                doc_name="Invoice_GSM-9901.pdf",
                page_num=1,
                snippet="Item Description: Coils Batch HEAT-77301-A",
                confidence=0.98
            ),
            "bill_of_lading": ExtractedValue(
                value="HEAT-77301-A",
                doc_name="Bill_of_Lading_BOL-IND-4412.pdf",
                page_num=1,
                snippet="Marks & Numbers: HEAT-77301-A",
                confidence=0.95
            ),
            "mill_cert": ExtractedValue(
                value="HEAT-77301-B", # MISMATCH!
                doc_name="Mill_Certificate_MTC-77301.pdf",
                page_num=1,
                snippet="Heat Number: HEAT-77301-B",
                confidence=0.97
            ),
            "verifier_statement": ExtractedValue(
                value="HEAT-77301-A",
                doc_name="Verifier_Verification_Statement_AVS-552.pdf",
                page_num=1,
                snippet="Verified Batch Reference: HEAT-77301-A",
                confidence=0.96
            )
        },
        has_supplier_declaration=True,
        has_mill_cert=True,
        has_invoice=True,
        has_bol=True,
        has_verifier_statement=True,
        verifier_accreditation_id=ExtractedValue(
            value="EU-VER-11209-IND",
            doc_name="Verifier_Verification_Statement_AVS-552.pdf",
            page_num=1,
            snippet="Verifier Accreditation No: EU-VER-11209-IND",
            confidence=0.98
        ),
        specific_emissions_tco2e_t=ExtractedValue(
            value="2.10 tCO2e/t",
            doc_name="Supplier_Declaration_Global_7208.pdf",
            page_num=2,
            snippet="Direct Emissions Intensity: 2.10 t CO2e / MT",
            confidence=0.95
        ),
        production_route=ExtractedValue(
            value="Blast Furnace (BF-BOF)",
            doc_name="Supplier_Declaration_Global_7208.pdf",
            page_num=1,
            snippet="Production Route: BF-BOF Integrated Steel Works",
            confidence=0.96
        )
    )

    # Package C: WARNING / Missing Accredited Verifier Statement
    package_c = SteelCBAMPackage(
        package_id="pkg_steel_c",
        package_name="Orient Iron - CN 7214 Rebars (Missing Verifier / WARNING)",
        supplier_name="Orient Iron & Steel Works (Egypt)",
        cn_code="7214.20.00 (Bars and rods of iron or non-alloy steel, deformed)",
        declared_quantity_mt=ExtractedValue(
            value="850.0 MT",
            doc_name="Supplier_Declaration_Orient_7214.pdf",
            page_num=1,
            snippet="Total Shipment Net Weight: 850.00 MT",
            confidence=0.98
        ),
        invoice_quantity_mt=ExtractedValue(
            value="850.0 MT",
            doc_name="Invoice_OIS-4001.pdf",
            page_num=1,
            snippet="Deformed Steel Rebar 12mm: 850.00 MT",
            confidence=0.99
        ),
        bol_quantity_mt=ExtractedValue(
            value="850.0 MT",
            doc_name="Bill_of_Lading_BOL-EGY-9011.pdf",
            page_num=1,
            snippet="Net Weight: 850.00 MT Rebar Bundles",
            confidence=0.97
        ),
        mill_cert_quantity_mt=ExtractedValue(
            value="850.0 MT",
            doc_name="Mill_Test_Report_MTR-99120.pdf",
            page_num=1,
            snippet="Certified Lot Size: 850.00 MT",
            confidence=0.96
        ),
        heat_batch_ids={
            "supplier_declaration": ExtractedValue(
                value="HEAT-99120-E",
                doc_name="Supplier_Declaration_Orient_7214.pdf",
                page_num=1,
                snippet="Heat Identification: HEAT-99120-E",
                confidence=0.98
            ),
            "commercial_invoice": ExtractedValue(
                value="HEAT-99120-E",
                doc_name="Invoice_OIS-4001.pdf",
                page_num=1,
                snippet="Batch: HEAT-99120-E",
                confidence=0.98
            ),
            "bill_of_lading": ExtractedValue(
                value="HEAT-99120-E",
                doc_name="Bill_of_Lading_BOL-EGY-9011.pdf",
                page_num=1,
                snippet="Shipping Marks: HEAT-99120-E",
                confidence=0.96
            ),
            "mill_cert": ExtractedValue(
                value="HEAT-99120-E",
                doc_name="Mill_Test_Report_MTR-99120.pdf",
                page_num=1,
                snippet="Heat No: HEAT-99120-E",
                confidence=0.97
            )
            # NO VERIFIER STATEMENT!
        },
        has_supplier_declaration=True,
        has_mill_cert=True,
        has_invoice=True,
        has_bol=True,
        has_verifier_statement=False, # MISSING DOCUMENT
        verifier_accreditation_id=None,
        specific_emissions_tco2e_t=ExtractedValue(
            value="0.48 tCO2e/t",
            doc_name="Supplier_Declaration_Orient_7214.pdf",
            page_num=2,
            snippet="Specific Direct Emissions: 0.48 t CO2e / MT",
            confidence=0.94
        ),
        production_route=ExtractedValue(
            value="Electric Arc Furnace (EAF)",
            doc_name="Supplier_Declaration_Orient_7214.pdf",
            page_num=1,
            snippet="Production Method: EAF Scrap-Based Steelmaking",
            confidence=0.96
        )
    )

    return {
        "pkg_steel_a": package_a,
        "pkg_steel_b": package_b,
        "pkg_steel_c": package_c
    }
