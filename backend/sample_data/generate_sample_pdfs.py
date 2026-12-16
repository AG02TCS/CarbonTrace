import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sample_test_documents"))
os.makedirs(OUTPUT_DIR, exist_ok=True)

def build_pdf(filepath: str, title: str, subtitle: str, metadata_rows: list, sections: list):
    doc = SimpleDocTemplate(
        filepath,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontSize=16,
        leading=20,
        textColor=colors.HexColor('#0F172A'),
        spaceAfter=3
    )

    sub_style = ParagraphStyle(
        'DocSub',
        parent=styles['Normal'],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#475569'),
        spaceAfter=10
    )

    head_style = ParagraphStyle(
        'SectionHead',
        parent=styles['Heading2'],
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#1E293B'),
        spaceBefore=8,
        spaceAfter=4
    )

    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor('#334155')
    )

    table_header_style = ParagraphStyle(
        'TableHead',
        parent=styles['Normal'],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor('#0F172A'),
        fontName='Helvetica-Bold'
    )

    story = []
    story.append(Paragraph(title, title_style))
    story.append(Paragraph(subtitle, sub_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#2563EB'), spaceAfter=10))

    if metadata_rows:
        meta_table_data = [
            [Paragraph(f"<b>{k}:</b>", body_style), Paragraph(str(v), body_style)]
            for k, v in metadata_rows
        ]
        t_meta = Table(meta_table_data, colWidths=[150, 390])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
            ('PADDING', (0,0), (-1,-1), 4),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 8))

    for sec_title, sec_content in sections:
        if sec_title:
            story.append(Paragraph(sec_title, head_style))
        if isinstance(sec_content, str):
            story.append(Paragraph(sec_content, body_style))
            story.append(Spacer(1, 6))
        elif isinstance(sec_content, list):
            # Table data
            formatted_table_data = []
            for row_idx, row in enumerate(sec_content):
                formatted_row = []
                for cell in row:
                    style_to_use = table_header_style if row_idx == 0 else body_style
                    formatted_row.append(Paragraph(str(cell), style_to_use))
                formatted_table_data.append(formatted_row)
            
            t = Table(formatted_table_data, colWidths=[540 // len(sec_content[0])] * len(sec_content[0]))
            t.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#E2E8F0')),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
                ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#94A3B8')),
                ('PADDING', (0,0), (-1,-1), 4),
            ]))
            story.append(t)
            story.append(Spacer(1, 8))

    doc.build(story)
    print(f"Generated: {filepath}")

