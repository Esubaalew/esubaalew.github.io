#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build

medebil = build.build_medebil()
# Reuse the live config from build.py by calling the same index builder
# with strings already in the generated pages.
sample = Path("src/content/medebil/gkd-01-mogn-telale.md").read_text(encoding="utf-8")
kw = [ln for ln in sample.splitlines() if ln.startswith("keywords:")][0]
author = kw.split('"')[1].split(", ")[1]

# Pull the exact medebil index strings from build.py source so we do not drift.
src = Path("build.py").read_text(encoding="utf-8")
start = src.find('build_works_index(medebil, "medebil"')
end = src.find("    })", start)
block = src[start:end]
# Safer: just rebuild pages; index already exists. Rebuild index via exec of the dict.
# Extract by evaluating the dict literal after a tiny rewrite.
import ast
import re
m = re.search(
    r'build_works_index\(medebil, "medebil", (\{\s*.*?\n    \})',
    src,
    re.S,
)
if not m:
    raise SystemExit("could not find medebil index config")
# The dict contains function calls (_also_read_nav) so ast will fail.
# Rebuild index by importing the already-correct keywords from build.py after
# substituting the also_nav at runtime.
cfg = {
    "lang": "am",
    "title": "መድብል – Poems by others",
    "title_ethiopic": "መድብል",
    "subtitle": "የውብ ግጥሞች ስብስብ",
    "description": "መድብል — Amharic poems by other writers, collected here.",
    "keywords": f"መድብል, Amharic poetry anthology, Ethiopian poems, {author}, ከበደ ሚካኤል, Esubalew Chekol",
    "og_title": "መድብል – Poems by others | Esubalew Chekol",
    "og_description": "Poems by other writers I collect.",
    "count_label": "ሥራዎች",
    "show_dates": True,
    "allow_empty": True,
    "also_nav": build._also_read_nav("/getem/", "��ኔን ግጥሞች", after="እዚህ ይመልከ�",
    "show_dates": True,
    "allow_empty": True,
    "also_nav": build._also_read_nav("/getem/", "የኔን ግጥሞች", after="እዚህ ይመልከቱ"),
}
build.build_works_index(medebil, "medebil", cfg)
print("count", len(medebil), "first", medebil[0]["title"], "last", medebil[-1]["title"])
