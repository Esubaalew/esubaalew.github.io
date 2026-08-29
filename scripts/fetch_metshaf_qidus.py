#!/usr/bin/env python3
"""
Fetch and store all Ethiopic Bible chapters from tau.ac.il/~hacohen/Biblia.html.

Downloads HTML pages, extracts Ge'ez text, and saves as plain text files in
src/content/metshaf-qidus/<book-slug>/<chapter>.txt

Usage:
    python scripts/fetch_metshaf_qidus.py                    # fetch all text
    python scripts/fetch_metshaf_qidus.py genesis             # fetch one book
    python scripts/fetch_metshaf_qidus.py --images            # also download scanned PNGs
    python scripts/fetch_metshaf_qidus.py --images --resume   # skip already-downloaded
"""

import json
import re
import sys
import time
import html
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "src" / "content" / "metshaf-qidus"
LIST_FILE = CONTENT / "list.json"
BASE_URL = "https://www.tau.ac.il/~hacohen"
BIBLIA_URL = f"{BASE_URL}/Biblia.html"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; EsubalewPortfolio/1.0; +https://esubalew.dev)"
}

SLUG_TO_URL_MAP = {
    "genesis":       ("Octateuch", "Genesis", "simple"),
    "exodus":        ("Octateuch", "Exodus", "simple"),
    "leviticus":     ("Octateuch", "Leviticus", "simple"),
    "numeri":        ("Octateuch", "Numeri", "simple"),
    "deuteronomium": ("Octateuch", "Deuteronomium", "simple"),
    "josua":         ("Octateuch", "Josua", "simple"),
    "judices":       ("Octateuch", "Judices", "simple"),
    "ruth":          ("Octateuch", "Ruth", "simple"),
    "regum-1":       ("Regum", "RegI", "simple"),
    "regum-2":       ("Regum", "RegII", "simple"),
    "regum-3":       ("Regum", "RegIII", "regum3"),
    "regum-4":       ("Regum", "RegIV", "simple"),
    # Ludolf verse numbers: superscription is a title, not verse 1.
    # Rahlf pages are PsalmNrR N.html and count the title as verse 1.
    "psalmus":       ("Psalm", "Psalm", "psalm"),
    "ecclesiastes":  ("Ecclesiastes", "Ecc", "simple"),
    "canticum":      ("Cant", "Cant", "simple"),
    "isaia":         ("Jesaia", "Jesp", "page_map"),
    "lamentationes": ("Klagelieder", "Klagep", "page_map"),
    "daniel":        ("Daniel", "Danp", "page_map_nospace"),
    "hosea":         ("Hosea", "Hoseap", "page_map"),
    "ioel":          ("Joel", "Joel", "simple"),
    "amos":          ("Amos", "Amos", "simple"),
    "abdias":        ("Obadia", "Obadia txt", "single_file"),
    "ionas":         ("Jona", "Jon", "simple"),
    "michaeas":      ("Micha", "Mic", "simple"),
    "nahum":         ("Nahum", "Nah", "simple"),
    "habacuc":       ("Habakuk", "Hab", "simple"),
    "sophonias":     ("Zephanja", "Zep", "simple"),
    "aggaeus":       ("Haggai", "Hag", "simple"),
    "zacharias":     ("Sacharja", "Sac", "simple"),
    "malachias":     ("Maleachi", "Mal", "simple"),
    "baruch":        ("Apocryphi", "Bar", "simple"),
    "siracida":      ("Apocryphi", "Sir", "simple"),
    "sapientia":     ("Apocryphi", "Sap", "simple"),
    "jubilaeorum":   ("Jubil", "Jubil", "simple"),
    "henoch":        ("Henoch", "Henoch", "simple"),
    "paralipomena-1": ("Paralipomen", "Parap", "page_map_nospace"),
    "paralipomena-2": ("Paralipomen", "Parap", "page_map_nospace"),
    "ezra":          ("Ezra", "Ezrap", "page_map"),
    "esther":        ("Esther", "Estherp", "page_map"),
    "iob":           ("Job", "Jobp", "page_map"),
    "tobith":        ("Apocryphi", "Apop", "page_map"),
    "judith":        ("Apocryphi", "Apop", "page_map"),
    "ezrae-apocalypsis": ("Apocryphi", "Apop", "page_map"),
    "ezra-graecus":  ("Apocryphi", "Apop", "page_map"),
    "ascensio-isaiae": ("AscJes", "AscJesp", "page_map"),
    "4-baruch":      ("Baruch", "Baruch txt", "single_file"),
    "proverbia":     (None, None, "unavailable"),
}