def generate_all_samples():
    print(f"Target Output Directory: {OUTPUT_DIR}")

    # 1. Supplier CBAM Declaration
    build_pdf(
        filepath=os.path.join(OUTPUT_DIR, "1_Supplier_CBAM_Declaration.pdf"),
        title="SUPPLIER CBAM EMBEDDED EMISSIONS DECLARATION",
        subtitle="Mandatory Declaration under Implementing Regulation (EU) 2023/1773 Article 3 for Steel Goods",
        metadata_rows=[
            ("Declaration Reference", "CBAM-DECL-2026-IN-7207"),
            ("Declarant / Supplier Name", "Tata Special Steels Ltd. (Jamshedpur Works)"),
            ("EU Importer / Declarant", "EuroMetals GmbH, Port of Hamburg, Germany"),
            ("Installation ID", "INST-IN-98214 (Blast Furnace Complex)"),
            ("Customs CN Code", "CN 7207 11 00 (Semi-finished steel billets)"),
            ("Declared Net Mass / Weight", "1250.0 MT"),
            ("Traceability Heat / Batch ID", "HT-88492-X"),
            ("Production Route", "BF-BOF (Blast Furnace - Basic Oxygen Furnace)"),
            ("Specific Direct Embedded Emissions", "1.92 tCO2e/t steel"),
            ("Specific Indirect Embedded Emissions", "0.24 tCO2e/t steel")
        ],
        sections=[
            ("1. Production Process & Precursor System Boundaries",
             "The declared semi-finished steel billets (CN 7207) were produced via the integrated Blast Furnace - Basic Oxygen Furnace (BF-BOF) route. Precursor inputs include liquid pig iron and sinter produced at Installation INST-IN-98214. All direct Scope 1 greenhouse gas emissions have been calculated using continuous emissions monitoring systems (CEMS) and mass balance methodology in compliance with Regulation (EU) 2023/956 Annex IV."),
            ("2. Declaration Confirmation & Legal Attestation",
             "We hereby certify under penalty of law that the declared net mass of 1250.0 MT, heat identification HT-88492-X, and specific direct embedded emissions of 1.92 tCO2e/t are accurate and verifiable against production logbooks, invoices, and independent third-party verification statements.")
        ]
    )

    # 2. Commercial Invoice
    build_pdf(
        filepath=os.path.join(OUTPUT_DIR, "2_Commercial_Invoice.pdf"),
        title="COMMERCIAL CUSTOMS INVOICE",
        subtitle="Commercial Customs Transaction & Billing Document",
        metadata_rows=[
            ("Commercial Invoice No", "INV-2026-8849"),
            ("Invoice Date", "2026-03-14"),
            ("Seller / Exporter", "Tata Special Steels Ltd., Jamshedpur, India"),
            ("Buyer / Consignee", "EuroMetals GmbH, Speicherstadt 12, 20457 Hamburg, Germany"),
            ("Contract Reference", "CONTRACT-EU-STEEL-7207"),
            ("Payment Terms", "Letter of Credit (LC) at Sight - CIF Hamburg"),
            ("Declared Total Quantity / Net Mass", "1250.0 MT"),
            ("Heat / Batch ID", "HT-88492-X")
        ],
        sections=[
            ("Line Items & Commodity Description", [
                ["Item No", "Commodity Description", "CN Code", "Heat/Batch Ref", "Quantity (MT)", "Unit Price (EUR)", "Total Amount (EUR)"],
                ["01", "Prime Concast Steel Billets 150x150mm S275JR", "7207 11 00", "HT-88492-X", "1250.0 MT", "€650.00", "€812,500.00"]
            ]),
            ("Invoicing & Weight Certification Notes",
             "Net invoiced weight is 1250.0 MT net. Cargo corresponds to Heat No: HT-88492-X as certified in Mill Test Certificate MTC-88492. Goods supplied under European Community customs tariff heading 7207.")
        ]
    )

    # 3. Bill of Lading (Contains deliberate weight variance 1248.6 MT and Heat ID HT-99321-Y)
    build_pdf(
        filepath=os.path.join(OUTPUT_DIR, "3_Bill_of_Lading.pdf"),
        title="OCEAN BILL OF LADING (NEGOTIABLE)",
        subtitle="International Maritime Transport & Custody Transfer Document",
        metadata_rows=[
            ("Bill of Lading No", "BL-MAERSK-992144"),
            ("Ocean Vessel / Voyage", "MV Atlantic Pioneer / Voyage 042W"),
            ("Port of Loading", "Port of Mumbai (INBOM), India"),
            ("Port of Discharge", "Port of Hamburg (DEHAM), Germany"),
            ("Shipper", "Tata Special Steels Ltd., India"),
            ("Consignee", "To the Order of EuroMetals GmbH, Germany"),
            ("Total Declared Net Mass / Weight", "1248.6 MT"),
            ("Heat / Batch Identification", "HT-99321-Y")
        ],
        sections=[
            ("Cargo Description & Discrepancy Note", [
                ["Container / Hold No", "Goods Description", "Gross Weight (MT)", "Net Weight (MT)", "Heat / Lot Reference"],
                ["Hold #2 & #3", "Steel Billets 150x150x12000mm (CN 7207)", "1252.20 MT", "1248.6 MT", "HT-99321-Y"]
            ]),
            ("Carrier Endorsement & Port Stamp",
             "Shipped on board in apparent good order and condition. Net cargo weight loaded: 1248.6 MT. Manifested Lot Ref: HT-99321-Y. Clean on Board stamped at Mumbai Port Authority.")
        ]
    )

    # 4. Mill Test Certificate (MTC)
    build_pdf(
        filepath=os.path.join(OUTPUT_DIR, "4_Mill_Test_Certificate.pdf"),
        title="MILL TEST CERTIFICATE (EN 10204 3.1)",
        subtitle="Inspection Certificate for Steel Products & Chemical Analysis",
        metadata_rows=[
            ("Certificate No", "MTC-88492-EN10204"),
            ("Manufacturer Plant", "Steel Melting Shop & Continuous Casting Plant #2, INST-IN-98214"),
            ("Product Type", "Continuous Cast Steel Billets (Square 150mm)"),
            ("Standard & Grade", "EN 10025-2:2019 / Grade S275JR"),
            ("Heat / Cast Identification No", "HT-88492-X"),
            ("Total Certified Net Weight", "1250.0 MT"),
            ("Production Route", "BF-BOF (Blast Furnace - Basic Oxygen Furnace)")
        ],
        sections=[
            ("Chemical Composition Analysis (Heat HT-88492-X)", [
                ["C %", "Mn %", "Si %", "P %", "S %", "N %", "CEV %"],
                ["0.16", "1.22", "0.21", "0.018", "0.012", "0.007", "0.38"]
            ]),
            ("Mechanical Tensile & Yield Properties", [
                ["Yield Strength ReH (MPa)", "Tensile Strength Rm (MPa)", "Elongation A5 (%)", "Impact Energy (Charpy V at 20°C)"],
                ["295 MPa", "445 MPa", "28.5%", "48 Joules"]
            ]),
            ("Quality Assurance Certification",
             "We hereby certify that the material described above (Total Net Mass: 1250.0 MT, Heat No: HT-88492-X) has been tested and complies with the requirements of the applicable product standard EN 10025-2 and European CBAM traceability requirements.")
        ]
    )

    # 5. Accredited Verifier Statement
    build_pdf(
        filepath=os.path.join(OUTPUT_DIR, "5_Accredited_Verifier_Statement.pdf"),
        title="INDEPENDENT ACCREDITED VERIFIER STATEMENT (AVR)",
        subtitle="Third-Party Verification Statement under Regulation (EU) 2018/2067 & CBAM Regulation (EU) 2023/956",
        metadata_rows=[
            ("Verification Report Reference", "AVR-TUV-2026-99824"),
            ("Accredited Verification Body", "TÜV Rheinland Carbon Services B.V."),
            ("NAB Accreditation ID", "EU-ACC-VER-99824"),
            ("Accreditation Standard", "EN ISO 14065:2020 / Commission Implementing Regulation (EU) 2018/2067"),
            ("Target Installation", "Tata Special Steels Ltd. (Installation ID: INST-IN-98214)"),
            ("Goods Scope", "CN 7207 (Semi-finished products of iron or non-alloy steel)"),
            ("Verified Specific Direct Emissions", "1.92 tCO2e/t steel"),
            ("Verification Opinion Status", "UNRESERVED POSITIVE OPINION (VERIFIED WITHOUT LIMITATION)")
        ],
        sections=[
            ("1. Verification Scope & Methodology",
             "TÜV Rheinland Carbon Services has conducted an independent third-party verification of the greenhouse gas emissions data reported for Installation INST-IN-98214 for steel billet production (CN 7207) via the BF-BOF route. The verification audit was conducted in accordance with ISO 14064-3 and Article 8 of Regulation (EU) 2023/956."),
            ("2. Verification Conclusion & Accreditation Identifier",
             "Based on the verification process, there is reasonable assurance that the reported specific direct embedded emissions of 1.92 tCO2e/t steel are free from material misstatements and calculated in full conformance with CBAM Implementing Regulation (EU) 2023/1773. Accreditation reference EU-ACC-VER-99824 is active under the European National Accreditation Body.")
        ]
    )

if __name__ == "__main__":
    generate_all_samples()
