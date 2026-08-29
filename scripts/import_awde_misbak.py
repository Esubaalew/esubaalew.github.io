#!/usr/bin/env python3
"""Add Awde Mehret ምስባክ verses that are not already in src/content/misbak."""
from __future__ import annotations

import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from fetch_awdemehret import fetch, strip_tags  # noqa: E402
from normalize_misbak_source_geez_numbers import int_to_geez  # noqa: E402

MISBAK_DIR = ROOT / "src" / "content" / "misbak"
PUNCT_RE = re.compile(r"[፡።፣፤፥፦·\s\-–—,.'\"()]+")
ETHIOPIC_RE = re.compile(r"[\u1200-\u137F]")


VARIANT = str.maketrans({
    "ስ": "ሰ",
    "ሃ": "ሀ",
    "ቁ": "ቍ",
    "ዕ": "እ",
    "ፅ": "ጽ",
    "ኅ": "ኀ",
})


def compact(text: str) -> str:
    return PUNCT_RE.sub("", (text or "")).translate(VARIANT)


def first_line(text: str) -> str:
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def words(text: str, n: int = 4) -> str:
    return " ".join(PUNCT_RE.sub(" ", text).split()[:n])


def similar(a: str, b: str) -> bool:
    ca, cb = compact(a), compact(b)
    if not ca or not cb:
        return False
    if ca == cb or ca.startswith(cb) or cb.startswith(ca):
        return len(min(ca, cb, key=len)) >= 8
    if words(a) and words(a) == words(b):
        return True
    return SequenceMatcher(None, ca[:20], cb[:20]).ratio() >= 0.86


