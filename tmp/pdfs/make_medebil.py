#!/usr/bin/env python3
"""Turn OCR pages of Keristo1.pdf into መድብል poem pages."""

from __future__ import annotations

import html
import re
from pathlib import Path

OCR = Path("tmp/pdfs/ocr")
OUT = Path("src/content/medebil")

SOURCE_NOTE = (
    "ከገብረ ክርስቶስ ደስታ �SOURCE_NOTE = (
    "ከገብረ ክርስቶስ ደስታ ግጥሞች — ከዛሬይቱ ኢትዮጵያ እና ከ�ቱ ኢትዮጵያ እና ከኢትዮጵያ ድምፅ ጋዜጦች "
    "ተገልብጠው የተገኙት (መስከረም 1947 – ነሐሴ 1961) በፈቃደ አዘዘ። "
    "ከአማር�ደ አዘዘ። "
    "ከአማርኛ ውክፔዲያ Keristo1.pdf"
)

# Book order: (start_page, title, slug)
POEMS = [
    (1, "ሞ�� ተላሌ", "mogn-telale"),
    (3, "ትዝታ", "tizita"),
    (5, "መታሰ��ያ", "metasabiya"),
    (7, "ጦርነት", "torne"),
    (9, "ስ� Book order: (start_page, title, slug)
POEMS = [
    (1, "ሞኝ ተላሌ", "mogn-telale"),
    (3, "ትዝታ", "tizita"),
    (5, "መታሰቢያ", "metasabiya"),
    (7, "ጦርነት", "torne"),
    (9, "ስኳር", "sukar"),
    (10, "ምንድን ነሽ?", "mindin-nesh"),
    (12, "አለርጂክ", "alergik"),
    (13, "ስንኖር", "snenor"),
    (15, "የዓለም መራራነት", "yealem-meraranet"),
    (17, "የባሕር ቅርድዶች", "yebahir-qirddoch"),
    (19, "አንተ ነህ መስከረም", "ante-neh-meskerem"),
    (20, "ቀለም", "qelem"),
    (21, "የሙዚቃ ድምፅ", "yemuziq-dims"),
    (23, "የፍቅር ሰላምታ", "yefiqir-selamta"),
    (25, "የዓለም መጥፊያ", "yealem-metfiya"),
    (26, "ይራመ��ል ገና", "yirametal-gena"),
    (28, "የሚያጽና�    (25, "የዓለም መጥፊያ", "yealem-metfiya"),
    (26, "ይራመዳል ገና", "yirametal-gena"),
    (28, "የሚያጽናኑ", "yemiyatsnanu"),
    (32, "አፅም", "atsm"),
    (34, "ይኸ ጊዜ", "yhe-gize"),
    (37, "የፍቅር ቃጠሎ", "yefiqir-qatelo"),
    (38, "ሰው ሲሸነፍ", "sew-sishenef"),
    (40, "ሰው ግ�
    (38, "ሰው ሲሸነፍ", "sew-sishenef"),
    (40, "ሰው ግሩም ሰው", "sew-grum-sew"),
    (42, "ለአባቴ", "leabate"),
    (45, "እኔ አወድሻለሁ", "ene-awedishalehu"),
    (46, "የ�45, "እኔ አወድሻለሁ", "ene-awedishalehu"),
    (46, "የሞት ዓለም ሞት", "yemot-alem-mot"),
    (47, "ብርሃን ጭላንጭል ፍንጣቂ", "birhan-chilanchil"),
    (48, "ለቡጊ", "lebugi"),
    (49, "የጠፈር ባይተዋር", "yetefir-baytewar"),
]

YEFIQIR = """ጉንጭ�tewar"),
]

YEFIQIR = """ጉንጭሽ ፅጌረዳ
ሞቆት የፈነዳ
አይንሽ የጠዋት ጨረር
የበራ ማለዳ።
የማትጠገ�ዳ።
የማትጠገቢ የሥንዴ ራስ ዛላ
አገዳ ጥንቅሽ
ጠብ አትይ አንጀቴ ባኝክ ብመጥሽ።
ቆንጀ ነሽ አንቺዬ
�ጀ ነሽ አንቺዬ
እሳት ነበልባል ነሽ ንዳድ ባከላቴ
ሆነሻል ሙቀቴ
ሆነ��ል ሕይወቴ።
��ጋለው ትንፋ��ሽ
የሞቀው ምላስሽ
ማር�ሻል ሙቀቴ
ሆነሻል ሕይወቴ።
የጋለው ትንፋሽሽ
የሞቀው ምላስሽ
ማርኮኝ በከንፈርሽ
እጄን ሰጥቻለሁ
እስረኛ ��ኛለሁ።
ያንቀጠቅጠ�ን ሰጥቻለሁ
እስረኛ ሆኛለሁ።
ያንቀጠቅጠኛል ወባ ቅናት ገብቶ
ልቤን አስፈራር��
ትኩሳት አምጥ�ብቶ
ልቤን አስፈራርቶ
ትኩሳት አምጥቶ።
ፍቅርሽ አቃጠለኝ በመልክሽ ልተክዝ
እቀፊኝ ልቀዝቅዝ
ንከሺኝ ልደንዝዝ።""".splitlines()


def clean_line(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^[\d]+\s*$", "", s)
    s = s.replace("፡::", "።").replace(":፡:", "።").replace("::", "።")
    s = s.replace("፡፡", "።").replace("፡:", "።")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def page_lines(n: int) -> list[str]:
    raw = (OCR / f"p-{n:02d}.txt").read_text(encoding="utf-8")
    out = []
    for i, line in enumerate(raw.splitlines()):
        s = clean_line(line)
        if i == 0 and s.isdigit():
            continue
        out.append(s)
    return out


def strip_header(lines: list[str]) -> list[str]:
    header_bits = ("��ሬይቱ", "ተገልብጠው", "ግጥ�        out.append(s)
    return out


def strip_header(lines: list[str]) -> list[str]:
    header_bits = ("ዛሬይቱ", "ተገልብጠው", "ግጥሞች (መስከረም", "በፈቃደ")
    kept = []
    skipping = True
    for line in lines:
        if skipping and any(b in line for b in header_bits):
            continue
        skipping = False
        kept.append(line)
    return kept


def drop_leading_title(lines: list[str], title: str) -> list[str]:
    compact = re.sub(r"\s+", "", title)
    while lines and not lines[0]:
        lines = lines[1:]
    if not lines:
        return lines
    first = re.sub(r"\s+", "", lines[0])
    if first.startswith(compact[:3]) or compact[:3] in first:
        return lines[1:]
    return lines


def poem_html(lines: list[str]) -> str:
    body: list[str] = []
    stanza: list[str] = []
    for line in lines:
        if not line:
            if stanza:
                body.append(stanza)
                stanza = []
            continue
        stanza.append(line)
    if stanza:
        body.append(stanza)
    parts = []
    for i, st in enumerate(body):
        if i:
            parts.append('<div class="poem-break">⁂</div>')
        parts.append('<div class="poem">')
        for j, line in enumerate(st):
            br = "<br>" if j < len(st) - 1 else ""
            parts.append(f"<span>{html.escape(line, quote=False)}</span>{br}")
        parts.append("</div>")
    return "\n".join(parts)


def write_md(n: int, title: str, slug: str, lines: list[str]) -> None:
    num = f"{n:02d}"
    file_slug = f"gkd-{num}-{slug}"
    desc = f"{title} — ግጥም ከገብረ ክርስቶስ ደስታ"
    md = f"""---
title: "{title}"
description: "{desc}"
keywords: "{title}, ገብረ ክርስ�
title: "{title}"
description: "{desc}"
keywords: "{title}, ገብረ ክርስቶስ ደስታ, መድብል, Amharic poetry, Esubalew Chekol"
og_title: "{title}"
og_description: "{desc}"
og_image: "/assets/og-medebil-{file_slug}.png"
og_type: "article"
date: "2026-09-01"
reader_note: "{SOURCE_NOTE}"
---

{poem_html(lines)}

<footer class="poem-source">
<cite>
<span class="poem-source-author">ገብረ ክርስቶስ ደስታ</span>
<span class="poem-source-work">ግጥሞች</span>
<span class="poem-source-pub">መስከረም 1947 – ነሐሴ 1961 · በፈቃደ አዘዘ</span>
</cite>
</footer>
"""
    (OUT / f"{file_slug}.md").write_text(md, encoding="utf-8")


def main() -> None:
    pages = {i: page_lines(i) for i in range(1, 51)}
    pages[1] = strip_header(pages[1])

    for idx, (start, title, slug) in enumerate(POEMS):
        end = POEMS[idx + 1][0] if idx + 1 < len(POEMS) else 51
        lines: list[str] = []
        for p in range(start, end):
            lines.extend(pages[p])
            if p < end - 1:
                lines.append("")
        if slug == "yefiqir-qatelo":
            lines = YEFIQIR
        else:
            lines = drop_leading_title(lines, title)
        # trim trailing blanks
        while lines and not lines[-1]:
            lines.pop()
        write_md(idx + 1, title, slug, lines)
        print(f"{idx+1:02d} {title}  lines={sum(1 for x in lines if x)}")


if __name__ == "__main__":
    main()
