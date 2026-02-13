#!/usr/bin/env python3
"""
Set frontmatter 'slug' for each misbak .md to romanized-descriptive-habu-N.
URLs become /misbak/habu-akotete-egziabher-habu-1/ etc.
"""
import re
import sys
from pathlib import Path

# Allow importing from same directory when run from project root
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_misbak_order import TITLES, PDF_NUMS

# Minimal Ethiopic (Ge'ez) syllable → Latin for slug (SERA-style, simplified).
# Covers characters that appear in the 103 misbak titles.
_GEZ_TO_LATIN = {
    "ሀ": "ha", "ሁ": "hu", "ሂ": "hi", "ሃ": "ha", "ሄ": "he", "ህ": "h", "ሆ": "ho",
    "ለ": "le", "ሉ": "lu", "ሊ": "li", "ላ": "la", "ሌ": "le", "ል": "l", "ሎ": "lo",
    "ሐ": "ha", "ሑ": "hu", "ሒ": "hi", "ሓ": "ha", "ሔ": "he", "ሕ": "h", "ሖ": "ho",
    "መ": "me", "ሙ": "mu", "ሚ": "mi", "ማ": "ma", "ሜ": "me", "ም": "m", "ሞ": "mo",
    "ሠ": "se", "ሡ": "su", "ሢ": "si", "ሣ": "sa", "ሤ": "se", "ሥ": "s", "ሦ": "so",
    "ረ": "re", "ሩ": "ru", "ሪ": "ri", "ራ": "ra", "ሬ": "re", "ር": "r", "ሮ": "ro",
    "ሰ": "se", "ሱ": "su", "ሲ": "si", "ሳ": "sa", "ሴ": "se", "ስ": "s", "ሶ": "so",
    "ሸ": "she", "ሹ": "shu", "ሺ": "shi", "ሻ": "sha", "ሼ": "she", "ሽ": "sh", "ሾ": "sho",
    "ቀ": "qe", "ቁ": "qu", "ቂ": "qi", "ቃ": "qa", "ቄ": "qe", "ቅ": "q", "ቆ": "qo",
    "በ": "be", "ቡ": "bu", "ቢ": "bi", "ባ": "ba", "ቤ": "be", "ብ": "b", "ቦ": "bo",
    "ተ": "te", "ቱ": "tu", "ቲ": "ti", "ታ": "ta", "ቴ": "te", "ት": "t", "ቶ": "to",
    "ቸ": "che", "ቹ": "chu", "ቺ": "chi", "ቻ": "cha", "ቼ": "che", "ች": "ch", "ቾ": "cho",
    "ኀ": "ha", "ኁ": "hu", "ኂ": "hi", "ኃ": "ha", "ኄ": "he", "ኅ": "h", "ኆ": "ho",
    "ነ": "ne", "ኑ": "nu", "ኒ": "ni", "ና": "na", "ኔ": "ne", "ን": "n", "ኖ": "no",
    "ኘ": "nye", "ኙ": "nyu", "ኚ": "nyi", "ኛ": "nya", "ኜ": "nye", "ኝ": "ny", "ኞ": "nyo",
    "አ": "a", "ኡ": "u", "ኢ": "i", "ኣ": "a", "ኤ": "e", "እ": "e", "ኦ": "o",
    "ከ": "ke", "ኩ": "ku", "ኪ": "ki", "ካ": "ka", "ኬ": "ke", "ክ": "k", "ኮ": "ko",
    "ኸ": "he", "ኹ": "hu", "ኺ": "hi", "ኻ": "ha", "ኼ": "he", "ኽ": "h", "ኾ": "ho",
    "ወ": "we", "ዉ": "wu", "ዊ": "wi", "ዋ": "wa", "ዌ": "we", "ው": "w", "ዎ": "wo",
    "ዐ": "a", "ዑ": "u", "ዒ": "i", "ዓ": "a", "ዔ": "e", "ዕ": "e", "ዖ": "o",
    "ዘ": "ze", "ዙ": "zu", "ዚ": "zi", "ዛ": "za", "ዜ": "ze", "ዝ": "z", "ዞ": "zo",
    "ዠ": "zhe", "ዡ": "zhu", "ዢ": "zhi", "ዣ": "zha", "ዤ": "zhe", "ዥ": "zh", "ዦ": "zho",
    "የ": "ye", "ዩ": "yu", "ዪ": "yi", "ያ": "ya", "ዬ": "ye", "ይ": "y", "ዮ": "yo",
    "ደ": "de", "ዱ": "du", "ዲ": "di", "ዳ": "da", "ዴ": "de", "ድ": "d", "ዶ": "do",
    "ገ": "ge", "ጉ": "gu", "ጊ": "gi", "ጋ": "ga", "ጌ": "ge", "ግ": "g", "ጎ": "go",
    "ጠ": "te", "ጡ": "tu", "ጢ": "ti", "ጣ": "ta", "ጤ": "te", "ጥ": "t", "ጦ": "to",
    "ጨ": "che", "ጩ": "chu", "ጪ": "chi", "ጫ": "cha", "ጬ": "che", "ጭ": "ch", "ጮ": "cho",
    "ጰ": "pe", "ጱ": "pu", "ጲ": "pi", "ጳ": "pa", "ጴ": "pe", "ጵ": "p", "ጶ": "po",
    "ጸ": "tse", "ጹ": "tsu", "ጺ": "tsi", "ጻ": "tsa", "ጼ": "tse", "ጽ": "ts", "ጾ": "tso",
    "ፀ": "tse", "ፁ": "tsu", "ፂ": "tsi", "ፃ": "tsa", "ፄ": "tse", "ፅ": "ts", "ፆ": "tso",
    "ፈ": "fe", "ፉ": "fu", "ፊ": "fi", "ፋ": "fa", "ፌ": "fe", "ፍ": "f", "ፎ": "fo",
    "ፐ": "pe", "ፑ": "pu", "ፒ": "pi", "ፓ": "pa", "ፔ": "pe", "ፕ": "p", "ፖ": "po",
    "ኰ": "ko", "ኲ": "kwi", "ኳ": "kwa", "ኴ": "kwe", "ኵ": "kw",
    "።": " ", "፡": " ", "፣": " ", "፤": " ", "፥": " ", "፧": " ", "፨": " ",
}


