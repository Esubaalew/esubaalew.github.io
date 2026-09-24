#!/usr/bin/env python3
from pathlib import Path
import re

root = Path("src/content/medebil")
skip = {"gkd-20-yefiqir-qatelo.md"}

for p in sorted(root.glob("gkd-*.md")):
    if p.name in skip:
        continue
    text = p.read_text(encoding="utf-8")
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        print("skip", p.name)
        continue
    fm, body = parts[1], parts[2]
    spans = re.findall(r"<span>(.*?)</span>", body, re.S)
    footer_m = re.search(r"<footer class=\"poem-source\">.*?</footer>", body, re.S)
    if not spans or not footer_m:
        print("skip", p.name)
        continue
    lines = []
    for i, s in enumerate(spans):
        br = "<br>" if i < len(spans) - 1 else ""
        lines.append(f"<span>{s}</span>{br}")
    new_body = '<div class="poem">\n' + "\n".join(lines) + "\n</div>\n\n" + footer_m.group(0) + "\n"
    p.write_text("---\n" + fm + "---\n\n" + new_body, encoding="utf-8")
    print(p.name, len(spans))

# Fix last-line OCR of first poem: mangled title word.
p = root / "gkd-01-mogn-telale.md"
t = p.read_text(encoding="utf-8")
# U+121E U+129D = correct first word of title
good = "\u121e\u129d"
# OCR often wrote a wrong second syllable; replace the known bad token if present.
bad = "\u121e\u1350"  # mo + pe
if bad in t:
    t = t.replace(bad, good)
    p.write_text(t, encoding="utf-8")
    print("fixed first-poem last line")
else:
    print("no bad token")
