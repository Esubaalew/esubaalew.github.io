#!/usr/bin/env python3
"""
Download each misbak PDF from mytewahdo.org, extract text with pdftotext,
parse source/geez/meaning, and update the corresponding .md file.
Source lines use Ge'ez (Ethiopic) numerals instead of Western digits.
Requires: pdftotext (poppler).
"""
import re
import subprocess
import urllib.request
from pathlib import Path

BASE_URL = "https://mytewahdo.org/wp-content/uploads/2025/04/"

# Ge'ez/Ethiopic numerals: 1–9, 10–90, 100 (Unicode)
_GEZ_1_9 = "\u1369\u136a\u136b\u136c\u136d\u136e\u136f\u1370\u1371"   # ፩–፱
_GEZ_10_90 = "\u1372\u1373\u1374\u1375\u1376\u1377\u1378\u1379\u137a"  # ፲–፺
_GEZ_100 = "\u137b"   # ፻


def _int_to_geez(n: int) -> str:
    """Convert integer 1–999 to Ge'ez numeral string."""
    if n <= 0 or n >= 1000:
        return str(n)
    out = []
    if n >= 100:
        out.append(_GEZ_100)
        n -= 100
    if n >= 20:
        out.append(_GEZ_10_90[n // 10 - 1])
        n -= (n // 10) * 10
    elif n >= 10:
        out.append(_GEZ_10_90[0])  # ፲
        n -= 10
    if n >= 1:
        out.append(_GEZ_1_9[n - 1])
    return "".join(out)


def _source_western_to_geez(source: str) -> str:
    """Replace Western digit runs in source line with Ge'ez numerals."""
    def repl(m: re.Match) -> str:
        try:
            return _int_to_geez(int(m.group(0)))
        except ValueError:
            return m.group(0)
    return re.sub(r"\d+", repl, source)


def _western_to_geez_in_text(text: str) -> str:
    """Replace Western digit runs with Ge'ez numerals (for geez/meaning lines)."""
    return re.sub(r"\d+", lambda m: _int_to_geez(int(m.group(0))), text)


# Footer line substrings to strip from PDF text (copyright/attribution)
_FOOTER_SUBSTRINGS = (
    "Columbus", "OHIO", "2020", "Ha.De", "Ge.TE", "ኃ.ደ", "ጌ.ተ",
)


def _is_footer_line(line: str) -> bool:
    return any(s in line for s in _FOOTER_SUBSTRINGS)

# PDF filename for each index 1..103 (index 103 = 122.pdf)
def pdf_name_for_index(i: int) -> str:
    if i == 1:
        return "habu-1.pdf"
    if i == 2:
        return "habu2.pdf"  # no hyphen on site
    if 3 <= i <= 102:
        return f"habu-{i}.pdf"
    if i == 103:
        return "122.pdf"
    return f"habu-{i}.pdf"


def download_pdf(url: str, path: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            path.write_bytes(r.read())
        return True
    except Exception as e:
        print(f"  Download error: {e}")
        return False


def extract_text(pdf_path: Path) -> str:
    try:
        out = subprocess.run(
            ["pdftotext", "-layout", str(pdf_path), "-"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if out.returncode == 0 and out.stdout:
            return out.stdout
        return ""
    except Exception as e:
        print(f"  pdftotext error: {e}")
        return ""


def parse_pdf_text(raw: str) -> dict:
    """Return {source, geez, meaning}. Ge'ez and meaning are newline-separated lines."""
    out = {"source": "", "geez": "", "meaning": ""}
    if not raw or "ትርጉም" not in raw:
        return out

    before, _, after = raw.partition("ትርጉም")
    lines_before = [ln.strip() for ln in before.splitlines() if ln.strip()]
    lines_after = [ln.strip() for ln in after.splitlines() if ln.strip()]

    # Source: first line that looks like a reference (መዝሙረ or ዳዊት)
    source_line = None
    geez_lines = []
    for ln in lines_before:
        if "መዝሙረ" in ln or "ዳዊት" in ln:
            if source_line is None:
                source_line = ln
            else:
                geez_lines.append(ln)
        else:
            geez_lines.append(ln)

    raw_source = source_line.strip() if source_line else ""
    out["source"] = _source_western_to_geez(raw_source)
    # Strip footer lines and convert Western digits to Ge'ez in geez and meaning
    geez_clean = [
        _western_to_geez_in_text(ln) for ln in geez_lines
        if not _is_footer_line(ln)
    ]
    meaning_clean = [
        _western_to_geez_in_text(ln) for ln in lines_after
        if not _is_footer_line(ln)
    ]
    out["geez"] = "\n".join(geez_clean).strip()
    out["meaning"] = "\n".join(meaning_clean).strip()
    return out


def read_md(path: Path) -> tuple[str, str]:
    """Return (frontmatter_block, body)."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return "", text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "", text
    return "---" + parts[1] + "---", parts[2].lstrip("\n")


def write_md(path: Path, frontmatter: str, content: dict) -> None:
    body = f"""source: {content['source']}

geez:
{content['geez']}

meaning:
{content['meaning']}
"""
    path.write_text(frontmatter + "\n" + body, encoding="utf-8")


def main():
    root = Path(__file__).resolve().parent.parent
    misbak_dir = root / "src" / "content" / "misbak"
    tmp_dir = root / "tmp_misbak_pdfs"
    tmp_dir.mkdir(exist_ok=True)

    md_files = sorted(misbak_dir.glob("*.md"))
    if len(md_files) != 103:
        print(f"Expected 103 .md files, found {len(md_files)}")
        return

    ok = 0
    fail = 0
    for i, md_file in enumerate(md_files):
        idx = i + 1
        pdf_name = pdf_name_for_index(idx)
        url = BASE_URL + pdf_name
        pdf_path = tmp_dir / pdf_name

        print(f"[{idx}/103] {pdf_name} ... ", end="", flush=True)

        if not download_pdf(url, pdf_path):
            fail += 1
            print("download failed")
            continue

        raw = extract_text(pdf_path)
        if not raw:
            fail += 1
            print("no text")
            continue

        parsed = parse_pdf_text(raw)
        if not parsed["geez"] and not parsed["meaning"]:
            # Maybe different layout; keep source if we got it
            pass

        front, _ = read_md(md_file)
        write_md(md_file, front, parsed)
        ok += 1
        print("ok")

    print(f"\nDone: {ok} updated, {fail} failed.")
    print(f"Temp PDFs in {tmp_dir} (you can delete).")


if __name__ == "__main__":
    main()
