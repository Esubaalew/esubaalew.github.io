#!/usr/bin/env python3
"""
Auto-generate OG images for blog posts, wegs, and poems based on their titles.
Supports Amharic/Ethiopic text using embedded Ethiopian fonts.
"""

import base64
import re
import subprocess
from pathlib import Path

BLOG_DIR = Path("docs/blog")
WEGOCH_DIR = Path("src/content/wegoch")
GETEM_DIR = Path("src/content/getem")
MEDEBIL_DIR = Path("src/content/medebil")
GEEZ_DIR = Path("src/content/geez")
MISBAK_DIR = Path("src/content/misbak")
MEZMUR_DIR = Path("src/content/mezmur")
CS_DIR = Path("src/content/cs")
KIDASE_LIST = Path("src/content/kidase/list.json")
TSELOTE_NEGIH_LIST = Path("src/content/tselote-negih/list.json")
METSEHAF_LIST = Path("src/content/metsehaf/list.json")
ASSETS_DIR = Path("docs/assets")
FONT_DIR = Path("docs/assets")
OUTPUT_WIDTH = 1200
OUTPUT_HEIGHT = 630
ETHIOPIC_FONT_PATH = FONT_DIR / "AddisAbebaUnicode.ttf"
ETHIOPIC_FONT_BOLD_PATH = FONT_DIR / "EthiopicLeTewahedo-Bold.ttf"
_font_cache = {}


def has_ethiopic(text: str) -> bool:
    """Check if text contains Ethiopic characters."""
    for char in text:
        if '\u1200' <= char <= '\u137F':
            return True
    return False


def get_embedded_font(font_path: Path) -> str:
    """Get base64-encoded font for embedding in SVG."""
    if str(font_path) in _font_cache:
        return _font_cache[str(font_path)]
    
    if not font_path.exists():
        return ""
    
    font_data = font_path.read_bytes()
    encoded = base64.b64encode(font_data).decode('ascii')
    _font_cache[str(font_path)] = encoded
    return encoded


def extract_title_from_md(filepath: Path) -> str | None:
    """Extract title from markdown frontmatter."""
    content = filepath.read_text(encoding="utf-8")
    match = re.search(r'^---\s*\n.*?title:\s*["\']?([^"\'\n]+)["\']?.*?\n---', content, re.DOTALL)
    if match:
        return match.group(1).strip()
    match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    if match:
        return match.group(1).strip()
    
    return None


def wrap_text(text: str, max_chars: int = 35) -> list[str]:
    """Wrap text into multiple lines."""
    words = text.split()
    lines = []
    current_line = []
    current_len = 0
    
    for word in words:
        if current_len + len(word) + 1 <= max_chars:
            current_line.append(word)
            current_len += len(word) + 1
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
            current_len = len(word)
    
    if current_line:
        lines.append(" ".join(current_line))
    
    return lines[:3]