PAGE_MAPS = {
    "isaia": {
        1:3, 2:5, 3:7, 4:9, 5:9, 6:12, 7:13, 8:15, 9:17, 10:19,
        11:22, 12:32, 13:24, 14:26, 15:28, 16:29, 17:30, 18:32, 19:33,
        20:35, 21:35, 22:37, 23:39, 24:40, 25:42, 26:43, 27:45, 28:46,
        29:49, 30:51, 31:54, 32:55, 33:56, 34:59, 35:60, 36:61, 37:63,
        38:66, 39:67, 40:68, 41:70, 42:72, 43:74, 44:76, 45:78, 46:80,
        47:81, 48:82, 49:83, 50:86, 51:87, 52:89, 53:90, 54:91, 55:92,
        56:93, 57:94, 58:95, 59:96, 60:98, 61:100, 62:101, 63:101,
        64:103, 65:103, 66:105,
    },
    "lamentationes": {1:7, 2:11, 3:15, 4:18, 5:21},
    "daniel": {1:8, 2:12, 3:19, 4:32, 5:38, 6:43, 7:48, 8:53, 9:58, 10:64, 11:67, 12:78},
    "hosea": {
        1:31, 2:33, 3:37, 4:38, 5:42, 6:44, 7:46, 8:49, 9:52, 10:55, 11:59, 12:61, 13:63, 14:66,
    },
    "ezra": {
        1:11, 2:13, 3:17, 4:20, 5:24, 6:27, 7:30, 8:34, 9:39, 10:41,
        11:46, 12:48, 13:51, 14:56, 15:59, 16:63, 17:66, 18:71, 19:74, 20:80,
        21:84, 22:87, 23:92,
    },
    "esther": {1:17, 2:21, 3:24, 4:29, 5:38, 6:39, 7:41, 8:43, 9:50, 10:55},
    "iob": {
        1:15, 2:18, 3:20, 4:23, 5:25, 6:28, 7:31, 8:34, 9:36, 10:39,
        11:41, 12:43, 13:46, 14:48, 15:51, 16:54, 17:57, 18:58, 19:60,
        20:63, 21:66, 22:70, 23:73, 24:74, 25:77, 26:78, 27:79, 28:81,
        29:84, 30:87, 31:90, 32:94, 33:97, 34:100, 35:104, 36:105, 37:108,
        38:111, 39:115, 40:119, 41:122, 42:124,
    },
    "tobith": {
        1:11, 2:12, 3:13, 4:14, 5:16, 6:17, 7:18, 8:19, 9:20, 10:20,
        11:21, 12:22, 13:23, 14:24,
    },
    "judith": {
        1:28, 2:29, 3:31, 4:31, 5:33, 6:34, 7:36, 8:38, 9:40, 10:41,
        11:43, 12:45, 13:46, 14:47, 15:49, 16:50,
    },
    "ezrae-apocalypsis": {
        1:11, 2:12, 3:13, 4:14, 5:16, 6:17, 7:18, 8:19, 9:20, 10:20,
        11:21, 12:22, 13:23, 14:24,
    },
    "ezra-graecus": {1:28, 2:29, 3:31, 4:31, 5:33, 6:34, 7:36, 8:38, 9:40},
    "ascensio-isaiae": {1:1, 2:2, 3:6, 4:13, 5:15, 6:16, 7:20, 8:31, 9:36, 10:45, 11:51},
    "paralipomena-1": {
        1:11, 2:15, 3:19, 4:21, 5:25, 6:29, 7:36, 8:41, 9:44, 10:50,
        11:52, 12:57, 13:63, 14:65, 15:67, 16:71, 17:76, 18:79, 19:81,
        20:84, 21:86, 22:91, 23:93, 24:97, 25:100, 26:102, 27:106, 28:110, 29:114,
    },
    "paralipomena-2": {
        1:119, 2:121, 3:125, 4:127, 5:130, 6:133, 7:140, 8:143, 9:146, 10:150,
        11:153, 12:156, 13:158, 14:162, 15:164, 16:167, 17:169, 18:171, 19:175,
        20:177, 21:181, 22:184, 23:186, 24:189, 25:193, 26:197, 27:201, 28:202,
        29:206, 30:212, 31:216, 32:219, 33:225, 34:231, 35:237, 36:242,
    },
}

