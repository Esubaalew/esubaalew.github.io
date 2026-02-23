#!/usr/bin/env python3
"""
Download Kidase (ቅዳሴ) PDFs from mytewahdo.org and extract text to
src/content/kidase/<slug>.txt. Uses the same link list as the Kidase index page.
Requires: requests, pdftotext (poppler). Run from project root.
"""
import json
import subprocess
from pathlib import Path

try:
    import requests
except ImportError:
    print("Install requests: pip install requests")
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
LIST_JSON = ROOT / "src" / "content" / "kidase" / "list.json"
PDF_DIR = ROOT / "tmp_kidase_pdfs"
OUT_DIR = ROOT / "src" / "content" / "kidase"

KIDASE_PDF_URLS = {
    "ቅዳሴ ሐዋርያት": "https://mytewahdo.org/wp-content/uploads/2025/06/1-1.pdf",
    "ቅዳሴ እግዚእ": "https://mytewahdo.org/wp-content/uploads/2025/06/7.pdf",
    "ዮሐንስ ወልደ ነጐድጓድ": "https://mytewahdo.org/wp-content/uploads/2025/06/15-2.pdf",
    "ቅዳሴ ማርያም": "https://mytewahdo.org/wp-content/uploads/2025/06/2-1.pdf",
    "ቅዳሴ ሠለስቱ ምዕት": "https://mytewahdo.org/wp-content/uploads/2025/06/8-1.pdf",
    "ቅዳሴ አትናቴዎስ": "https://mytewahdo.org/wp-content/uploads/2025/06/5.pdf",
    "ቅዳሴ ባስልዮስ": "https://mytewahdo.org/wp-content/uploads/2025/06/4.pdf",
    "ቅዳሴ ጎርጎርዮስ የሆሣዕና": "https://mytewahdo.org/wp-content/uploads/2025/04/13.pdf",
    "ቅዳሴ ኤጲፋንዮስ": "https://mytewahdo.org/wp-content/uploads/2025/06/6.pdf",
    "ቅዳሴ ዮሐንስ አፈወርቅ": "https://mytewahdo.org/wp-content/uploads/2025/06/10-1.pdf",
    "ቅዳሴ ቄርሎስ": "https://mytewahdo.org/wp-content/uploads/2025/06/3.pdf",
    "ቅዳሴ ያዕቆብ ዘሥሩግ": "https://mytewahdo.org/wp-content/uploads/2025/06/9-1.pdf",
    "ቅዳሴ ዲዮስቆሮስ": "https://mytewahdo.org/wp-content/uploads/2025/06/12.pdf",
    "ቅዳሴ ዲዮስቆሮስ የትንሣኤ ወቅት": "https://mytewahdo.org/wp-content/uploads/2025/06/e18985e18bb3e188b4-e18bb2e18baee188b5e18986e188aee188b5-e18ba8e189b5e18a95e188a3e18aa4-e18b88e18985e189b5.pdf",
    "ቅዳሴ ጎርጎርዮስ ካልዕ": "https://mytewahdo.org/wp-content/uploads/2025/06/14.pdf",
}


def main():
    if not LIST_JSON.exists():
        print(f"Not found: {LIST_JSON}")
        return
    items = json.loads(LIST_JSON.read_text(encoding="utf-8"))
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for item in items:
        title = item["title"]
        slug = item["slug"]
        url = KIDASE_PDF_URLS.get(title)
        if not url:
            print(f"  Skip (no URL): {title}")
            continue
        pdf_path = PDF_DIR / f"{slug}.pdf"
        print(f"  {slug} ...", end=" ", flush=True)
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            pdf_path.write_bytes(r.content)
        except Exception as e:
            print(f"download failed: {e}")
            continue
        result = subprocess.run(
            ["pdftotext", "-layout", str(pdf_path), "-"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            print(f"pdftotext failed: {result.stderr[:200]}")
            continue
        (OUT_DIR / f"{slug}.txt").write_text(result.stdout, encoding="utf-8")
        print(f"ok ({len(result.stdout)} chars)")
    print("Done. Run build to regenerate Kidase pages.")


if __name__ == "__main__":
    main()
