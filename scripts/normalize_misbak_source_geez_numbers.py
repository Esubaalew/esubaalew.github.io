#!/usr/bin/env python3
"""Convert Western digits in misbak source lines to Ge'ez numerals (in-place)."""
import re
from pathlib import Path


_GEZ_1_9 = "\u1369\u136a\u136b\u136c\u136d\u136e\u136f\u1370\u1371"
_GEZ_10_90 = "\u1372\u1373\u1374\u1375\u1376\u1377\u1378\u1379\u137a"
_GEZ_100 = "\u137b"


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


def main():
    root = Path(__file__).resolve().parent.parent
    misbak_dir = root / "src" / "content" / "misbak"
    for md in sorted(misbak_dir.glob("*.md")):
        lines = md.read_text(encoding="utf-8").splitlines()
        changed = False
        for i, line in enumerate(lines):
            if line.strip().startswith("source:"):
                new_line = re.sub(r"\d+", lambda m: int_to_geez(int(m.group(0))), line)
                if new_line != line:
                    lines[i] = new_line
                    changed = True
                break
        if changed:
            md.write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(md.name)
    print("Done.")


if __name__ == "__main__":
    main()
