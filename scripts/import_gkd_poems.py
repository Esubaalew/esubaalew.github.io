#!/usr/bin/env python3
"""Import Gebre Kristos Desta poems from Keristo1.pdf OCR into መድብል."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OCR = ROOT / "tmp/pdfs/ocr"
OUT = ROOT / "src/content/medebil"
WIKI_JSON = Path.home() / (
    ".cursor/projects/Users-esubalew-open-source-esubalew-portfolio"
    "/agent-tools/a07782d9-a75c-43c3-b928-15e50dbbab90.txt"
)


def u(*codes: int) -> str:
    return "".join(chr(c) for c in codes)


# Titles in book order. Codepoints avoid editor corruption of Ethiopic text.
POEMS: list[tuple[int, str, str]] = [
    (1, u(0x121E, 0x129D, 0x20, 0x1270, 0x120B, 0x120C), "mogn-telale"),
    (3, u(0x1275, 0x12DD, 0x1273), "tizita"),
    (5, u(0x1218, 0x1273, 0x1230, 0x1262, 0x12EB), "metasabiya"),
    (7, u(0x1326, 0x122D, 0x1290, 0x1275), "torne"),
    (9, u(0x1235, 0x12B3, 0x122D), "sukar"),
    (10, u(0x121D, 0x1295, 0x12F5, 0x1295, 0x20, 0x1290, 0x123D, 0x3F), "mindin-nesh"),
    (12, u(0x12A0, 0x1208, 0x122D, 0x1302, 0x12AD), "alergik"),
    (13, u(0x1235, 0x1295, 0x1296, 0x122D), "snenor"),
    (15, u(0x12E8, 0x12D3, 0x1208, 0x121D, 0x20, 0x1218, 0x122B, 0x122B, 0x1290, 0x1275), "yealem-meraranet"),
    (17, u(0x12E8, 0x1263, 0x1215, 0x122D, 0x20, 0x1245, 0x122D, 0x12F5, 0x12F6, 0x127D), "yebahir-qirddoch"),
    (19, u(0x12A0, 0x1295, 0x1270, 0x20, 0x1290, 0x1205, 0x20, 0x1218, 0x1235, 0x12A8, 0x1228, 0x121D), "ante-neh-meskerem"),
    (20, u(0x1240, 0x1208, 0x121D), "qelem"),
    (21, u(0x12E8, 0x1219, 0x12DA, 0x1243, 0x20, 0x12F5, 0x121D, 0x1345), "yemuziq-dims"),
    (23, u(0x12E8, 0x134D, 0x1245, 0x122D, 0x20, 0x1230, 0x120B, 0x121D, 0x1273), "yefiqir-selamta"),
    (25, u(0x12E8, 0x12D3, 0x1208, 0x121D, 0x20, 0x1218, 0x1325, 0x134A, 0x12EB), "yealem-metfiya"),
    (26, u(0x12ED, 0x122B, 0x1218, 0x12F3, 0x120D, 0x20, 0x1308, 0x1293), "yirametal-gena"),
    (28, u(0x12E8, 0x121A, 0x12EB, 0x133D, 0x1293, 0x1291), "yemiyatsnanu"),
    (32, u(0x12D3, 0x1345, 0x121D), "atsm"),
    (34, u(0x12ED, 0x12B8, 0x20, 0x130A, 0x12DC), "yhe-gize"),
    (37, u(0x12E8, 0x134D, 0x1245, 0x122D, 0x20, 0x1243, 0x1320, 0x120E), "yefiqir-qatelo"),
    (38, u(0x1230, 0x12CD, 0x20, 0x1232, 0x1238, 0x1290, 0x134D), "sew-sishenef"),
    (40, u(0x1230, 0x12CD, 0x20, 0x130D, 0x1229, 0x121D, 0x20, 0x1230, 0x12CD), "sew-grum-sew"),
    (42, u(0x1208, 0x12A0, 0x1263, 0x1274), "leabate"),
    (45, u(0x12A5, 0x1294, 0x20, 0x12A0, 0x12C8, 0x12F5, 0x123B, 0x1208, 0x1201), "ene-awedishalehu"),
    (46, u(0x12E8, 0x121E, 0x1275, 0x20, 0x12D3, 0x1208, 0x121D, 0x20, 0x121E, 0x1275), "yemot-alem-mot"),
    (47, u(0x1265, 0x122D, 0x1203, 0x1295, 0x20, 0x132D, 0x120B, 0x1295, 0x132D, 0x120D, 0x20, 0x134D, 0x1295, 0x1323, 0x1242), "birhan-chilanchil"),
    (48, u(0x1208, 0x1261, 0x130A), "lebugi"),
    (49, u(0x12E8, 0x1320, 0x1348, 0x122D, 0x20, 0x1263, 0x12ED, 0x1270, 0x12CB, 0x122D), "yetefir-baytewar"),
]


def source_bits() -> dict[str, str]:
    """Pull credit lines from the OCR header so they stay uncorrupted."""
    raw = (OCR / "p-01.txt").read_text(encoding="utf-8").splitlines()
    author = raw[1].split()[-3] + " " + raw[1].split()[-2] + " " + raw[1].split()[-1]
    work = raw[2].split()[0]
    # "ግጥሞች (መስከረም 1947 - ነሐሴ 1961)"
    dates = raw[2][raw[2].find("(") + 1 : raw[2].rfind(")")].replace("-", "–")
    byline = raw[3].strip()
    ke = u(0x12A8)  # ከ
    # Same shape as Bachir: ከAUTHOR «WORK» (PUB)
    note = f"{ke}{author} \u00ab{work}\u00bb ({dates})"
    return {
        "author": author,
        "work": work,
        "pub": dates,
        "note": note,
    }


def load_yefiqir() -> list[str]:
    if WIKI_JSON.exists():
        data = json.loads(WIKI_JSON.read_text(encoding="utf-8"))
        wt = data["parse"]["wikitext"]["*"]
        lines = []
        capture = False
        for line in wt.splitlines():
            s = line.strip()
            if s.startswith("'''") and u(0x1243, 0x1320, 0x120E) in s:
                capture = True
                continue
            if capture and s.startswith("'''"):
                break
            if capture:
                lines.append(normalize_punct(s))
        lines = [ln for ln in lines if ln]
        if lines:
            spaced: list[str] = []
            for ln in lines:
                spaced.append(ln)
                if ln.endswith(chr(0x1362)):
                    spaced.append("")
            while spaced and not spaced[-1]:
                spaced.pop()
            return spaced
    return page_lines(37)[1:]


def normalize_punct(s: str) -> str:
    s = s.strip()
    s = s.replace("፡::", "።").replace(":፡:", "።").replace("::", "።")
    s = s.replace("፡፡", "።").replace("፡:", "።").replace(":፡", "።")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def page_lines(n: int) -> list[str]:
    raw = (OCR / f"p-{n:02d}.txt").read_text(encoding="utf-8")
    out: list[str] = []
    for line in raw.splitlines():
        s = normalize_punct(line)
        if re.fullmatch(r"\d+", s or ""):
            continue
        out.append(s)
    return out


def strip_header(lines: list[str]) -> list[str]:
    # Keristo1 p.1 always opens with four credit lines, then the first title.
    return lines[4:]


def drop_leading_title(lines: list[str], title: str) -> list[str]:
    while lines and not lines[0]:
        lines = lines[1:]
    if not lines:
        return lines
    compact_title = re.sub(r"[\s!?.]+", "", title)
    compact_first = re.sub(r"[\s!?.]+", "", lines[0])
    if compact_first.startswith(compact_title[:2]) or compact_title[:2] in compact_first:
        return lines[1:]
    # OCR often mangles the title (e.g. first poem); drop a short heading line.
    if len(compact_first) <= 18 and not lines[0].endswith((".", chr(0x1362))):
        return lines[1:]
    return lines


def poem_html(lines: list[str]) -> str:
    stanzas: list[list[str]] = []
    stanza: list[str] = []
    for line in lines:
        if not line:
            if stanza:
                stanzas.append(stanza)
                stanza = []
            continue
        stanza.append(line)
    if stanza:
        stanzas.append(stanza)

    parts: list[str] = []
    for i, st in enumerate(stanzas):
        if i:
            parts.append('<div class="poem-break poem-section-break">⁂</div>')
        parts.append('<div class="poem">')
        for j, line in enumerate(st):
            br = "<br>" if j < len(st) - 1 else ""
            parts.append(f"<span>{html.escape(line, quote=False)}</span>{br}")
        parts.append("</div>")
    return "\n".join(parts)


def write_md(n: int, title: str, slug: str, lines: list[str], src: dict[str, str]) -> Path:
    file_slug = f"gkd-{n:02d}-{slug}"
    desc = f"{title} — {src['work']} {src['author']}"
    medebil = u(0x1218, 0x12F5, 0x1265, 0x120D)
    keywords = f"{title}, {src['author']}, {src['work']}, {medebil}, Amharic poetry, Esubalew Chekol"
    md = f"""---