def escape_xml(text: str) -> str:
    """Escape special XML characters."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _generate_og_pillow(title: str, png_path: Path) -> bool:
    """Generate OG image directly with Pillow. Handles Ethiopic text reliably."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    font_path = ETHIOPIC_FONT_BOLD_PATH if ETHIOPIC_FONT_BOLD_PATH.exists() else ETHIOPIC_FONT_PATH
    if not font_path.exists():
        return False
    bg = (10, 10, 10)
    fg = (237, 237, 237)
    grey = (102, 102, 102)
    img = Image.new("RGB", (OUTPUT_WIDTH, OUTPUT_HEIGHT), bg)
    draw = ImageDraw.Draw(img)
    lines = wrap_text(title, 25 if has_ethiopic(title) else 40)
    font_size = 48 if has_ethiopic(title) else 52
    font = ImageFont.truetype(str(font_path), font_size)
    line_height = 70
    total_text_h = len(lines) * line_height
    y = (OUTPUT_HEIGHT // 2) - (total_text_h // 2)
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        x = (OUTPUT_WIDTH - tw) // 2
        draw.text((x, y), line, font=font, fill=fg)
        y += line_height
    underline_y = y + 20
    draw.line([(300, underline_y), (900, underline_y)], fill=(66, 66, 66), width=1)
    footer_font = ImageFont.truetype(str(font_path), 18) if has_ethiopic(title) else ImageFont.load_default()
    try:
        footer_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except (OSError, IOError):
        try:
            footer_font = ImageFont.truetype("Arial", 18)
        except (OSError, IOError):
            footer_font = ImageFont.load_default()
    fb = draw.textbbox((0, 0), "esubalew.dev", font=footer_font)
    fw = fb[2] - fb[0]
    draw.text(((OUTPUT_WIDTH - fw) // 2, 565), "esubalew.dev", font=footer_font, fill=grey)
    img.save(png_path, "PNG")
    return True


def generate_svg(title: str) -> str:
    """Generate minimal SVG content for the OG image with font support."""
    lines = wrap_text(title, 40)
    uses_ethiopic = has_ethiopic(title)
    if uses_ethiopic:
        font_path = ETHIOPIC_FONT_BOLD_PATH if ETHIOPIC_FONT_BOLD_PATH.exists() else ETHIOPIC_FONT_PATH
        font_base64 = get_embedded_font(font_path)
        font_family = "EthiopicFont, Arial, sans-serif"
        font_size = 48
        max_chars = 25
        lines = wrap_text(title, max_chars)
    else:
        font_base64 = ""
        font_family = "Arial, sans-serif"
        font_size = 52
    line_height = 70
    total_height = len(lines) * line_height
    start_y = (OUTPUT_HEIGHT // 2) - (total_height // 2) + 30
    
    title_lines = "\n".join(
        f'  <text x="{OUTPUT_WIDTH // 2}" y="{start_y + i * line_height}" '
        f'fill="#ededed" font-family="{font_family}" font-size="{font_size}" '
        f'font-weight="bold" text-anchor="middle" letter-spacing="0.01em">{escape_xml(line)}</text>'
        for i, line in enumerate(lines)
    )
    underline_y = start_y + len(lines) * line_height + 20
    font_style = ""
    if font_base64:
        font_style = f'''
  <defs>
    <style type="text/css">
      @font-face {{
        font-family: 'EthiopicFont';
        src: url('data:font/truetype;charset=utf-8;base64,{font_base64}') format('truetype');
        font-weight: bold;
        font-style: normal;
      }}
    </style>
  </defs>'''
    
    svg = f'''<svg width="{OUTPUT_WIDTH}" height="{OUTPUT_HEIGHT}" viewBox="0 0 {OUTPUT_WIDTH} {OUTPUT_HEIGHT}" xmlns="http://www.w3.org/2000/svg">
{font_style}
  <rect width="{OUTPUT_WIDTH}" height="{OUTPUT_HEIGHT}" fill="#0a0a0a"/>
  
  <!-- Title -->
{title_lines}
  
  <!-- Subtle underline -->
  <line x1="300" y1="{underline_y}" x2="900" y2="{underline_y}" stroke="#666" stroke-width="1" stroke-opacity="0.3"/>
  
  <!-- Footer -->
  <text x="{OUTPUT_WIDTH // 2}" y="580" fill="#666" font-family="Arial, sans-serif" font-size="18" text-anchor="middle">esubalew.dev</text>
</svg>'''
    
    return svg


def get_og_filename(md_file: Path) -> str:
    """Generate OG image filename from markdown filename."""
    stem = md_file.stem
    words = stem.split("-")[:4]
    return "og-" + "-".join(words)


def convert_svg_to_png(svg_path: Path, png_path: Path, width: int = None, height: int = None):
    """Convert SVG to PNG using rsvg-convert or cairosvg. Default size is OG 1200x630."""
    w = width if width is not None else OUTPUT_WIDTH
    h = height if height is not None else OUTPUT_HEIGHT
    try:
        subprocess.run(
            ["rsvg-convert", "-w", str(w), "-h", str(h),
             str(svg_path), "-o", str(png_path)],
            check=True,
            capture_output=True
        )
        print(f"Generated {png_path.name}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        try:
            import cairosvg
            cairosvg.svg2png(url=str(svg_path), write_to=str(png_path),
                           output_width=w, output_height=h)
            print(f"Generated {png_path.name} (via cairosvg)")
            return True
        except ImportError:
            print("PNG conversion skipped - install cairosvg or rsvg-convert")
            return False


def _generate_favicon_png_pillow() -> bool:
    """Generate favicon PNGs using Pillow + project TTFs so እ renders correctly. Returns True if done."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    font_path = ETHIOPIC_FONT_BOLD_PATH if ETHIOPIC_FONT_BOLD_PATH.exists() else ETHIOPIC_FONT_PATH
    if not font_path.exists():
        return False
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    char = "እ"
    bg = (10, 10, 10)
    fg = (255, 255, 255)
    for size, out_name in [(32, "favicon.png"), (180, "apple-touch-icon.png")]:
        img = Image.new("RGB", (size, size), bg)
        draw = ImageDraw.Draw(img)
        font_size = max(12, int(size * 0.65))
        font = ImageFont.truetype(str(font_path), font_size)
        bbox = draw.textbbox((0, 0), char, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        x = (size - tw) // 2
        y = (size - th) // 2 - bbox[1]
        draw.text((x, y), char, font=font, fill=fg)
        img.save(ASSETS_DIR / out_name, "PNG")
        print(f"Generated {out_name} (Pillow + {font_path.name})")
    return True


def favicon_svg_with_embedded_font() -> str:
    """SVG for favicon (እ) with embedded Ethiopic font; used only if Pillow not available."""
    font_path = ETHIOPIC_FONT_PATH if ETHIOPIC_FONT_PATH.exists() else ETHIOPIC_FONT_BOLD_PATH
    font_base64 = get_embedded_font(font_path) if font_path.exists() else ""
    font_style = ""
    if font_base64:
        font_style = f'''
  <defs>
    <style type="text/css">
      @font-face {{
        font-family: 'FaviconEthiopic';
        src: url('data:font/truetype;charset=utf-8;base64,{font_base64}') format('truetype');
        font-weight: normal;
        font-style: normal;
      }}
    </style>
  </defs>'''
    font_family = "FaviconEthiopic, sans-serif" if font_base64 else "sans-serif"
    return f'''<svg width="32" height="32" viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg">
{font_style}
  <rect width="32" height="32" rx="6" fill="#0a0a0a"/>
  <text x="16" y="24" font-family="{font_family}" font-size="22" font-weight="400" fill="#fff" text-anchor="middle">እ</text>
</svg>'''


def generate_favicon_png():
    """Generate favicon.png and apple-touch-icon.png with እ using project TTFs (Pillow) or SVG fallback."""
    if _generate_favicon_png_pillow():
        print("✓ Favicon PNGs (እ) generated")
        return
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    svg_content = favicon_svg_with_embedded_font()
    svg_path = ASSETS_DIR / "_favicon_embed.svg"
    svg_path.write_text(svg_content, encoding="utf-8")
    try:
        ok32 = convert_svg_to_png(svg_path, ASSETS_DIR / "favicon.png", width=32, height=32)
        ok180 = convert_svg_to_png(svg_path, ASSETS_DIR / "apple-touch-icon.png", width=180, height=180)
        if ok32 or ok180:
            print("✓ Favicon PNGs (እ) generated (SVG fallback)")
    finally:
        if svg_path.exists():
            svg_path.unlink()


def process_blog_posts():
    """Process blog posts directory."""
    if not BLOG_DIR.exists():
        return 0, 0
    
    generated = 0
    skipped = 0
    
    for md_file in BLOG_DIR.glob("*.md"):
        if md_file.name == "index.md":
            continue
        
        og_base = get_og_filename(md_file)
        og_png = BLOG_DIR / f"{og_base}.png"
        og_svg = BLOG_DIR / f"{og_base}.svg"
        
        existing_ogs = list(BLOG_DIR.glob(f"og-*{md_file.stem[:10]}*"))
        
        if og_png.exists() or og_svg.exists() or existing_ogs:
            print(f"⏭️  Skipping {md_file.name} - OG image exists")
            skipped += 1
            continue
        
        title = extract_title_from_md(md_file)
        if not title:
            print(f"Skipping {md_file.name} - No title found")
            continue
        
        svg_content = generate_svg(title)
        og_svg.write_text(svg_content, encoding="utf-8")
        print(f"Generated {og_svg.name}")
        
        convert_svg_to_png(og_svg, og_png)
        generated += 1
    
    return generated, skipped


def process_works(content_dir: Path, work_type: str, force_regenerate: bool = False):
    """Process wegs or poems directory."""
    if not content_dir.exists():
        return 0, 0
    
    generated = 0
    skipped = 0
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for md_file in content_dir.glob("*.md"):
        if md_file.name == "index.md":
            continue
        og_base = f"og-{work_type}-{md_file.stem}"
        og_png = ASSETS_DIR / f"{og_base}.png"
        og_svg = ASSETS_DIR / f"{og_base}.svg"
        
        if not force_regenerate and (og_png.exists() or og_svg.exists()):
            print(f"⏭️  Skipping {md_file.name} - OG image exists")
            skipped += 1
            continue
        
        title = extract_title_from_md(md_file)
        if not title:
            print(f"Skipping {md_file.name} - No title found")
            continue
        
        if has_ethiopic(title) and _generate_og_pillow(title, og_png):
            print(f"Generated {og_png.name} (Pillow)")
        else:
            svg_content = generate_svg(title)
            og_svg.write_text(svg_content, encoding="utf-8")
            print(f"Generated {og_svg.name}")
            convert_svg_to_png(og_svg, og_png)
        # Awde files are rewritten by fetch; build.py uses the stem path.
        if not (work_type == "mezmur" and md_file.stem.startswith("awde-")):
            update_og_image_in_md(md_file, f"/assets/{og_base}.png")

        generated += 1
    
    return generated, skipped


def process_kidase(force_regenerate: bool = False):
    """Generate OG image per liturgy from list.json (title + slug). No markdown."""
    if not KIDASE_LIST.exists():
        return 0, 0
    import json
    items = json.loads(KIDASE_LIST.read_text(encoding="utf-8"))
    if not items:
        return 0, 0
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    generated = 0
    skipped = 0
    for item in items:
        title = item.get("title", "")
        slug = item.get("slug", "")
        if not slug:
            continue
        og_base = f"og-kidase-{slug}"
        og_png = ASSETS_DIR / f"{og_base}.png"
        og_svg = ASSETS_DIR / f"{og_base}.svg"
        if not force_regenerate and (og_png.exists() or og_svg.exists()):
            skipped += 1
            continue
        if not title:
            continue
        if has_ethiopic(title) and _generate_og_pillow(title, og_png):
            print(f"Generated {og_png.name} (Pillow)")
        else:
            svg_content = generate_svg(title)
            og_svg.write_text(svg_content, encoding="utf-8")
            convert_svg_to_png(og_svg, og_png)
        generated += 1
    return generated, skipped


def process_tselote_negih(force_regenerate: bool = False):
    """Generate OG image per item from list.json (title + slug). Same pattern as Kidase."""
    if not TSELOTE_NEGIH_LIST.exists():
        return 0, 0
    import json
    items = json.loads(TSELOTE_NEGIH_LIST.read_text(encoding="utf-8"))
    if not items:
        return 0, 0
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    generated = 0
    skipped = 0
    for item in items:
        title = item.get("title", "")
        slug = item.get("slug", "")
        if not slug:
            continue
        og_base = f"og-tselote-negih-{slug}"
        og_png = ASSETS_DIR / f"{og_base}.png"
        og_svg = ASSETS_DIR / f"{og_base}.svg"
        if not force_regenerate and (og_png.exists() or og_svg.exists()):
            skipped += 1
            continue
        if not title:
            continue
        if has_ethiopic(title) and _generate_og_pillow(title, og_png):
            print(f"Generated {og_png.name} (Pillow)")
        else:
            svg_content = generate_svg(title)
            og_svg.write_text(svg_content, encoding="utf-8")
            convert_svg_to_png(og_svg, og_png)
        generated += 1
    return generated, skipped


def process_metsehaf(force_regenerate: bool = False):
    """Generate OG image per imported liturgical book from list.json."""
    if not METSEHAF_LIST.exists():
        return 0, 0
    import json
    items = json.loads(METSEHAF_LIST.read_text(encoding="utf-8"))
    if not items:
        return 0, 0
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    generated = 0
    skipped = 0
    for item in items:
        title = item.get("title", "")
        slug = item.get("slug", "")
        if not slug or item.get("kind") == "link":
            continue
        og_base = f"og-metsehaf-{slug}"
        og_png = ASSETS_DIR / f"{og_base}.png"
        og_svg = ASSETS_DIR / f"{og_base}.svg"
        if not force_regenerate and (og_png.exists() or og_svg.exists()):
            skipped += 1
        elif title:
            if has_ethiopic(title) and _generate_og_pillow(title, og_png):
                print(f"Generated {og_png.name} (Pillow)")
            else:
                svg_content = generate_svg(title)
                og_svg.write_text(svg_content, encoding="utf-8")
                convert_svg_to_png(og_svg, og_png)
            generated += 1
        for part in item.get("parts") or []:
            part_title = part.get("heading") or ""
            part_slug = part.get("slug") or ""
            if not part_title or not part_slug:
                continue
            part_base = f"og-metsehaf-{slug}-{part_slug}"
            part_png = ASSETS_DIR / f"{part_base}.png"
            part_svg = ASSETS_DIR / f"{part_base}.svg"
            if not force_regenerate and (part_png.exists() or part_svg.exists()):
                skipped += 1
                continue
            if has_ethiopic(part_title) and _generate_og_pillow(part_title, part_png):
                print(f"Generated {part_png.name} (Pillow)")
            else:
                part_svg.write_text(generate_svg(part_title), encoding="utf-8")
                convert_svg_to_png(part_svg, part_png)
            generated += 1
    return generated, skipped


def update_og_image_in_md(md_file: Path, og_image_path: str):
    """Update the og_image field in markdown frontmatter."""
    content = md_file.read_text(encoding="utf-8")
    
    
    new_content = re.sub(
        r'og_image:\s*"[^"]*"',
        f'og_image: "{og_image_path}"',
        content
    )
    
    if new_content != content:
        md_file.write_text(new_content, encoding="utf-8")
        print(f"Updated {md_file.name} with new OG image")


def process_metshaf_qidus(force_regenerate: bool = False):
    """Generate per-book OG images for the Ethiopic Bible section."""
    import json
    list_file = Path("src/content/metshaf-qidus/list.json")
    if not list_file.exists():
        return 0, 0
    books = json.loads(list_file.read_text(encoding="utf-8"))
    if not books:
        return 0, 0
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    generated = 0
    skipped = 0
    for book in books:
        slug = book.get("slug", "")
        geez = book.get("geez", "")
        latin = book.get("latin", "")
        if not slug or not geez:
            continue
        og_base = f"og-metshaf-qidus-{slug}"
        og_png = ASSETS_DIR / f"{og_base}.png"
        if not force_regenerate and og_png.exists():
            print(f"⏭️  Skipping {slug} - OG image exists")
            skipped += 1
            continue
        title = f"{geez} — {latin}"
        if _generate_og_pillow(title, og_png):
            print(f"Generated {og_png.name} (Pillow)")
        else:
            svg_content = generate_svg(title)
            svg_path = ASSETS_DIR / f"_og-mq-{slug}.svg"
            svg_path.write_text(svg_content, encoding="utf-8")
            convert_svg_to_png(svg_path, og_png)
            if svg_path.exists():
                svg_path.unlink()
        generated += 1
    return generated, skipped


def process_metshaf_qidus_chapters(force_regenerate: bool = False):
    """Generate per-chapter OG images for the Ethiopic Bible section."""
    import json
    list_file = Path("src/content/metshaf-qidus/list.json")
    if not list_file.exists():
        return 0, 0
    books = json.loads(list_file.read_text(encoding="utf-8"))
    if not books:
        return 0, 0
    content_base = Path("src/content/metshaf-qidus")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    generated = 0
    skipped = 0
    for book in books:
        slug = book.get("slug", "")
        geez = book.get("geez", "")
        latin = book.get("latin", "")
        ch_count = book.get("chapters", 0)
        if not slug or not geez:
            continue
        book_dir = content_base / slug
        img_dir = book_dir / "misloch"
        for ch in range(1, ch_count + 1):
            has_text = (book_dir / f"{ch}.txt").exists()
            has_img = img_dir.exists() and (img_dir / f"{ch}.png").exists()
            if not has_text and not has_img:
                continue
            og_base = f"og-metshaf-qidus-{slug}-{ch}"
            og_png = ASSETS_DIR / f"{og_base}.png"
            if not force_regenerate and og_png.exists():
                skipped += 1
                continue
            title = f"{geez} {ch} — {latin}"
            if _generate_og_pillow(title, og_png):
                pass
            else:
                svg_content = generate_svg(title)
                svg_path = ASSETS_DIR / f"_og-mqc-{slug}-{ch}.svg"
                svg_path.write_text(svg_content, encoding="utf-8")
                convert_svg_to_png(svg_path, og_png)
                if svg_path.exists():
                    svg_path.unlink()
            generated += 1
    print(f"  Generated {generated} chapter OG images, skipped {skipped}")
    return generated, skipped


def ensure_section_og_image(section: str, title: str, force: bool = False) -> bool:
    """Generate section index OG image (e.g. og-misbak.png) if missing. Used for list page preview."""
    out_png = ASSETS_DIR / f"og-{section}.png"
    if out_png.exists() and not force:
        return False
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if has_ethiopic(title) and _generate_og_pillow(title, out_png):
        print(f"Generated section OG: {out_png.name} (Pillow)")
        return True
    svg_content = generate_svg(title)
    svg_path = ASSETS_DIR / f"_og-section-{section}.svg"
    svg_path.write_text(svg_content, encoding="utf-8")
    try:
        ok = convert_svg_to_png(svg_path, out_png)
        if ok:
            print(f"Generated section OG: {out_png.name}")
        return ok
    finally:
        if svg_path.exists():
            svg_path.unlink()


def main():
    """Main function to generate missing OG images."""
    import sys
    force = "--force" in sys.argv
    
    if force:
        print("Force regenerating all OG images...\n")
    
    print("🖼️  Generating favicon PNGs from favicon.svg...")
    generate_favicon_png()
    print()
    
    print("Processing blog posts...")
    blog_gen, blog_skip = process_blog_posts()
    
    print("\n📖 Processing wegs...")
    weg_gen, weg_skip = process_works(WEGOCH_DIR, "weg", force_regenerate=force)
    
    print("\n📜 Processing poems...")
    poem_gen, poem_skip = process_works(GETEM_DIR, "getem", force_regenerate=force)

    print("\n📚 Processing መድብል...")
    medebil_gen, medebil_skip = process_works(MEDEBIL_DIR, "medebil", force_regenerate=force)
    
    print("\n📿 Processing Ge'ez...")
    geez_gen, geez_skip = process_works(GEEZ_DIR, "geez", force_regenerate=force)
    
    print("\n📿 Processing Misbak...")
    misbak_gen, misbak_skip = process_works(MISBAK_DIR, "misbak", force_regenerate=force)
    
    print("\n📿 Processing Mezmur...")
    mezmur_gen, mezmur_skip = process_works(MEZMUR_DIR, "mezmur", force_regenerate=force)

    print("\n💻 Processing CS articles...")
    cs_gen, cs_skip = process_works(CS_DIR, "cs", force_regenerate=force)
    print("\n📿 Processing Kidase...")
    kidase_gen, kidase_skip = process_kidase(force_regenerate=force)
    print("\n📿 Processing ጸሎተ ነግህ...")
    tselote_negih_gen, tselote_negih_skip = process_tselote_negih(force_regenerate=force)
    print("\n📖 Processing መጽሐፍ...")
    metsehaf_gen, metsehaf_skip = process_metsehaf(force_regenerate=force)
    print("\n📖 Processing መጽሐፍ ቅዱስ books...")
    mq_gen, mq_skip = process_metshaf_qidus(force_regenerate=force)
    print("\n📖 Processing መጽሐፍ ቅዱስ chapters...")
    mqc_gen, mqc_skip = process_metshaf_qidus_chapters(force_regenerate=force)
    print("\n🖼️  Ensuring section index OG images...")
    ensure_section_og_image("misbak", "ምስባክ – Misbak", force=force)
    ensure_section_og_image("wegoch", "ወጎች – Wegs", force=force)
    ensure_section_og_image("getem", "ግጥሞች – Poems", force=force)
    ensure_section_og_image("medebil", "መድብል", force=force)
    ensure_section_og_image("geez", "ግእዝ – Ge'ez", force=force)
    ensure_section_og_image("mezmur", "መዝሙር – Mezmur", force=force)
    ensure_section_og_image("cs", "CS – Computer Science", force=force)
    ensure_section_og_image("himamat", "ህማማት – ዕለተ ዐርብ ስቅለት", force=force)
    ensure_section_og_image("kidase", "ቅዳሴ – Kidase", force=force)
    ensure_section_og_image("tselote-negih", "ጸሎተ ነግህ", force=force)
    ensure_section_og_image("metsehaf", "መጽሐፍ – Books", force=force)
    ensure_section_og_image("metshaf-qidus", "መጽሐፍ ቅዱስ – Ethiopic Bible", force=force)
    ensure_section_og_image("contributions", "Open Source Contributions", force=force)
    ensure_section_og_image("fidel", "ፊደል – Amharic Alphabet", force=force)
    total_gen = blog_gen + weg_gen + poem_gen + medebil_gen + geez_gen + misbak_gen + mezmur_gen + cs_gen + kidase_gen + tselote_negih_gen + metsehaf_gen + mq_gen + mqc_gen
    total_skip = blog_skip + weg_skip + poem_skip + medebil_skip + geez_skip + misbak_skip + mezmur_skip + cs_skip + kidase_skip + tselote_negih_skip + metsehaf_skip + mq_skip + mqc_skip
    
    print(f"\n📊 Summary: {total_gen} generated, {total_skip} skipped")


if __name__ == "__main__":
    main()
