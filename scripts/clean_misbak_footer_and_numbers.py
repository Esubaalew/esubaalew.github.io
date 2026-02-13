#!/usr/bin/env python3
"""
1. Remove footer lines (Columbus, OHIO, 2020, Ha.De, Ge.TE, ኃ.ደ, ጌ.ተ) from meaning/geez.
2. Convert Western digits to Ge'ez numerals in geez: and meaning: sections only.
"""
import re
from pathlib import Path

# Ge'ez numerals 1–9, 10–90, 100
_GEZ_1_9 = "\u1369\u136a\u136b\u136c\u136d\u136e\u136f\u1370\u1371"
_GEZ_10_90 = "\u1372\u1373\u1374\u1375\u1376\u1377\u1378\u1379\u137a"
_GEZ_100 = "\u137b"

FOOTER_PATTERNS = (
    "Columbus", "OHIO", "2020", "Ha.De", "Ge.TE",
    "ኃ.ደ", "ጌ.ተ", "Ha.de", "Ge.te",
)


def int_to_geez(n: int) -> str:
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
        out.append(_GEZ_10_90[0])
        n -= 10
    if n >= 1:
        out.append(_GEZ_1_9[n - 1])
    return "".join(out)


def is_footer_line(line: str) -> bool:
    return any(p in line for p in FOOTER_PATTERNS)


def western_to_geez_in_text(text: str) -> str:
    return re.sub(r"\d+", lambda m: int_to_geez(int(m.group(0))), text)


def process_body(body: str) -> str:
    # Split into: before geez, geez block, between, meaning block
    if "geez:" not in body or "meaning:" not in body:
        return body

    parts = body.split("meaning:", 1)
    before_meaning = parts[0]
    meaning_part = parts[1] if len(parts) > 1 else ""

    # Split before_meaning into source+geez header and geez lines
    geez_split = before_meaning.split("geez:", 1)
    head = geez_split[0]
    geez_part = geez_split[1] if len(geez_split) > 1 else ""

    # Process geez lines: strip footer, convert digits
    geez_lines = []
    for line in geez_part.splitlines():
        if is_footer_line(line):
            continue
        geez_lines.append(western_to_geez_in_text(line))
    geez_new = "\n".join(geez_lines).rstrip()

    # Process meaning lines: strip footer, convert digits
    meaning_lines = []
    for line in meaning_part.splitlines():
        if is_footer_line(line):
            continue
        meaning_lines.append(western_to_geez_in_text(line))
    meaning_new = "\n".join(meaning_lines).rstrip()

    return head + "geez:\n" + geez_new + "\n\nmeaning:\n" + meaning_new + "\n"


def main():
    root = Path(__file__).resolve().parent.parent
    misbak_dir = root / "src" / "content" / "misbak"
    for md in sorted(misbak_dir.glob("*.md")):
        text = md.read_text(encoding="utf-8")
        if "---" not in text:
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        front = "---" + parts[1] + "---"
        body = parts[2].lstrip("\n")
        new_body = process_body(body)
        if new_body != body:
            md.write_text(front + "\n" + new_body, encoding="utf-8")
            print(md.name)
    print("Done.")


if __name__ == "__main__":
    main()
