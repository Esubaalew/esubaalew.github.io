#!/usr/bin/env python3
"""
Generate Amharic Fidel pronunciation MP3 clips via edge-tts.

Reads src/data/fidel.json and writes one MP3 per audio_slug under
src/assets/audio/fidel/. Skips existing files so native recordings can
replace any clip by overwriting its MP3.

Usage:
  python scripts/generate_fidel_audio.py
  python scripts/generate_fidel_audio.py --force
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
FIDEL_PATH = ROOT / "src" / "data" / "fidel.json"
OUT_DIR = ROOT / "src" / "assets" / "audio" / "fidel"
VOICE = "am-ET-MekdesNeural"


def collect_slugs(data: dict) -> dict[str, tuple[str, str]]:
    mapping: dict[str, tuple[str, str]] = {}
    for family in data.get("families", []):
        for letter in family.get("letters", []) + family.get("labialized", []):
            slug = letter.get("audio_slug")
            ch = letter.get("char")
            roman = letter.get("roman", slug)
            if slug and ch:
                mapping[slug] = (ch, roman)
    return mapping


async def generate_one(char: str, roman: str, out_path: Path) -> None:
    import edge_tts

    for text in (char, roman):
        try:
            communicate = edge_tts.Communicate(text, VOICE)
            tmp = out_path.with_suffix(".mp3.tmp")
            await communicate.save(str(tmp))
            if tmp.stat().st_size > 0:
                tmp.rename(out_path)
                return
            tmp.unlink(missing_ok=True)
        except Exception:
            continue
    raise RuntimeError(f"No audio for {char} ({roman})")


async def main_async(force: bool) -> int:
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        print("Install edge-tts: pip install edge-tts", file=sys.stderr)
        return 1

    data = json.loads(FIDEL_PATH.read_text(encoding="utf-8"))
    slugs = collect_slugs(data)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    generated = skipped = failed = 0
    for slug, (char, roman) in sorted(slugs.items()):
        out_path = OUT_DIR / f"{slug}.mp3"
        if out_path.exists() and not force:
            skipped += 1
            continue
        try:
            await generate_one(char, roman, out_path)
            generated += 1
            if generated % 25 == 0:
                print(f"  … {generated} generated")
        except Exception as exc:
            print(f"  fail {slug} ({char}): {exc}", file=sys.stderr)
            failed += 1

    print(f"Audio: {generated} generated, {skipped} skipped, {failed} failed")
    return 0 if failed == 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main_async(args.force)))


if __name__ == "__main__":
    main()