title: "{title}"
description: "{desc}"
keywords: "{keywords}"
og_title: "{title}"
og_description: "{desc}"
og_image: "/assets/og-medebil-{file_slug}.png"
og_type: "article"
date: "2026-09-01"
reader_note: "{src['note']}"
---

{poem_html(lines)}

<footer class="poem-source">
<cite>
<span class="poem-source-author">{src['author']}</span>
<span class="poem-source-work">{src['work']}</span>
<span class="poem-source-pub">{src['pub']}</span>
</cite>
</footer>
"""
    path = OUT / f"{file_slug}.md"
    path.write_text(md, encoding="utf-8")
    return path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    src = source_bits()
    pages = {i: page_lines(i) for i in range(1, 51)}
    pages[1] = strip_header(pages[1])
    yefiqir = load_yefiqir()

    for idx, (start, title, slug) in enumerate(POEMS):
        end = POEMS[idx + 1][0] if idx + 1 < len(POEMS) else 51
        lines: list[str] = []
        for p in range(start, end):
            chunk = pages[p]
            if lines and chunk and lines[-1] and chunk[0]:
                # page join: keep as same stanza unless OCR already blanked
                pass
            lines.extend(chunk)
        if slug == "yefiqir-qatelo":
            lines = yefiqir
        else:
            lines = drop_leading_title(lines, title)
        while lines and not lines[-1]:
            lines.pop()
        path = write_md(idx + 1, title, slug, lines, src)
        nbody = sum(1 for x in lines if x)
        print(f"{idx + 1:02d} {title}  lines={nbody}  {path.name}")


if __name__ == "__main__":
    main()
