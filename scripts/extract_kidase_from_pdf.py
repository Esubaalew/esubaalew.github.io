#!/usr/bin/env python3
"""
Extract text from Kidase (ኪዳን) PDFs into src/content/kidase/<slug>.txt.
Place PDFs in tmp_kidase_pdfs/ named by slug (e.g. kedase-hawaryat.pdf).
Requires: pdftotext (poppler). Run from project root.
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_JSON = ROOT / "src" / "content" / "kidase" / "list.json"
PDF_DIR = ROOT / "tmp_kidase_pdfs"
OUT_DIR = ROOT / "src" / "content" / "kidase"


def main():
    if not LIST_JSON.exists():
        print(f"Not found: {LIST_JSON}")
        return
    items = json.loads(LIST_JSON.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not PDF_DIR.exists():
        print(f"Create {PDF_DIR} and add PDFs named by slug (e.g. kedase-hawaryat.pdf)")
        return
    for item in items:
        slug = item["slug"]
        pdf = PDF_DIR / f"{slug}.pdf"
        if not pdf.exists():
            continue
        out_txt = OUT_DIR / f"{slug}.txt"
        result = subprocess.run(
            ["pdftotext", "-layout", str(pdf), "-"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            print(f"  pdftotext failed for {slug}:", result.stderr)
            continue
        out_txt.write_text(result.stdout, encoding="utf-8")
        print(f"  {slug}.txt ({len(result.stdout)} chars)")
    print("Done. Run build to regenerate Kidase pages.")


if __name__ == "__main__":
    main()