def parse_existing() -> list[dict]:
    items = []
    for path in sorted(MISBAK_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = ""
        match = re.search(r"^title:\s*(.+)$", text, re.M)
        if match:
            title = match.group(1).strip()
        geez = ""
        if "geez:" in text:
            after = text.split("geez:", 1)[1]
            if "\nmeaning:" in after:
                after = after.split("\nmeaning:", 1)[0]
            geez = after.strip()
        source = ""
        src = re.search(r"^source:\s*(.+)$", text, re.M)
        if src:
            source = src.group(1).strip()
        items.append({
            "path": path,
            "title": title,
            "geez": geez,
            "source": source,
            "first": first_line(geez) or title,
        })
    return items


def parse_source_heading(heading: str) -> str:
    heading = heading.strip()
    heading = re.sub(r"^መዝሙር\s*", "መዝሙረ ዳዊት ", heading)
    heading = re.sub(r"^መዝ\s+", "መዝሙረ ዳዊት ", heading)
    heading = heading.replace("ቁ.", "").replace("ቁ ", "")
    heading = re.sub(r"\s*-\s*", " ፥ ", heading, count=1)
    heading = re.sub(r"\s+", " ", heading).strip(" :-")
    heading = re.sub(r"\d+", lambda m: int_to_geez(int(m.group(0))), heading)
    if heading.startswith("መዝሙረ ዳዊት"):
        return heading
    return f"መዝሙረ ዳዊት {heading}" if heading else ""


def parse_awde(html: str) -> list[dict]:
    rows = []
    for block in re.findall(r'<div id="pageText"[^>]*>(.*?)</div>', html, flags=re.S | re.I):
        source = ""
        geez_parts: list[str] = []
        meaning_parts: list[str] = []
        pending = "geez"
        for match in re.finditer(r"<h3>(.*?)</h3>|<p>(.*?)</p>", block, flags=re.S | re.I):
            if match.group(1) is not None:
                heading = strip_tags(match.group(1))
                compact_heading = heading.replace(" ", "")
                if compact_heading.startswith("ትርጉም"):
                    pending = "meaning"
                elif re.search(r"responsorial", heading, re.I):
                    pending = "skip"
                elif heading.startswith(("መዝ", "መዝሙር")):
                    if not source:
                        source = parse_source_heading(heading)
                    pending = "geez"
                else:
                    pending = "geez"
            else:
                body = strip_tags(match.group(2) or "")
                body = re.sub(r"[ \t]+", " ", body)
                body = re.sub(r"\n{3,}", "\n\n", body).strip()
                if not body or pending == "skip":
                    continue
                if re.search(r"responsorial", body, re.I):
                    body = re.split(r"(?i)responsorial", body, maxsplit=1)[0].strip()
                    if not body:
                        continue
                if pending == "meaning":
                    meaning_parts.append(body)
                else:
                    geez_parts.append(body)
        geez = "\n".join(geez_parts).strip()
        meaning = "\n".join(meaning_parts).strip()
        if "ትርጉም" in geez and not meaning:
            geez, _, rest = geez.partition("ትርጉም")
            meaning = re.sub(r"^[፦:\s]+", "", rest).strip()
            geez = geez.strip()
        lines = [ln.strip() for ln in geez.splitlines() if ln.strip()]
        if lines and re.match(r"^መዝ(ሙር)?\b", lines[0]):
            if not source:
                source = parse_source_heading(lines[0])
            lines = lines[1:]
        geez = "\n".join(lines).strip()
        if not ETHIOPIC_RE.search(geez):
            continue
        rows.append({
            "source": source,
            "geez": geez,
            "meaning": meaning,
            "first": first_line(geez),
        })
    return rows


def source_key(text: str) -> str:
    return compact(re.sub(r"^መዝሙረ\s*ዳዊት", "", text or ""))


def already_have(row: dict, existing: list[dict]) -> bool:
    row_lines = [compact(ln) for ln in row["geez"].splitlines() if compact(ln)]
    row_source = source_key(row.get("source", ""))
    for item in existing:
        if similar(row["first"], item["first"]) or similar(row["first"], item["title"]):
            return True
        if item["geez"] and similar(row["first"], first_line(item["geez"])):
            return True
        body = compact(item["geez"])
        if compact(row["first"]) and compact(row["first"]) in body:
            return True
        overlap = sum(1 for ln in row_lines if len(ln) >= 10 and ln in body)
        if overlap >= 2:
            return True
        if any(len(ln) >= 8 and ln[:8] in body for ln in row_lines[1:]):
            return True
        item_source = source_key(item.get("source", ""))
        if row_source and item_source and (
            row_source == item_source or row_source.startswith(item_source) or item_source.startswith(row_source)
        ):
            return True
    return False


def title_from_geez(geez: str) -> str:
    line = first_line(geez)
    line = line.rstrip("፡፣፤")
    if not line.endswith(("።", "፨")):
        line = line + "።"
    return line


def write_new(rows: list[dict]) -> list[Path]:
    used_nums = []
    for path in MISBAK_DIR.glob("*.md"):
        match = re.match(r"^(\d+)-", path.name)
        if match:
            used_nums.append(int(match.group(1)))
    next_num = max(used_nums, default=0) + 1
    written = []
    for i, row in enumerate(rows, start=1):
        num = next_num + i - 1
        num_str = f"{num:03d}"
        slug = f"awde-{i}"
        title = title_from_geez(row["geez"])
        path = MISBAK_DIR / f"{num_str}-{slug}.md"
        if not row["source"]:
            if "ዳኅናሃ ለኢየሩሳሌም" in row["geez"]:
                row["source"] = "መዝሙረ ዳዊት ፻፳፩ ፥ ፮"
                row["meaning"] = row["meaning"] or (
                    "ለኢየሩሳሌም ሰላምን ለምኑ።\n"
                    "ስምህን ለሚወዱ ደስታ ይሁን።\n"
                    "በኃይልህ ውስጥ ሰላም ይሁን።"
                )
            elif "ህየንተ አበውኪ" in row["geez"]:
                row["source"] = "መዝሙረ ዳዊት ፵፬ ፥ ፲፮"
                row["meaning"] = row["meaning"] or (
                    "በአባቶችሽ ፋንታ ልጆች ይወለዱልሻል።\n"
                    "በምድር ሁሉ ላይ መሳፍንት ታደርጊያቸዋለሽ።\n"
                    "ስምሽንም በትውልድ ሁሉ ያስባሉ።"
                )
        content = (
            f"---\n"
            f"title: {title}\n"
            f"slug: {slug}\n"
            f'title_transliterated: ""\n'
            f"description: {title} ምስባክ - Misbak responsorial psalm in Ge'ez with Amharic translation.\n"
            f"keywords: ምስባክ, Misbak, መዝሙረ ዳዊት, Ethiopian Orthodox, awdemehret\n"
            f"og:title: {title} - ምስባክ\n"
            f"og:description: {title}\n"
            f"og:image: /assets/og-misbak-{num_str}-{slug}.png\n"
            f"---\n"
            f"source: {row['source']}\n"
            f"\n"
            f"geez:\n"
            f"\n"
            f"\n"
            f"{row['geez']}\n"
            f"\n"
            f"meaning:\n"
            f"\n"
            f"\n"
            f"{row['meaning']}\n"
        )
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written


def main() -> None:
    html = fetch("https://awdemehret.org/apps/book/viewBook.php?bid=mbk")
    if not html:
        raise SystemExit("Could not fetch Awde Mehret mbk")
    existing = parse_existing()
    awde = parse_awde(html)
    unique: list[dict] = []
    seen: list[dict] = []
    skipped_dup_awde = 0
    skipped_have = 0
    for row in awde:
        if any(similar(row["first"], prev["first"]) for prev in seen):
            skipped_dup_awde += 1
            continue
        seen.append(row)
        if already_have(row, existing):
            skipped_have += 1
            continue
        unique.append(row)
    print(f"existing: {len(existing)}")
    print(f"awde rows: {len(awde)}")
    print(f"awde unique: {len(seen)}")
    print(f"already on site: {skipped_have}")
    print(f"awde self-dups: {skipped_dup_awde}")
    print(f"to add: {len(unique)}")
    for row in unique:
        print(f"  + {row['first'][:80]}")
    if "--dry-run" in sys.argv:
        return
    written = write_new(unique)
    print(f"wrote {len(written)} files")


if __name__ == "__main__":
    main()
