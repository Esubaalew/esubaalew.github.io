#!/usr/bin/env python3
"""
Extract text from friday-1.pdf (Himamat / Siklet – ዕለተ ዐርብ ስቅለት) into
src/content/himamat/body.txt so the site can build without the PDF.
Requires: pdftotext (poppler). Run from project root.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "friday-1.pdf"
OUT = ROOT / "src" / "content" / "himamat" / "body.txt"


def main():
    if not PDF.exists():
        print(f"PDF not found: {PDF}")
        print("Place friday-1.pdf in the project root and run again.")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["pdftotext", "-layout", str(PDF), "-"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        print("pdftotext failed:", result.stderr)
        return
    OUT.write_text(result.stdout, encoding="utf-8")
    print(f"Wrote {len(result.stdout)} chars to {OUT}")


if __name__ == "__main__":
    main()
