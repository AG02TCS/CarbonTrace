import os
import requests

login_res = requests.post('http://127.0.0.1:8000/api/auth/login', json={'email': 'admin@gmail.com', 'password': 'admin123'})
token = login_res.json()['access_token']
headers = {'Authorization': f'Bearer {token}'}

sample_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sample_test_documents"))

files = [
    ('files', ('1_Supplier_CBAM_Declaration.pdf', open(os.path.join(sample_dir, '1_Supplier_CBAM_Declaration.pdf'), 'rb'), 'application/pdf')),
    ('files', ('2_Commercial_Invoice.pdf', open(os.path.join(sample_dir, '2_Commercial_Invoice.pdf'), 'rb'), 'application/pdf')),
    ('files', ('3_Bill_of_Lading.pdf', open(os.path.join(sample_dir, '3_Bill_of_Lading.pdf'), 'rb'), 'application/pdf')),
    ('files', ('4_Mill_Test_Certificate.pdf', open(os.path.join(sample_dir, '4_Mill_Test_Certificate.pdf'), 'rb'), 'application/pdf')),
    ('files', ('5_Accredited_Verifier_Statement.pdf', open(os.path.join(sample_dir, '5_Accredited_Verifier_Statement.pdf'), 'rb'), 'application/pdf')),
]
data = {
    'package_name': 'Steel Billets (CN 7207) - Test Shipment #8849',
    'supplier_name': 'Tata Special Steels Ltd.',
    'cn_code': 'CN 7207'
}

res = requests.post('http://127.0.0.1:8000/api/packages/upload', headers=headers, data=data, files=files)
print('Response Status Code:', res.status_code)
res_json = res.json()
scorecard = res_json.get('scorecard', {})
print('Created Package ID:', res_json.get('package_id'))
print('Overall Audit Readiness Score:', scorecard.get('overall_score'), '/ 100')
print('Readiness Status:', scorecard.get('readiness_status'))
print('Risk Level:', scorecard.get('risk_level'))
print('Requires Human Review (Guardrail 6):', scorecard.get('requires_human_review'))
print('\nHuman Review Triggers:')
for trig in scorecard.get('human_review_triggers', []):
    print(f'  • {trig}')

print(f'\nDiscrepancies Matrix ({len(scorecard.get("discrepancies", []))} detected):')
for d in scorecard.get('discrepancies', []):
    print(f'  • Metric: {d["metric_name"]}')
    print(f'    Baseline: {d["baseline_doc"]} -> {d["baseline_value"]}')
    print(f'    Conflict: {d["conflicting_doc"]} -> {d["conflicting_value"]}')
    print(f'    Variance: {d["variance"]} (Threshold: {d["threshold"]})')
    print(f'    Pages: {d["pages"]}')

print(f'\nAudit Findings Log ({len(scorecard.get("findings", []))} findings):')
for f in scorecard.get('findings', []):
    print(f'  [{f["severity"]}] {f["title"]} ({f.get("rule_id", "N/A")})')
    print(f'    Category: {f["category"]}')
    print(f'    Explanation: {f["explanation"]}')
