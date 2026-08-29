#!/usr/bin/env python3
"""
Fetch liturgical books and mezmur from awdemehret.org.

Skips titles already on this site (Bible, misbak, kidase, tselote-negih, existing mezmur).

Usage:
    python scripts/fetch_awdemehret.py              # books + mezmur
    python scripts/fetch_awdemehret.py --books
    python scripts/fetch_awdemehret.py --mezmur
    python scripts/fetch_awdemehret.py --resume
    python scripts/fetch_awdemehret.py --mezmur --limit 20
"""

from __future__ import annotations

import html as html_lib
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "src" / "content"
BOOKS_DIR = CONTENT / "metsehaf"
MEZMUR_DIR = CONTENT / "mezmur"
BASE = "https://awdemehret.org/apps"
UA = {"User-Agent": "Mozilla/5.0 (compatible; EsubalewPortfolio/1.0; +https://esubalew.dev)"}

READING_DAYS = [
    "የዘወትር",
    "ሰኞ",
    "ማክሰኞ",
    "ረቡዕ",
    "ሐሙስ",
    "ዓርብ",
    "ቀዳሚት",
    "እሁድ",
    "ይዌድስዋ",
]
READING_BIDS = {"wmg"}

# Hosted elsewhere and not imported as metsehaf books.
# psa/psg (መዝሙረ ዳዊት) are imported into metsehaf; Biblia Ethiopia
# /metshaf-qidus/psalmus/ stays a separate project.
SKIP_MEZMUR_MIDS = {1923}
SKIP_BOOK_BIDS = {
    "pse",
    "mbk",
    "msg",
    "wme",
}
PSALM_BIDS = {"psa", "psg"}
BOOK_SLUGS = {
    "psg": "mezmure-dawit-geez",
    "psa": "mezmure-dawit",
    "wmg": "wudase-mariam-geez",
    "wma": "wudase-mariam-amarinna",
    "waa": "wudase-amlak-amarinna",
    "abg": "anketse-berhan-geez",
    "myg": "melikte-yohannes",
    "sgo": "yesene-gologota",
    "sht": "sirate-tselot-wesigdet-zesemone-himamat",
    "mgb": "mahlet",
    "aam": "yeaddis-amet-mahlet",
    "mt2": "mahlete-tsege",
    "ats": "kidist-arsema-27-semahtat-mahlet",
    "hmm": "yehidar-michael-mahlet",
    "tqg": "zetahsas-kidus-gebriel",
    "ath": "zetahsas-abune-tekle-haimanot-mahlet",
    "lma": "yelidet-mahlet",
    "tbm": "yetimket-mahlet",
    "kzm": "yekana-zegelila-mahlet",
    "hma": "yehosahna-mahlet",
    "h19": "yehamle-19-kidus-gebriel-mahlet",
    "n16": "nehase-16-kidane-mehret-mahlet",
    "prm": "sirate-mahlet-zepagume-rufael",
    "st7": "tir-7-kidist-silase-mahlet",
    "t21": "tir-21-mahlet",
    "tma": "yetinsae-mahlet",
    "smm": "yesene-michael-mahlet",
    "hgm": "yehamle-gebriel-mahlet",
    "dtm": "yedebre-tabor-mahlet",
    "mmg": "melkea-mariam-geez",
    "meg": "melkea-iyesus-geez",
    "mfg": "melkea-filseta-geez",
    "mgm": "melkea-gebre-menfes-kidus-geez",
    "mhl": "melkea-himamatihu-lekirstos",
    "mkm": "melkea-kidane-mehret-geez",
    "mma": "melkea-medhanealem",
    "mth": "melkea-tekle-haimanot-geez",
    "mwg": "melkea-wudase",
    "mym": "melkea-yohannes-metmik-geez",
    "kts": "yekidan-tselot",
    "mab": "meherene-ab",
    "maa": "meherene-ab-amarinna",
    "stt": "saatat",
    "tms": "tefesee-mariam-ze-senbet-webeale-hamsa",
    "snk": "sebhate-negih-we-yekidan-tselot",
}

BOOK_TYPES = [
    (1, "mezgebe-tselot"),
    (2, "mahlet"),
    (3, "melka"),
    (4, "kidase-saatat-kidan"),
]