def _romanize(text: str) -> str:
    out = []
    for c in text:
        if c.isspace() or c in "።፡፣፤፥፧፨":
            out.append(" ")
        else:
            out.append(_GEZ_TO_LATIN.get(c, ""))
    return "".join(out)


def _slugify(roman: str) -> str:
    # Lowercase, replace spaces with -, remove non-alphanumeric except hyphen
    s = roman.lower().strip()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return s or "misbak"


def _pdf_num_from_stem(stem: str) -> int:
    if stem[0:1].isdigit():
        parts = stem.split("-", 1)
        if len(parts) >= 2:
            rest = parts[1]
            if rest.startswith("habu-"):
                num_str = rest[5:]
                if num_str.isdigit():
                    return int(num_str)
                if num_str == "122":
                    return 122
    return 0


def main():
    root = Path(__file__).resolve().parent.parent
    misbak_dir = root / "src" / "content" / "misbak"
    md_files = sorted(misbak_dir.glob("*.md"))
    if len(md_files) != 103:
        print(f"Expected 103 .md files, found {len(md_files)}")
        return

    for i, md_file in enumerate(md_files):
        if i >= len(TITLES) or i >= len(PDF_NUMS):
            continue
        title = TITLES[i]
        pdf_num = PDF_NUMS[i]
        roman = _romanize(title)
        stem_slug = _slugify(roman)
        if not stem_slug or stem_slug == "misbak":
            stem_slug = f"misbak-{pdf_num}"
        slug = f"{stem_slug}-habu-{pdf_num}"

        text = md_file.read_text(encoding="utf-8")
        if not text.startswith("---"):
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        front = parts[1]
        body = parts[2]

        # Add or replace slug in frontmatter
        if "slug:" in front:
            front = re.sub(r"\nslug:\s*[^\n]+", f"\nslug: {slug}", front)
        else:
            # Insert after title: line
            front = re.sub(r"(\ntitle:\s*[^\n]+)", f"\\1\nslug: {slug}", front, count=1)

        new_text = "---" + front + "---" + body
        md_file.write_text(new_text, encoding="utf-8")
        print(f"{md_file.name} → {slug}")

    print("Done.")


if __name__ == "__main__":
    main()