PSALM_SPECIAL = {}

REGUM3_MAP = {
    1:1, 2:2, 3:"3a", 4:"3b", 5:4, 6:5, 7:6, 8:7, 9:8, 10:9, 11:10,
    12:11, 13:12, 14:13, 15:14, 16:15, 17:16, 18:17, 19:18, 20:19, 21:20,
    22:22,
}


def fetch_url(url: str, retries: int = 3) -> str | None:
    for attempt in range(retries):
        try:
            req = Request(url, headers=HEADERS)
            with urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError) as e:
            if attempt < retries - 1:
                wait = 2 ** attempt
                print(f"  Retry {attempt+1} for {url}: {e}")
                time.sleep(wait)
            else:
                print(f"  FAILED: {url}: {e}")
                return None


def fetch_binary(url: str, dest: Path, retries: int = 3) -> bool:
    for attempt in range(retries):
        try:
            req = Request(url, headers=HEADERS)
            with urlopen(req, timeout=60) as resp:
                dest.write_bytes(resp.read())
                return True
        except (HTTPError, URLError, TimeoutError) as e:
            if attempt < retries - 1:
                wait = 2 ** attempt
                print(f"  Retry {attempt+1} for {url}: {e}")
                time.sleep(wait)
            else:
                print(f"  FAILED: {url}: {e}")
                return False


def _get_body(html_content: str) -> str:
    """Extract body content, handling missing </body> tags."""
    m = re.search(r"<body[^>]*>(.*?)</body>", html_content, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"<body[^>]*>(.*)", html_content, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1)
    return html_content


def _is_image_only(html_content: str) -> bool:
    """Check if the page only contains image content, not digitized text."""
    body = _get_body(html_content)
    has_geez_font = bool(re.search(r'GeezMahtem|Nyala', body, re.IGNORECASE))
    if has_geez_font:
        return False
    has_img = bool(re.search(r'<img\s+[^>]*src="[^"]+"', body, re.IGNORECASE))
    return has_img