def load_json_rows(raw: str | None) -> list:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        rows = data.get("data")
        return rows if isinstance(rows, list) else []
    if isinstance(data, list):
        return data
    return []


def fetch(url: str, retries: int = 3) -> str | None:
    for attempt in range(retries):
        try:
            req = Request(url, headers=UA)
            with urlopen(req, timeout=45) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError, OSError) as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                print(f"  FAILED {url}: {e}")
                return None
    return None


def strip_tags(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return html_lib.unescape(text).strip()


_ETHIOPIC_LETTER_RE = re.compile(r"[\u1200-\u137F]")


def is_english_mezmur(title: str, lyrics: str) -> bool:
    """Skip English hymns; this collection is Ge'ez and Amharic."""
    plain = f"{title}\n{lyrics}"
    latin = len(re.findall(r"[A-Za-z]", plain))
    ethiopic = len(_ETHIOPIC_LETTER_RE.findall(plain))
    total = latin + ethiopic
    if latin >= 60 and (not total or latin / total >= 0.7):
        return True
    title_latin = len(re.findall(r"[A-Za-z]", title or ""))
    title_ethiopic = len(_ETHIOPIC_LETTER_RE.findall(title or ""))
    return title_latin >= 10 and title_latin > title_ethiopic * 2


def normalize_title(title: str) -> str:
    title = strip_tags(title)
    title = re.sub(r"\s+", "", title)
    title = re.sub(r"[፡።፣፤·\-\(\)/,.'\"\xa0]+", "", title)
    return title.casefold()


def existing_mezmur_titles() -> set[str]:
    names: set[str] = set()
    if not MEZMUR_DIR.exists():
        return names
    for md in MEZMUR_DIR.glob("*.md"):
        if md.stem.startswith("awde-"):
            continue
        text = md.read_text(encoding="utf-8")
        match = re.search(r'^title:\s*["\']?([^"\'\n]+)', text, re.M)
        if match:
            names.add(normalize_title(match.group(1)))
        names.add(normalize_title(md.stem.replace("-", "")))
    return names


def existing_book_titles() -> set[str]:
    names: set[str] = set()
    for folder in ("kidase", "tselote-negih"):
        list_file = CONTENT / folder / "list.json"
        if not list_file.exists():
            continue
        for item in json.loads(list_file.read_text(encoding="utf-8")):
            names.add(normalize_title(item.get("title", "")))
    return names


def book_type_labels() -> dict[int, str]:
    html = fetch(f"{BASE}/book/")
    labels: dict[int, str] = {}
    if not html:
        return labels
    for match in re.finditer(
        r'index\.php\?btype=(\d+)[^>]*>(.*?)</a>',
        html,
        flags=re.S | re.I,
    ):
        labels[int(match.group(1))] = strip_tags(match.group(2))
    return labels


def mezmur_category_labels() -> dict[int, str]:
    html = fetch(f"{BASE}/mezmur/")
    labels: dict[int, str] = {}
    if not html:
        return labels
    for match in re.finditer(
        r'<option[^>]*value=["\']?(\d+)["\']?[^>]*>(.*?)</option>',
        html,
        flags=re.S | re.I,
    ):
        cid = int(match.group(1))
        if cid == 0:
            continue
        label = strip_tags(match.group(2))
        label = re.sub(r"^\d+\s*[-–]\s*", "", label).strip()
        if label and _ETHIOPIC_LETTER_RE.search(label) and not re.fullmatch(r"\d{1,2}/\d{1,2}/\d{2,4}", label):
            labels[cid] = label
    return labels


def bid_from_row(row: dict) -> str | None:
    for value in row.values():
        if isinstance(value, str):
            match = re.search(r"bid=([a-zA-Z0-9]+)", value)
            if match:
                return match.group(1)
    return None


def book_name(row: dict) -> str:
    return strip_tags(row.get("name", "")).split(" - ")[0].strip()


def latin_name(row: dict) -> str:
    raw = strip_tags(row.get("name", ""))
    if " - " in raw:
        return raw.split(" - ", 1)[1].strip()
    return ""


def extract_book_pages(html: str) -> list[list[tuple[str, str]]]:
    pages: list[list[tuple[str, str]]] = []
    for block in re.findall(r'<div id="pageText"[^>]*>(.*?)</div>', html, flags=re.S | re.I):
        heading = ""
        parts: list[tuple[str, str]] = []
        for match in re.finditer(r"<h3>(.*?)</h3>|<p>(.*?)</p>", block, flags=re.S | re.I):
            if match.group(1) is not None:
                heading = strip_tags(match.group(1))
            else:
                body = strip_tags(match.group(2) or "")
                if body and body != "የዕለቱን ማኅሌት ይመልከቱ" and "ለማግኘት እዚህ ይጫኑ" not in body:
                    parts.append((heading, body))
                    heading = ""
        if parts:
            pages.append(parts)
    return pages


def reading_html_to_marked(raw: str) -> str:
    raw = re.sub(
        r"<sup>\s*([^<]*?)\s*</sup>",
        lambda m: "^" + m.group(1).strip(),
        raw,
        flags=re.I,
    )
    parts = re.split(r"(?:<br\s*/?>\s*){2,}", raw, flags=re.I)
    paras = []
    for part in parts:
        part = re.sub(r"<br\s*/?>", " ", part, flags=re.I)
        part = strip_tags(part)
        part = html_lib.unescape(part)
        part = re.sub(r"[ \t]+", " ", part).strip()
        if part:
            paras.append(part)
    merged: list[str] = []
    for part in paras:
        core = re.sub(r"\^[ተቂጣፍ]", "", merged[-1] if merged else "").rstrip()
        if merged and not core.endswith(("።", "፨")):
            merged[-1] = merged[-1] + " " + part
        else:
            merged.append(part)
    return "\n\n".join(merged)


def fetch_reading_book(bid: str) -> str:
    chunks: list[str] = []
    for day in READING_DAYS:
        url = f"{BASE}/book/reading.php?bid={bid}&cid={quote(day)}"
        html = fetch(url)
        if not html:
            continue
        match = re.search(r'<div id="pageText"[^>]*>(.*?)</div>', html, flags=re.S | re.I)
        if not match:
            continue
        body = reading_html_to_marked(match.group(1))
        if not body:
            continue
        chunks.append(f"# {day}\n\n{body}\n")
        time.sleep(0.3)
    return "\n".join(chunks).strip() + ("\n" if chunks else "")


def pages_to_text(pages: list[list[tuple[str, str]]]) -> str:
    chunks: list[str] = []
    for page in pages:
        for heading, body in page:
            if heading:
                chunks.append(f"# {heading}")
            chunks.append(body)
            chunks.append("")
    return "\n".join(chunks).strip() + "\n"


def extract_psalm_text(html: str) -> str:
    """Keep each psalm as one # heading plus its verses."""
    chunks: list[str] = []
    for block in re.findall(r'<div id="pageText"[^>]*>(.*?)</div>', html, flags=re.S | re.I):
        heading = ""
        verses: list[str] = []
        for match in re.finditer(r"<h3>(.*?)</h3>|<p>(.*?)</p>", block, flags=re.S | re.I):
            if match.group(1) is not None:
                label = strip_tags(match.group(1))
                if label:
                    heading = label
            else:
                body = strip_tags(match.group(2) or "")
                if body and "ለማግኘት እዚህ ይጫኑ" not in body:
                    verses.append(body)
        if not verses:
            continue
        if heading:
            chunks.append(f"# {heading}")
        chunks.append("\n\n".join(verses))
        chunks.append("")
    return "\n".join(chunks).strip() + ("\n" if chunks else "")


def load_catalog() -> list[dict]:
    path = BOOKS_DIR / "list.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def save_catalog(catalog: list[dict]) -> None:
    (BOOKS_DIR / "list.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def fetch_book_text(bid: str, source_url: str) -> str:
    if bid in READING_BIDS:
        return fetch_reading_book(bid)
    html = fetch(source_url)
    if not html:
        return ""
    if bid in PSALM_BIDS:
        return extract_psalm_text(html)
    return pages_to_text(extract_book_pages(html))


def fetch_books(resume: bool = False, only_bids: set[str] | None = None) -> None:
    BOOKS_DIR.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog() if only_bids else []
    by_slug = {item.get("slug"): item for item in catalog}
    seen: set[str] = set(by_slug)
    skip_titles = existing_book_titles()
    labels = book_type_labels()
    for btype, cat_slug in BOOK_TYPES:
        cat_title = labels.get(btype, cat_slug)
        url = f"{BASE}/book/searchBook.php?btype={btype}"
        raw = fetch(url)
        if not raw:
            continue
        rows = load_json_rows(raw)
        print(f"Books {cat_title}: {len(rows)}")
        for row in rows:
            bid = bid_from_row(row)
            if not bid or bid in SKIP_BOOK_BIDS:
                continue
            if only_bids and bid not in only_bids:
                continue
            if bid in seen and not only_bids:
                continue
            seen.add(bid)
            title = book_name(row)
            if (
                not only_bids
                and bid not in PSALM_BIDS
                and bid not in {"kts", "maa", "mab", "tms"}
                and normalize_title(title) in skip_titles
            ):
                print(f"  skip existing {bid} {title}")
                continue
            item = {
                "title": title,
                "latin": latin_name(row),
                "slug": BOOK_SLUGS.get(bid, bid),
                "bid": bid,
                "kind": "text",
                "category": cat_title,
                "category_slug": cat_slug,
                "source_url": (
                    f"{BASE}/book/reading.php?bid={bid}&view=d"
                    if bid in READING_BIDS
                    else f"{BASE}/book/viewBook.php?bid={bid}"
                ),
            }
            if bid == "psg":
                item["index_title"] = "መዝሙረ ዳዊት"
            if bid == "psa":
                item["listed"] = False
            if bid == "maa":
                item["listed"] = False
            dest = BOOKS_DIR / f"{bid}.txt"
            if resume and dest.exists() and dest.stat().st_size > 0:
                by_slug[bid] = item
                continue
            text = fetch_book_text(bid, item["source_url"])
            if not text.strip():
                print(f"  empty {bid} {title}")
                continue
            dest.write_text(text, encoding="utf-8")
            by_slug[bid] = item
            print(f"  + {title}")
            time.sleep(0.25)
    if only_bids:
        catalog = list(by_slug.values())
        # Keep original order, append newly added slugs at category end.
        have = {item.get("slug") for item in load_catalog()}
        merged = load_catalog()
        for item in catalog:
            slug = item.get("slug")
            bid = item.get("bid")
            matched = False
            for i, old in enumerate(merged):
                if old.get("slug") == slug or (bid and old.get("bid") == bid):
                    keep = {
                        key: old[key]
                        for key in ("toc", "listed", "index_title")
                        if key in old
                    }
                    merged[i] = {**item, **keep}
                    matched = True
                    break
            if not matched:
                merged.append(item)
        catalog = merged
    else:
        catalog = [by_slug[slug] for slug in by_slug]
    save_catalog(catalog)
    print(f"Saved {len(catalog)} books -> {BOOKS_DIR / 'list.json'}")


MEZMUR_LYRIC_FIXES = (
    ("ሲሰደደድ", "ሲሰደድ"),
    ("መልካ  ነው", "መልካም  ነው"),
    ("መልካ ነው", "መልካም ነው"),
)


def fix_mezmur_lyrics(text: str) -> str:
    for old, new in MEZMUR_LYRIC_FIXES:
        text = text.replace(old, new)
    return text


def mezmur_to_poem_html(text: str) -> str:
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
    stanzas: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if not line:
            if current:
                stanzas.append(current)
                current = []
            continue
        current.append(html_lib.escape(line))
    if current:
        stanzas.append(current)
    if not stanzas:
        return ""
    blocks = []
    for stanza in stanzas:
        inner = "<br>\n".join(f"<span>{line}</span>" for line in stanza)
        blocks.append(f'<div class="poem spaced">\n{inner}\n</div>')
    return "\n\n".join(blocks) + "\n"


def yaml_escape(value: str) -> str:
    return value.replace('"', "").replace("\n", " ").strip()


def fetch_mezmur(resume: bool = False, limit: int = 0) -> None:
    MEZMUR_DIR.mkdir(parents=True, exist_ok=True)
    have = existing_mezmur_titles()
    labels = mezmur_category_labels()
    assigned: dict[int, str] = {}
    for cid, label in labels.items():
        raw = fetch(f"{BASE}/mezmur/searchMezmur.php?text=&cid={cid}")
        if not raw:
            print(f"Mezmur {label}: no response")
            continue
        rows = load_json_rows(raw)
        if not rows:
            print(f"Mezmur {label}: empty or invalid")
            continue
        print(f"Mezmur {label}: {len(rows)}")
        for row in rows:
            mid = row.get("mid")
            if mid is not None:
                assigned[int(mid)] = label
        time.sleep(0.12)

    raw = fetch(f"{BASE}/mezmur/searchMezmur.php?text=&cid=")
    if not raw:
        print("No mezmur catalog")
        return
    rows = load_json_rows(raw)
    print(f"Mezmur catalog: {len(rows)}")
    added = 0
    skipped = 0
    for row in rows:
        mid = row.get("mid")
        if mid is None:
            continue
        mid = int(mid)
        if mid in SKIP_MEZMUR_MIDS:
            skipped += 1
            continue
        dest = MEZMUR_DIR / f"awde-{mid}.md"
        if resume and dest.exists():
            skipped += 1
            continue
        html = fetch(f"{BASE}/mezmur/viewMezmur.php?mid={mid}")
        if not html:
            continue
        title_m = re.search(r"<h1>(.*?)</h1>", html, flags=re.S)
        text_m = re.search(r'id="mezmurText">(.*?)</p>', html, flags=re.S)
        title = strip_tags(title_m.group(1)) if title_m else ""
        lyrics = strip_tags(text_m.group(1)) if text_m else ""
        if not title:
            title = strip_tags(row.get("title") or "")
        if not title and lyrics:
            title = lyrics.split("\n", 1)[0][:80]
        if not title:
            title = f"mezmur {mid}"
        if normalize_title(title) in have:
            skipped += 1
            time.sleep(0.12)
            continue
        if not lyrics.strip():
            skipped += 1
            continue
        if is_english_mezmur(title, lyrics):
            skipped += 1
            continue
        category = assigned.get(mid, "")
        safe_title = yaml_escape(title)
        safe_cat = yaml_escape(category)
        body = mezmur_to_poem_html(fix_mezmur_lyrics(lyrics))
        dest.write_text(
            "---\n"
            f'title: "{safe_title}"\n'
            f'description: "{safe_title} — Ethiopian Orthodox Tewahedo mezmur."\n'
            f'keywords: "መዝሙር, {safe_title}, Ethiopian Orthodox, Tewahedo{(", " + safe_cat) if safe_cat else ""}"\n'
            f'og_title: "{safe_title} - መዝሙር"\n'
            f'og_description: "{safe_title} — Ethiopian Orthodox Tewahedo mezmur"\n'
            f'og_image: "/assets/og-mezmur-awde-{mid}.png"\n'
            f'category: "{safe_cat}"\n'
            f"awde_mid: {mid}\n"
            "---\n\n"
            f"{body}",
            encoding="utf-8",
        )
        have.add(normalize_title(title))
        added += 1
        if added % 50 == 0:
            print(f"  ... {added} new mezmurs")
        if limit and added >= limit:
            break
        time.sleep(0.12)
    print(f"Mezmur done: {added} added, {skipped} skipped")


def main() -> None:
    args = sys.argv[1:]
    resume = "--resume" in args
    limit = 0
    if "--limit" in args:
        idx = args.index("--limit")
        if idx + 1 < len(args):
            limit = int(args[idx + 1])
    only_bids: set[str] | None = None
    if "--bids" in args:
        idx = args.index("--bids")
        if idx + 1 < len(args):
            only_bids = {part.strip() for part in args[idx + 1].split(",") if part.strip()}
    do_books = "--books" in args or only_bids or not ({"--books", "--mezmur"} & set(args))
    do_mezmur = "--mezmur" in args or not ({"--books", "--mezmur", "--bids"} & set(args))
    if do_books:
        fetch_books(resume=resume, only_bids=only_bids)
    if do_mezmur:
        fetch_mezmur(resume=resume, limit=limit)


if __name__ == "__main__":
    main()
