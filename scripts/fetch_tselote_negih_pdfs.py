#!/usr/bin/env python3
"""
Download ጸሎተ ነግህ PDFs from list.json and extract text to
src/content/tselote-negih/<slug>.txt. Requires: requests, pdftotext (poppler). Run from project root.
"""
import json
import subprocess
import tempfile
from pathlib import Path

try:
    import requests
except ImportError:
    print("Install requests: pip install requests")
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
LIST_JSON = ROOT / "src" / "content" / "tselote-negih" / "list.json"
OUT_DIR = ROOT / "src" / "content" / "tselote-negih"


def main():
    if not LIST_JSON.exists():
        print(f"Not found: {LIST_JSON}")
        return
    items = json.loads(LIST_JSON.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for item in items:
        title = item.get("title", "")
        slug = item["slug"]
        url = item.get("pdf_url", "")
        if not url:
            print(f"  Skip (no pdf_url): {title}")
            continue
        print(f"  {slug} ...", end=" ", flush=True)
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
                f.write(r.content)
                pdf_path = Path(f.name)
            try:
                result = subprocess.run(
                    ["pdftotext", "-layout", str(pdf_path), "-"],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if result.returncode != 0:
                    print(f"pdftotext failed: {result.stderr[:200] if result.stderr else 'unknown'}")
                else:
                    (OUT_DIR / f"{slug}.txt").write_text(result.stdout, encoding="utf-8")
                    print(f"ok ({len(result.stdout)} chars)")
            finally:
                pdf_path.unlink(missing_ok=True)
        except Exception as e:
            print(f"failed: {e}")
    print("Done. Run build to regenerate ጸሎተ ነግህ pages.")


if __name__ == "__main__":
    main()