def extract_geez_text(html_content: str) -> str:
    """Extract Ge'ez text from the HTML page, preserving verse numbers."""
    if _is_image_only(html_content):
        return ""

    body = _get_body(html_content)

    is_table_layout = bool(re.search(r'class=MsoNormalTable', body, re.IGNORECASE))

    if is_table_layout:
        return _extract_table_geez(body)

    body = re.sub(r'<div\s+align="center">.*?</div>', '', body, flags=re.DOTALL | re.IGNORECASE)
    body = re.sub(r'<table[^>]*>.*?</table>', '', body, flags=re.DOTALL | re.IGNORECASE)
    body = re.sub(r'<form[^>]*>.*?</form>', '', body, flags=re.DOTALL | re.IGNORECASE)

    verse_patterns = [
        # Octateuch / Kings style (e.g. Genesis, Ruth)
        re.compile(
            r"""<span\s+style=['"]\s*font-size:\s*70%\s*['"]>\s*<a[^>]*>(\d+)</a>\s*</span>""",
            re.IGNORECASE,
        ),
        # 70% plain verse numbers without links (e.g. Sirach, Psalms)
        re.compile(
            r"""<span\s+style=['"]\s*font-size:\s*70%\s*['"]>\s*(\d+)\s*</span>""",
            re.IGNORECASE,
        ),
        # 8.5pt verse links: <span><a>n</a></span>
        re.compile(
            r"""<span[^>]*font-size:\s*8\.5pt[^>]*>\s*<a[^>]*>(\d+)</a>\s*</span>""",
            re.IGNORECASE | re.DOTALL,
        ),
        # 8.5pt verse links: <a><span>n</span></a> (e.g. Cant 3)
        re.compile(
            r"""<a[^>]*>\s*<span[^>]*font-size:\s*8\.5pt[^>]*>\s*(\d+)\s*</span>\s*</a>""",
            re.IGNORECASE | re.DOTALL,
        ),
        # 8.5pt plain verse numbers without links (e.g. Baruch)
        re.compile(
            r"""<span[^>]*font-size:\s*8\.5pt[^>]*>\s*(\d+)\s*</span>""",
            re.IGNORECASE | re.DOTALL,
        ),
    ]
    for verse_pattern in verse_patterns:
        body = verse_pattern.sub(r"[\1]", body)

    cap_pattern = re.compile(r'<a[^>]*><!--Cap\.-->(\d+)<!--Cap\.end\s*--></a>', re.IGNORECASE)
    body = cap_pattern.sub('', body)

    body = re.sub(r'<a[^>]*>.*?</a>', '', body, flags=re.DOTALL | re.IGNORECASE)

    body = re.sub(r'<span\s+style=[\'"][^"\']*font-family:\s*Times[^"\']*[\'"]>\s*\[?\s*', '', body, flags=re.IGNORECASE)
    body = re.sub(r'\]\s*</span>', '', body, flags=re.IGNORECASE)
    body = re.sub(r'</span>', '', body, flags=re.IGNORECASE)
    body = re.sub(r'<span[^>]*>', '', body, flags=re.IGNORECASE)

    body = re.sub(r'<br\s*/?\s*>', '\n', body, flags=re.IGNORECASE)
    body = re.sub(r'</p>', '\n', body, flags=re.IGNORECASE)
    body = re.sub(r'<[^>]+>', '', body)

    body = html.unescape(body)

    lines = []
    for line in body.split('\n'):
        line = line.strip()
        line = re.sub(r'\s+', ' ', line)
        if re.match(r'^Nr\.\s*Vers', line):
            continue
        line = re.sub(r'[◉◎]\s*(?:Rahlf|Ludolf)\s*', '', line).strip()
        if line and line != '\xa0' and line != '&nbsp;':
            lines.append(line)

    return '\n'.join(lines)


