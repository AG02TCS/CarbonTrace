import os
import fitz  # PyMuPDF
import re

sample_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sample_test_documents"))

for fname in sorted(os.listdir(sample_dir)):
    if fname.endswith('.pdf'):
        fpath = os.path.join(sample_dir, fname)
        doc = fitz.open(fpath)
        text = ""
        for p in doc:
            text += p.get_text("text") + "\n"
        print(f"=== {fname} ===")
        print(text)
        print("-" * 40)
