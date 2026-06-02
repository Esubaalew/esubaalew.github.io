#!/usr/bin/env python3
"""Add audio_slug, lookalike_groups, punctuation, and mouth_diagram to fidel.json."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
FIDEL_PATH = ROOT / "src" / "data" / "fidel.json"


def roman_to_audio_slug(roman: str) -> str:
    """Convert romanization to ASCII-safe audio filename slug."""
    s = roman.lower().strip()
    s = s.replace("ä", "ae").replace("ə", "ix").replace("ö", "o").replace("ü", "u")
    s = s.replace("'", "-")
    s = re.sub(r"[^a-z0-9-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "unknown"


def enrich_letters(letters: list[dict]) -> None:
    for letter in letters:
        if "audio_slug" not in letter:
            letter["audio_slug"] = roman_to_audio_slug(letter.get("roman", ""))


def main() -> None:
    data = json.loads(FIDEL_PATH.read_text(encoding="utf-8"))

    for family in data.get("families", []):
        enrich_letters(family.get("letters", []))
        enrich_letters(family.get("labialized", []))
        if family.get("ejective") and "mouth_diagram" not in family:
            family["mouth_diagram"] = "ejective"

    # H lookalike families
    for fam in data.get("families", []):
        if fam.get("base_roman") == "Hä" and fam.get("letters", [{}])[0].get("char") in ("ሀ", "ሐ", "ኀ"):
            fam["mouth_diagram"] = "h-variant"

    if "lookalike_groups" not in data:
        data["lookalike_groups"] = [
            {
                "id": "h-triple",
                "label": "H lookalikes (ሀ / ሐ / ኀ)",
                "chars": ["ሀ", "ሐ", "ኀ"],
                "family_ids": ["Hä-h", "Hä-hh", "Hä-h2"],
            },
            {
                "id": "s-double",
                "label": "S lookalikes (ሠ / ሰ)",
                "chars": ["ሠ", "ሰ"],
                "family_ids": ["Sä-sza", "Sä-s"],
            },
            {
                "id": "a-double",
                "label": "A vowel sets (አ / ዐ)",
                "chars": ["አ", "ዐ"],
                "family_ids": ["Ä-a1", "Ä-a2"],
            },
            {
                "id": "ts-double",
                "label": "Ts' lookalikes (ጸ / ፀ)",
                "chars": ["ጸ", "ፀ"],
                "family_ids": ["Ts'ä-1", "Ts'ä-2"],
            },
            {
                "id": "ch-pair",
                "label": "Ch vs Ch' (ቸ / ጨ)",
                "chars": ["ቸ", "ጨ"],
                "family_ids": ["Chä", "Ch'ä"],
            },
            {
                "id": "t-pair",
                "label": "T vs T' (ተ / ጠ)",
                "chars": ["ተ", "ጠ"],
                "family_ids": ["Tä", "T'ä"],
            },
        ]

    # Assign stable family ids for lookalike filtering
    h_count = 0
    s_count = 0
    a_count = 0
    ts_count = 0
    for family in data.get("families", []):
        br = family.get("base_roman", "")
        bl = family.get("base_label", "")
        if br == "Hä":
            h_count += 1
            family["family_id"] = ["Hä-h", "Hä-hh", "Hä-h2"][h_count - 1] if h_count <= 3 else f"Hä-{h_count}"
        elif br == "Sä" and "ሠ" in str(family.get("letters", [{}])[0].get("char", "")):
            family["family_id"] = "Sä-sza"
        elif br == "Sä":
            family["family_id"] = "Sä-s"
        elif bl.startswith("A (Ä)") and family.get("letters", [{}])[0].get("char") == "አ":
            family["family_id"] = "Ä-a1"
        elif bl.startswith("A (Ä)"):
            family["family_id"] = "Ä-a2"
        elif family.get("ejective") and "Ts'" in bl and ts_count == 0:
            ts_count += 1
            family["family_id"] = "Ts'ä-1"
        elif family.get("ejective") and "Ts'" in bl:
            family["family_id"] = "Ts'ä-2"
        else:
            family["family_id"] = br.replace("'", "").replace(" ", "")

    if "punctuation" not in data:
        data["punctuation"] = [
            {"char": "።", "name": "Arat Matsehayt", "english": "period", "usage": "Four-dot period ending a sentence (like .)"},
            {"char": "፣", "name": "T'ena Matsehayt", "english": "comma", "usage": "Separates items in a list"},
            {"char": "፤", "name": "Semicolon", "english": "semicolon", "usage": "Separates related clauses"},
            {"char": "፥", "name": "Colon", "english": "colon", "usage": "Introduces a list or explanation"},
            {"char": "፦", "name": "Preface colon", "english": "preface colon", "usage": "Marks prefatory material"},
            {"char": "፧", "name": "Question mark", "english": "question mark", "usage": "Ends a question"},
            {"char": "፨", "name": "Paragraph separator", "english": "paragraph mark", "usage": "Separates paragraphs"},
        ]

    FIDEL_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    slugs = set()
    for family in data["families"]:
        for letter in family.get("letters", []) + family.get("labialized", []):
            slugs.add(letter["audio_slug"])
    print(f"Enriched fidel.json — {len(slugs)} unique audio slugs")


if __name__ == "__main__":
    main()
