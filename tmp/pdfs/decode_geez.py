#!/usr/bin/env python3
"""Decode Feedel Geez / GeezII encoded bytes to Unicode Ethiopic."""

from __future__ import annotations

import re
from pathlib import Path

MAP = Path(__file__).with_name("maps") / "FeedelGeez.txt"
NUM_MAP = Path(__file__).with_name("maps") / "FeedelGeezII.txt"


def _hex_byte(tok: str) -> int:
    return int(tok[2:], 16)


def parse_icu(path: Path) -> tuple[dict[str, list[int]], list[tuple[bytes, str]]]:
    vars_: dict[str, list[int]] = {}
    rules: list[tuple[bytes, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("::") or line.startswith("$") and "=" not in line:
            continue
        if line.startswith("$") and "=" in line:
            name, rhs = line.split("=", 1)
            name = name.strip()
            rhs = rhs.rstrip(";").strip()
            bytes_ = [int(x, 16) for x in re.findall(r"\\x([0-9a-fA-F]{2})", rhs)]
            vars_[name] = bytes_
            continue
        m = re.match(r"^(.+?)\s*(?:←|↔)\s*(.+?)\s*;?\s*$", line)
        if not m:
            continue
        out, src = m.group(1).strip(), m.group(2).rstrip(";").strip()
        if out.startswith("\\x"):
            continue  # punctuation remaps we handle separately if needed
        seqs = expand_src(src, vars_)
        for seq in seqs:
            if seq:
                rules.append((seq, out))
    # longest first
    rules.sort(key=lambda x: len(x[0]), reverse=True)
    return vars_, rules


def expand_src(src: str, vars_: dict[str, list[int]]) -> list[bytes]:
    tokens = re.findall(r"\\x[0-9a-fA-F]{2}|\$[A-Za-z0-9_]+|.", src.replace(" ", ""))
    options: list[list[int]] = [[]]
    for tok in tokens:
        if tok.startswith("$"):
            alts = vars_.get(tok, [])
            options = [pref + [b] for pref in options for b in alts]
        elif tok.startswith("\\x"):
            options = [pref + [_hex_byte(tok)] for pref in options]
        else:
            options = [pref + [ord(tok)] for pref in options]
    return [bytes(o) for o in options]


def decode(data: bytes, rules: list[tuple[bytes, str]]) -> str:
    i = 0
    out: list[str] = []
    n = len(data)
    while i < n:
        b = data[i]
        if b in (0x0A, 0x0D, 0x09, 0x20):
            out.append(chr(b))
            i += 1
            continue
        matched = False
        for seq, uni in rules:
            if data.startswith(seq, i):
                out.append(uni)
                i += len(seq)
                matched = True
                break
        if not matched:
            out.append(chr(b) if 32 <= b < 127 else f"\\x{b:02x}")
            i += 1
    return "".join(out)


def main() -> None:
    _, rules = parse_icu(MAP)
    # Keep ASCII digits, quotes, and hash as themselves (GeezII numbers collide).
    rules = [(s, u) for s, u in rules if s not in {b"0", b"1", b"2", b"3", b"4", b"5", b"6", b"7", b"8", b"9", b"&", b"#"}]
    rules.sort(key=lambda x: len(x[0]), reverse=True)

    raw = Path("tmp/pdfs/keristo-latin1.txt").read_bytes()
    text = decode(raw, rules)
    Path("tmp/pdfs/keristo-unicode.txt").write_text(text, encoding="utf-8")
    print(text[:2500])


if __name__ == "__main__":
    main()