def _extract_table_geez(body: str) -> str:
    """Extract Ge'ez from table-based layout (Jubilees, etc). Takes first column."""
    rows = re.findall(r'<tr>(.*?)</tr>', body, re.DOTALL | re.IGNORECASE)
    lines = []
    for row in rows:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL | re.IGNORECASE)
        if not cells:
            continue
        cell = cells[0]
        if re.search(r'font-family:\s*Nyala|GeezMahtem', cell, re.IGNORECASE):
            text = cell
        elif len(cells) > 1 and re.search(r'font-family:\s*Nyala|GeezMahtem', cells[0], re.IGNORECASE):
            text = cells[0]
        else:
            continue

        text = re.sub(r'<a[^>]*>.*?</a>', '', text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<[^>]+>', '', text)
        text = html.unescape(text)
        text = text.strip()
        text = re.sub(r'\s+', ' ', text)
        has_ethiopic = any('\u1200' <= c <= '\u137F' for c in text)
        if text and has_ethiopic:
            lines.append(text)

    return '\n'.join(lines)


def build_chapter_url(slug: str, chapter: int) -> str | None:
    """Build the URL for a specific chapter of a book."""
    if slug not in SLUG_TO_URL_MAP:
        return None
    section, prefix, mode = SLUG_TO_URL_MAP[slug]
    if mode == "unavailable" or section is None:
        return None

    if mode == "simple":
        return f"{BASE_URL}/{quote(section)}/{quote(f'{prefix} {chapter}')}.html"

    if mode == "single_file":
        return f"{BASE_URL}/{quote(section)}/{quote(prefix)}.html"

    if mode == "psalm":
        ch_str = PSALM_SPECIAL.get(chapter, str(chapter))
        return f"{BASE_URL}/{quote(section)}/{quote(f'{prefix} {ch_str}')}.html"

    if mode == "regum3":
        ch_val = REGUM3_MAP.get(chapter, chapter)
        return f"{BASE_URL}/{quote(section)}/{quote(f'{prefix} {ch_val}')}.html"

    if mode == "page_map":
        if slug not in PAGE_MAPS or chapter not in PAGE_MAPS[slug]:
            return None
        page = PAGE_MAPS[slug][chapter]
        return f"{BASE_URL}/{quote(section)}/{quote(f'{prefix} {page}')}.html"

    if mode == "page_map_nospace":
        if slug not in PAGE_MAPS or chapter not in PAGE_MAPS[slug]:
            return None
        page = PAGE_MAPS[slug][chapter]
        return f"{BASE_URL}/{quote(section)}/{quote(f'{prefix}{page}')}.html"

    return None


def _extract_image_src(html_content: str) -> str | None:
    """Extract the scanned page image src from an HTML page."""
    body = _get_body(html_content)
    m = re.search(r'<img[^>]*\bsrc="([^"]+\.png)"', body, re.IGNORECASE)
    return m.group(1) if m else None


def fetch_book(slug: str, chapters: int, resume: bool = False, images: bool = False):
    """Fetch all chapters for a book. Downloads text; if text empty and images=True, downloads PNG."""
    book_dir = CONTENT / slug
    book_dir.mkdir(parents=True, exist_ok=True)
    img_dir = book_dir / "misloch"

    if SLUG_TO_URL_MAP.get(slug, (None, None, "unavailable"))[2] == "unavailable":
        print(f"  ⊘ {slug}: not available on source site, skipping")
        return 0

    fetched = 0
    for ch in range(1, chapters + 1):
        ch_file = book_dir / f"{ch}.txt"
        ch_img = img_dir / f"{ch}.png"

        if resume:
            if ch_file.exists() and ch_file.stat().st_size > 0:
                continue
            if images and ch_img.exists() and ch_img.stat().st_size > 0:
                continue

        url = build_chapter_url(slug, ch)
        if not url:
            print(f"  ⊘ {slug} ch.{ch}: no URL mapping")
            continue

        html_content = fetch_url(url)
        if not html_content:
            continue

        text = extract_geez_text(html_content)
        if text.strip():
            ch_file.write_text(text, encoding="utf-8")
            fetched += 1
        elif images:
            img_src = _extract_image_src(html_content)
            if img_src:
                img_dir.mkdir(parents=True, exist_ok=True)
                section = SLUG_TO_URL_MAP[slug][0]
                img_url = f"{BASE_URL}/{quote(section)}/{quote(img_src)}"
                if fetch_binary(img_url, ch_img):
                    fetched += 1
                else:
                    print(f"  ⊘ {slug} ch.{ch}: image download failed")
            else:
                print(f"  ⊘ {slug} ch.{ch}: no text or image found")
        else:
            print(f"  ⊘ {slug} ch.{ch}: empty (use --images to download scans)")

        if SLUG_TO_URL_MAP[slug][2] == "single_file":
            break

        time.sleep(0.3)

    return fetched


def main():
    if not LIST_FILE.exists():
        print(f"Error: {LIST_FILE} not found")
        sys.exit(1)

    books = json.loads(LIST_FILE.read_text(encoding="utf-8"))
    resume = "--resume" in sys.argv
    dl_images = "--images" in sys.argv
    filter_slug = None
    for arg in sys.argv[1:]:
        if not arg.startswith("--"):
            filter_slug = arg

    if dl_images:
        print("📷 Image download mode enabled\n")

    total = 0
    for book in books:
        slug = book["slug"]
        if filter_slug and slug != filter_slug:
            continue
        geez = book["geez"]
        ch_count = book["chapters"]
        print(f"\n📖 {geez} ({slug}) — {ch_count} chapters")
        fetched = fetch_book(slug, ch_count, resume, images=dl_images)
        total += fetched
        print(f"  ✓ {fetched}/{ch_count} chapters saved")

    print(f"\n{'='*50}")
    print(f"Total: {total} chapters downloaded")


if __name__ == "__main__":
    main()
