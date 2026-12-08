#!/usr/bin/env python3
"""
Minimal static site generator for Esubalew's portfolio.
Converts markdown to HTML with minimal dependencies.
"""

import os
import re
import shutil
import html as html_lib
from pathlib import Path
from datetime import datetime
import json
import markdown
import yaml
from markdown.extensions.codehilite import CodeHiliteExtension
from markdown.extensions.fenced_code import FencedCodeExtension
from markdown.extensions.tables import TableExtension
from markdown.extensions.toc import TocExtension

ROOT = Path(__file__).parent
SRC = ROOT / "src"
CONTENT = SRC / "content"
DATA = SRC / "data"
TEMPLATES = SRC / "templates"
CSS = SRC / "css"
BLOG = ROOT / "docs" / "blog"
ASSETS = ROOT / "docs" / "assets"
OUTPUT = ROOT / "dist"

SITE_URL = os.environ.get("SITE_URL", "https://esubalew.et").rstrip("/")
CANONICAL_SITE_URL = os.environ.get("CANONICAL_SITE_URL", "https://esubalew.et").rstrip("/")
GOOGLE_SITE_VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "")
ADSENSE_PUBLISHER_ID = "pub-8324796388482112"


def humanize_date(date: datetime) -> str:
    """Return a human-readable relative date string."""
    now = datetime.now()
    diff = now - date
    
    days = diff.days
    
    if days == 0:
        return "today"
    elif days == 1:
        return "yesterday"
    elif days < 7:
        return f"{days} days ago"
    elif days < 14:
        return "1 week ago"
    elif days < 30:
        weeks = days // 7
        return f"{weeks} weeks ago"
    elif days < 60:
        return "1 month ago"
    elif days < 365:
        months = days // 30
        return f"{months} months ago"
    elif days < 730:
        return "1 year ago"
    else:
        years = days // 365
        return f"{years} years ago"


def read_template(name: str) -> str:
    """Read an HTML template."""
    return (TEMPLATES / name).read_text(encoding="utf-8")


def public_path(path: str) -> str:
    """Normalize site-internal route paths to their public trailing-slash form."""
    if not path or path == "/":
        return "/"
    if not path.startswith("/"):
        path = "/" + path
    if path.endswith("/"):
        return path
    last_segment = path.rsplit("/", 1)[-1]
    if "." in last_segment:
        return path
    return path + "/"


def canonical_url(path: str = "/") -> str:
    """Return the canonical absolute URL for a site route or file path."""
    normalized = public_path(path)
    if normalized == "/":
        return CANONICAL_SITE_URL
    return f"{CANONICAL_SITE_URL}{normalized}"


def absolute_canonical(url: str) -> str:
    """Absolute URL on the canonical host. Relative paths are rooted on that host."""
    value = str(url or "").strip()
    if value.startswith(("http://", "https://")):
        return value
    if not value.startswith("/"):
        value = "/" + value
    if value == "/":
        return CANONICAL_SITE_URL
    return f"{CANONICAL_SITE_URL}{value}"


def _simple_frontmatter_parse(raw: str) -> dict:
    """Fallback line-splitting parser for frontmatter that isn't strict YAML."""
    frontmatter: dict[str, str | list] = {}
    for line in raw.strip().split("\n"):
        if ": " in line:
            idx = line.index(": ")
            key = line[:idx].strip()
            value = line[idx + 2:].strip().strip('"').strip("'")
            if value.startswith("[") and value.endswith("]"):
                try:
                    parsed = json.loads(value)
                    if isinstance(parsed, list):
                        frontmatter[key] = parsed
                        continue
                except (json.JSONDecodeError, ValueError):
                    pass
            frontmatter[key] = value
        elif ":" in line:
            key, value = line.split(":", 1)
            value = value.strip().strip('"').strip("'")
            frontmatter[key.strip()] = value
    return frontmatter


def parse_frontmatter(content: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from markdown content.

    Tries PyYAML first (handles lists, nested keys) then falls back to a
    simple line splitter for files with unquoted colons inside values.
    """
    if not content.startswith("---"):
        return {}, content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content

    raw_fm = parts[1]
    frontmatter: dict | None = None

    try:
        frontmatter = yaml.safe_load(raw_fm)
    except yaml.YAMLError:
        frontmatter = None

    if not isinstance(frontmatter, dict):
        frontmatter = _simple_frontmatter_parse(raw_fm)

    normalized: dict[str, str | list] = {}
    for key, value in frontmatter.items():
        if isinstance(value, list):
            normalized[str(key)] = value
        else:
            normalized[str(key)] = str(value) if value is not None else ""
    return normalized, parts[2].strip()


def render_markdown(content: str) -> str:
    """Convert markdown to HTML."""
    md = markdown.Markdown(
        extensions=[
            CodeHiliteExtension(css_class='highlight', linenums=False),
            FencedCodeExtension(),
            TableExtension(),
            TocExtension(permalink=False),
            'smarty',
        ]
    )
    return md.convert(content)


def render_template(template: str, **kwargs) -> str:
    """Simple template rendering with {{variable}} syntax."""
    kwargs.setdefault("google_site_verification", GOOGLE_SITE_VERIFICATION)
    kwargs.setdefault(
        "google_site_verification_meta",
        f'<meta name="google-site-verification" content="{GOOGLE_SITE_VERIFICATION}" />' if GOOGLE_SITE_VERIFICATION else "",
    )
    kwargs.setdefault("website_schema_script", "")
    kwargs.setdefault("favicon_url", "/assets/favicon.png")
    kwargs.setdefault("apple_touch_icon_url", "/assets/apple-touch-icon.png")
    if kwargs.get("og_image"):
        kwargs["og_image"] = absolute_canonical(kwargs["og_image"])
    if kwargs.get("canonical_url"):
        kwargs["canonical_url"] = absolute_canonical(kwargs["canonical_url"])
    kwargs.setdefault("canonical_site_url", CANONICAL_SITE_URL)
    kwargs.setdefault("canonical_blog_url", canonical_url("/blog"))
    kwargs.setdefault("canonical_logo_url", f"{CANONICAL_SITE_URL}/assets/logo.png")
    kwargs.setdefault(
        "robots_meta",
        "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1",
    )
    kwargs.setdefault(
        "googlebot_meta",
        "index, follow, max-image-preview:large, max-snippet:-1",
    )
    kwargs.setdefault("html_lang", "en")
    result = template
    for key, value in kwargs.items():
        result = result.replace("{{" + key + "}}", str(value) if value else "")
    result = re.sub(r'\{\{[^}]+\}\}', '', result)
    return result


def title_for_tag(title: str, suffix: str = " | Esubalew Chekol") -> str:
    """Return a <title> tag value optimised for SERP click-through.

    Uses pipe separator (better CTR than dash). Google shows ~60-65 chars
    in SERPs. We prefer keeping the full keyword-rich title over the suffix.
    """
    MAX_LEN = 65
    t = title.strip()
    if t == "Esubalew Chekol" or t.endswith(" | Esubalew Chekol") or t.endswith(" - Esubalew Chekol"):
        return t[:MAX_LEN]
    full = t + suffix
    if len(full) <= MAX_LEN:
        return full
    short_suffix = " | Esubalew"
    short = t + short_suffix
    if len(short) <= MAX_LEN:
        return short
    if len(t) <= MAX_LEN:
        return t
    return t[:MAX_LEN]


def breadcrumb_json_list(items: list[tuple[str, str]]) -> str:
    """Return JSON-LD BreadcrumbList string for SEO. items = [(name, url), ...]."""
    data = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(items)
        ],
    }
    return json.dumps(data, ensure_ascii=False)


def website_schema_json() -> str:
    """WebSite schema for homepage with sitelinks search potential."""
    data = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Esubalew Chekol",
        "alternateName": ["Esubalew", "esubalew.et"],
        "url": CANONICAL_SITE_URL,
        "description": "Software engineer in Addis Ababa, Ethiopia: Rust, Python, C#, AI/ML, full-stack. Portfolio, projects, open source, blog, and resume.",
        "publisher": {
            "@type": "Person",
            "name": "Esubalew Chekol",
            "url": CANONICAL_SITE_URL,
            "jobTitle": "Junior System Architect",
            "alumniOf": {"@type": "EducationalOrganization", "name": "Addis Ababa University"},
        },
        "inLanguage": ["en", "am", "gez"],
    }
    return json.dumps(data, ensure_ascii=False)


def collection_page_schema(name: str, description: str, url: str, items: list[dict] | None = None) -> str:
    """CollectionPage JSON-LD for index/hub pages."""
    data: dict = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": name,
        "description": description,
        "url": url,
        "isPartOf": {"@type": "WebSite", "name": "Esubalew Chekol", "url": CANONICAL_SITE_URL},
    }
    if items:
        data["mainEntity"] = {
            "@type": "ItemList",
            "numberOfItems": len(items),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": it.get("title", ""), "url": canonical_url(it.get("url", "/"))}
                for i, it in enumerate(items[:50])
            ],
        }
    return json.dumps(data, ensure_ascii=False)

def _count_md(folder: Path) -> int:
    return len(list(folder.glob("*.md"))) if folder.exists() else 0


def _count_json_list(path: Path) -> int:
    if not path.exists():
        return 0
    data = json.loads(path.read_text(encoding="utf-8"))
    return len(data) if isinstance(data, list) else 0


def _seo_plain(text: str) -> str:
    """Collapse whitespace and strip characters that break HTML/JSON meta."""
    text = html_lib.unescape(text or "")
    text = text.replace("\\", " ").replace('"', "'").replace("<", " ").replace(">", " ")
    return re.sub(r"\s+", " ", text).strip()


def _seo_truncate(text: str, max_len: int = 158) -> str:
    text = _seo_plain(text)
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0]
    return (cut or text[: max_len - 1]).rstrip(" ,;:—-") + "…"


def _first_plain_line(text: str) -> str:
    """First non-empty lyric/body line, tags stripped."""
    if not text:
        return ""
    stripped = re.sub(r"<[^>]+>", "\n", text)
    stripped = html_lib.unescape(stripped)
    for raw in stripped.splitlines():
        line = re.sub(r"[\uf000-\uf8ff]", "", raw)
        line = re.sub(r"/\s*\d+\s*/", "", line)
        line = re.sub(r"\(\s*\d+\s*\)", "", line)
        line = _seo_plain(line).strip(" -–—/")
        if len(line) < 4:
            continue
        if not re.search(r"[\u1200-\u137F]", line):
            continue
        if re.search(r"[A-Za-z]{6,}", line):
            continue
        return line
    return ""


_THIN_DESC_TAIL = (
    "ethiopian orthodox tewahedo mezmur.",
    "from ethiopian orthodox tewahedo liturgy.",
    "ethiopian orthodox tewahedo liturgical book.",
    "ethiopian orthodox tewahedo.",
    "prayer of the covenant).",
    "off the engineering profile.",
)


def _description_is_thin(desc: str, title: str = "") -> bool:
    d = _seo_plain(desc).lower()
    if not d:
        return True
    if "off the engineering" in d:
        return True
    if title and d in {title.lower(), (title + ".").lower()}:
        return True
    return any(d.endswith(tail) for tail in _THIN_DESC_TAIL)


_KIND_LABEL = {
    "mezmur": "Ethiopian Orthodox Tewahedo mezmur (መዝሙር)",
    "kidase": "Ethiopian Orthodox Tewahedo Kidase (ቅዳሴ) anaphora in Ge'ez",
    "misbak": "Ethiopian Orthodox Tewahedo misbak (ምስባክ) in Ge'ez",
    "geez": "Ge'ez qine (ቅኔ) of the Ethiopian Orthodox Tewahedo Church",
    "getem": "Amharic poem (ግጥም)",
    "medebil": "Amharic poem by another writer, collected in መድብል",
    "wegoch": "Amharic short story (ወግ)",
    "metsehaf": "Ethiopian Orthodox Tewahedo liturgical book (መጽሐፍ)",
    "tselote": "ጸሎተ ነግህ (morning prayer of the covenant)",
}


def _item_meta_description(title: str, body: str, kind: str) -> str:
    """Unique description from title + first line of lyrics/body."""
    title = _seo_plain(title)
    first = _first_plain_line(body)
    label = _KIND_LABEL.get(kind, "Ethiopian Orthodox Tewahedo text")
    if first and first != title and title not in first[: len(title) + 1]:
        desc = f"{title} — {first}"
    elif first:
        desc = f"{title} — {first}. {label}."
    elif title:
        desc = f"{title} — {label}."
    else:
        desc = f"{label}."
    return _seo_truncate(desc)


def _resolve_description(existing: str, title: str, body: str, kind: str) -> str:
    if _description_is_thin(existing, title):
        return _item_meta_description(title, body, kind)
    return _seo_truncate(existing)


def _writing_crumbs(*trail: tuple[str, str]) -> str:
    """Breadcrumbs Home > Writing > collection [> item]."""
    items = [
        ("Home", CANONICAL_SITE_URL),
        ("Writing", canonical_url("/writing")),
        *trail,
    ]
    return breadcrumb_json_list(items)


_WRITING_CHILD_COLLECTIONS = (
    ("Adera", "/adera/"),
    ("ግጥሞች", "/getem/"),
    ("መድብል", "/medebil/"),
    ("ወጎች", "/wegoch/"),
    ("ግእዝ", "/geez/"),
    ("ቅዳሴ", "/kidase/"),
    ("መዝሙር", "/mezmur/"),
    ("ምስባክ", "/misbak/"),
    ("መጻሕፍት", "/metsehaf/"),
    ("መጽሐፍ ቅዱስ", "/metshaf-qidus/"),
    ("ጸሎተ ነግህ", "/tselote-negih/"),
    ("ሕማማት", "/himamat/"),
)


def _writing_collection_items() -> list[dict]:
    return [{"title": name, "url": url} for name, url in _WRITING_CHILD_COLLECTIONS]


def blog_schema(posts: list[dict]) -> str:
    """Blog JSON-LD for the /blog index."""
    data = {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": "Blog | Esubalew Chekol",
        "description": "Technical blog: Rust, Python, ML, software engineering — Esubalew Chekol, Addis Ababa.",
        "url": canonical_url("/blog"),
        "author": {"@type": "Person", "name": "Esubalew Chekol", "url": CANONICAL_SITE_URL},
        "inLanguage": "en",
        "blogPost": [
            {
                "@type": "BlogPosting",
                "headline": p["title"],
                "url": canonical_url(p["url"]),
                "datePublished": p["date_str"],
                "author": {"@type": "Person", "name": "Esubalew Chekol"},
            }
            for p in posts[:20]
        ],
    }
    return json.dumps(data, ensure_ascii=False)


def article_tag_meta(tags: list | str) -> str:
    """Return <meta property='article:tag'> elements for a list of tags."""
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    if not tags or not isinstance(tags, list):
        return ""
    return "\n    ".join(
        f'<meta property="article:tag" content="{html_lib.escape(str(t), quote=True)}" />'
        for t in tags
    )


def extract_all_tags(posts: list[dict]) -> dict[str, list[dict]]:
    """Collect a tag -> list[post] mapping from all blog posts."""
    tags: dict[str, list[dict]] = {}
    for post in posts:
        raw = post["meta"].get("tags", [])
        if isinstance(raw, str):
            raw = [t.strip() for t in raw.split(",") if t.strip()]
        if not isinstance(raw, list):
            continue
        for tag in raw:
            tag_str = str(tag).strip()
            if tag_str:
                tags.setdefault(tag_str, []).append(post)
    return tags


def parse_iso_datetime(value: str | None) -> datetime | None:
    """Parse an ISO 8601 datetime string."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def format_iso_date(value: str | None, fmt: str = "%b %d, %Y") -> str:
    """Format an ISO datetime string for display."""
    dt = parse_iso_datetime(value)
    return dt.strftime(fmt) if dt else ""


def load_merged_prs_data() -> dict:
    """Load merged OSS PR snapshot data."""
    empty = {
        "username": "esubaalew",
        "generated_at": "",
        "source": "local",
        "stats": {
            "total_merged_prs": 0,
            "total_public_prs": 0,
            "merge_success_rate": 0.0,
            "average_pr_size": 0.0,
            "average_changed_files": 0.0,
            "repo_count": 0,
            "org_count": 0,
        },
        "top_repos": [],
        "contributions_by_org": [],
        "timeline": [],
        "prs": [],
    }
    data_path = DATA / "merged_prs.json"
    if not data_path.exists():
        return empty
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return empty
    for key, value in empty.items():
        if key not in data:
            data[key] = value
    for key, value in empty["stats"].items():
        data["stats"].setdefault(key, value)
    return data


def render_contribution_chart(timeline: list[dict]) -> str:
    """Render a lightweight monthly contributions chart."""
    if not timeline:
        return '<p class="contributions-empty">No merged OSS PR history has been captured yet.</p>'

    recent = timeline[-12:]
    max_count = max((item.get("count", 0) for item in recent), default=0) or 1
    items = []
    for item in recent:
        count = int(item.get("count", 0))
        label = html_lib.escape(item.get("label", item.get("month", "")))
        width_pct = max(8, round((count / max_count) * 100))
        items.append(
            f'''
            <li>
                <span class="chart-label">{label}</span>
                <span class="chart-track"><span class="chart-bar" style="width: {width_pct}%"></span></span>
                <span class="chart-value">{count}</span>
            </li>'''
        )
    return f'<ol class="contribution-chart">{"".join(items)}</ol>'


def render_ranked_list(items: list[dict], empty_message: str) -> str:
    """Render ranked repo/org contribution lists."""
    if not items:
        return f'<p class="contributions-empty">{html_lib.escape(empty_message)}</p>'
    parts = ['<ul class="contribution-ranked-list">']
    for item in items:
        name = html_lib.escape(item.get("name", "Unknown"))
        url = item.get("url", "")
        count = int(item.get("count", 0))
        meta_bits = []
        if item.get("type"):
            meta_bits.append(html_lib.escape(item["type"]))
        meta_bits.append(f"{count} merged PR{'s' if count != 1 else ''}")
        meta = " · ".join(meta_bits)
        title_html = f'<a href="{url}" target="_blank" rel="noopener">{name}</a>' if url else name
        parts.append(
            f'''
            <li>
                <div>
                    <span class="contribution-ranked-title">{title_html}</span>
                    <p class="contribution-ranked-meta">{meta}</p>
                </div>
            </li>'''
        )
    parts.append("</ul>")
    return "".join(parts)


def render_merged_pr_feed(prs: list[dict]) -> str:
    """Render the merged PR feed."""
    if not prs:
        return '<p class="contributions-empty">Merged pull requests will appear here after the first successful snapshot refresh.</p>'
    items = ['<ul class="contribution-feed">']
    for pr in prs:
        title = html_lib.escape(pr.get("title", "Untitled PR"))
        url = pr.get("url", "#")
        repo = html_lib.escape(pr.get("repo", "unknown/repo"))
        repo_url = pr.get("repo_url", "")
        owner = html_lib.escape(pr.get("owner", ""))
        merged_date = format_iso_date(pr.get("merged_at"))
        merged_title = f'<time datetime="{pr.get("merged_at", "")}">Merged {merged_date}</time>' if merged_date else ""
        additions = int(pr.get("additions", 0))
        deletions = int(pr.get("deletions", 0))
        changed_files = int(pr.get("changed_files", 0))
        size_bits = []
        if additions or deletions:
            size_bits.append(f"+{additions} / -{deletions}")
        if changed_files:
            size_bits.append(f"{changed_files} file{'s' if changed_files != 1 else ''}")
        labels = pr.get("labels", [])[:6]
        label_html = "".join(
            f'<span class="contribution-label">{html_lib.escape(label)}</span>'
            for label in labels
        )
        repo_html = (
            f'<a href="{repo_url}" target="_blank" rel="noopener">{repo}</a>'
            if repo_url
            else repo
        )
        meta_parts = [repo_html]
        if owner and owner.lower() not in repo.lower():
            meta_parts.append(owner)
        if merged_title:
            meta_parts.append(merged_title)
        if size_bits:
            meta_parts.append(" · ".join(size_bits))
        items.append(
            f'''
            <li>
                <div class="contribution-feed-main">
                    <a class="contribution-title" href="{url}" target="_blank" rel="noopener">{title}</a>
                    <p class="contribution-meta">{" · ".join(meta_parts)}</p>
                    {f'<div class="contribution-labels">{label_html}</div>' if label_html else ''}
                </div>
                <a class="contribution-action" href="{url}" target="_blank" rel="noopener">View PR</a>
            </li>'''
        )
    items.append("</ul>")
    return "".join(items)


def get_blog_posts() -> list[dict]:
    """Get all blog posts sorted by date."""
    posts = []
    
    for md_file in BLOG.glob("*.md"):
        if md_file.name == "index.md":
            continue
        
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        
        date_str = meta.get("date", "")
        if not date_str:
            date_str = "2025-01-01"
        
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            date = datetime.now()
        
        slug = md_file.stem
        
        posts.append({
            "title": meta.get("title", slug.replace("-", " ").title()),
            "description": meta.get("description", ""),
            "date": date,
            "date_str": date.strftime("%Y-%m-%d"),
            "date_formatted": date.strftime("%B %d, %Y"),
            "year": date.strftime("%Y"),
            "slug": slug,
            "url": public_path(f"/blog/{slug}"),
            "content": body,
            "meta": meta,
        })
    
    posts.sort(key=lambda x: x["date"], reverse=True)
    return posts


def build_site_index(posts):
    """Flat search index: pages, projects (from projects.md), blog posts."""
    items = [
        {"t": "Work with me", "u": "/work-with-me/", "d": "Hire or collaborate: services, availability", "k": "hire freelance contact consulting"},
        {"t": "Resume: experience", "u": "/resume/#experience", "d": "INTAPS, AAU, Helder, CDIWork, Crossroads", "k": "jobs work history"},
        {"t": "Resume: skills", "u": "/resume/#skills", "d": "Languages, frameworks, AI/ML, databases, tools", "k": "rust python c# django fastapi docker postgresql"},
        {"t": "Resume: education", "u": "/resume/#education", "d": "MSc AI and BSc Information Systems, AAU", "k": "university degree"},
        {"t": "Resume", "u": "/resume/", "d": "Experience, skills, education", "k": "cv experience skills"},
        {"t": "Open-source contributions", "u": "/contributions/", "d": "Merged pull requests", "k": "github pr open source"},
        {"t": "Projects", "u": "/projects/", "d": "All projects", "k": "portfolio"},
        {"t": "Blog", "u": "/blog/", "d": "All posts", "k": "writing articles"},
    ]
    pm = CONTENT / "projects.md"
    if pm.exists():
        for line in pm.read_text(encoding="utf-8").splitlines():
            m = re.match(r"- \[(.+?)\]\((.+?)\) — (.*)", line)
            if m:
                d = re.sub(r"[*_]|\[(.+?)\]\(.+?\)", lambda x: x.group(1) or "", m.group(3))
                items.append({"t": m.group(1).replace("\\|", "|"), "u": m.group(2), "d": d, "k": "project"})
    for p in posts:
        tags = p["meta"].get("tags") or []
        items.append({"t": p["title"], "u": p["url"], "d": p["description"][:140], "k": "blog " + " ".join(map(str, tags if isinstance(tags, list) else [tags]))})
    return items


HOME_SEARCH_JS = r"""
(function(){
  var q=document.getElementById('site-search'),box=document.getElementById('site-results'),I=window.SITE_INDEX;
  function esc(s){return s.replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  q.addEventListener('input',function(){
    var t=q.value.toLowerCase().trim().split(/\\s+/).filter(Boolean);
    if(!t.length){box.hidden=true;box.innerHTML='';return;}
    var r=I.filter(function(i){var h=(i.t+' '+i.d+' '+i.k).toLowerCase();return t.every(function(w){return h.indexOf(w)>-1;});}).slice(0,8);
    box.innerHTML=r.length?r.map(function(i){return '<li><a href="'+esc(i.u)+'">'+esc(i.t)+'</a><span>'+esc(i.d)+'</span></li>';}).join(''):'<li><span>No matches.</span></li>';
    box.hidden=false;
  });
})();
"""


def build_home(posts: list[dict] | None = None):
    """Build the home page as a software-engineer profile (no blog/literature dump)."""
    index_content = (CONTENT / "index.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(index_content)

    intro_html = render_markdown(body)

    hero_title = meta.get("hero_title") or meta.get("title", "Esubalew Chekol")
    hero_subtitle = meta.get("subtitle", "Software Engineer & MSc AI Student")
    site_index_json = json.dumps(build_site_index(posts or []), ensure_ascii=False).replace("</", "<\\/")

    content_html = f'''
        <section class="intro">
            <h1>{html_lib.escape(hero_title)}</h1>
            <p class="subtitle">{html_lib.escape(hero_subtitle)}</p>
            <div class="proj-tools home-search">
                <input type="search" id="site-search" placeholder="Search projects and posts: rust, telegram, django…" aria-label="Search the site" autocomplete="off" />
                <ul class="site-results" id="site-results" hidden></ul>
            </div>
            {intro_html}
        </section>
        <script>window.SITE_INDEX={site_index_json};{HOME_SEARCH_JS}</script>
    '''
    
    template = read_template("base.html")
    title = meta.get("title", "Home")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=meta.get("description", ""),
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", meta.get("title", "")),
        og_description=meta.get("og_description", meta.get("description", "")),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
        og_image_alt=meta.get("og_image_alt", "Esubalew Chekol - Software Engineer & AI Researcher"),
        og_type=meta.get("og_type", "website"),
        canonical_url=CANONICAL_SITE_URL,
        content=content_html,
        website_schema_script='<script type="application/ld+json">\n' + website_schema_json() + '\n</script>',
    )
    
    (OUTPUT / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built index.html")


BLOG_SEARCH_JS = r"""
(function(){
  var q=document.getElementById('blog-search'),chips=document.getElementById('blog-chips'),
      count=document.getElementById('blog-count'),empty=document.getElementById('blog-empty'),
      items=document.querySelectorAll('.post-list li'),tag='';
  function run(){
    var t=q.value.toLowerCase().trim().split(/\\s+/).filter(Boolean),n=0,lastYear='';
    items.forEach(function(li){
      var ok=t.every(function(w){return li.dataset.s.indexOf(w)>-1;});
      if(tag&&('|'+li.dataset.tags+'|').indexOf('|'+tag+'|')<0)ok=false;
      li.hidden=!ok;if(ok)n++;
    });
    Array.prototype.forEach.call(chips.children,function(b){b.classList.toggle('active',b.dataset.v===tag);});
    count.textContent=n+(n===1?' post':' posts');empty.hidden=n>0;
    try{history.replaceState(null,'',q.value?'?q='+encodeURIComponent(q.value):location.pathname);}catch(e){}
  }
  chips.addEventListener('click',function(e){if(e.target.dataset&&e.target.dataset.v!==undefined){tag=e.target.dataset.v;run();}});
  q.addEventListener('input',run);
  var m=location.search.match(/[?&]q=([^&]*)/);if(m)q.value=decodeURIComponent(m[1].replace(/\\+/g,' '));
  run();
})();
"""


def build_blog_index(posts: list[dict]):
    """Build the blog index page."""
    post_list_html = '<ul class="post-list">\n'
    current_year = None
    for post in posts:
        year_html = ""
        if post["year"] != current_year:
            current_year = post["year"]
            year_html = f'<span class="year">{current_year}</span>'
        else:
            year_html = '<span class="year"></span>'

        ptags = post["meta"].get("tags") or []
        if isinstance(ptags, str):
            ptags = [ptags]
        hay = html_lib.escape(" ".join([post["title"], post["description"], *map(str, ptags)]).lower(), quote=True)
        post_list_html += f'''    <li data-s="{hay}" data-tags="{html_lib.escape("|".join(map(str, ptags)), quote=True)}">
        {year_html}
        <span class="title"><a href="{post["url"]}">{post["title"]}</a></span>
    </li>\n'''
    post_list_html += '</ul>'
    tag_counts = {}
    for p_ in posts:
        t_ = p_["meta"].get("tags") or []
        for t in ([t_] if isinstance(t_, str) else t_):
            tag_counts[str(t)] = tag_counts.get(str(t), 0) + 1
    top_tags = sorted(tag_counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))[:10]
    chips_html = '<button type="button" class="proj-chip active" data-v="">All</button>' + "".join(
        f'<button type="button" class="proj-chip" data-v="{html_lib.escape(t, quote=True)}">{html_lib.escape(t)}</button>' for t, _ in top_tags
    )
    blog_tools = f'''
            <div class="proj-tools">
                <input type="search" id="blog-search" placeholder="Search posts: rust, django, telegram…" aria-label="Search posts" autocomplete="off" />
                <div class="proj-chips" id="blog-chips">{chips_html}</div>
                <p class="proj-count" id="blog-count" aria-live="polite"></p>
            </div>'''

    blog_cta = '''
        <p class="blog-cta-lead">Engineering notes on Rust, Python, hosting, and ML. For client work, full-time roles, or collaboration:</p>
        <ul class="blog-cta-links">
            <li><a href="/work-with-me/">Work with me</a></li>
            <li><a href="/projects/">Projects</a></li>
            <li><a href="/resume/">Resume</a></li>
            <li><a href="/contributions/">Open source</a></li>
        </ul>
    '''

    content_html = f'''
        <section>
            <h1 class="section-header">Blog</h1>
            <p class="blog-intro">Notes on Rust, Python, hosting, and ML.</p>
            {blog_tools}
            {post_list_html}
            <p class="proj-empty" id="blog-empty" hidden>No posts match. Try another word.</p>
        </section>
        <script>{BLOG_SEARCH_JS}</script>
        <section class="blog-funnel">
            <h2 class="section-header">Hiring &amp; consulting</h2>
            {blog_cta}
        </section>
    '''
    
    blog_url = canonical_url("/blog")
    blog_schema_json = blog_schema(posts)
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Blog", blog_url),
    ])
    extra_schema = (
        '<script type="application/ld+json">\n' + blog_schema_json + '\n</script>\n'
        '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    )
    
    template = read_template("base.html")
    html = render_template(
        template,
        title="Blog",
        title_tag=title_for_tag("Blog"),
        description="Technical blog: Rust, Python, ML, DevOps, Telegram bots, and software engineering — by Esubalew Chekol (Addis Ababa). See Work with me for consulting and hiring.",
        keywords="software engineering blog, Rust, Python, machine learning, Addis Ababa developer, Ethiopia, PyO3, Telegram bots, technical blog, Esubalew Chekol",
        og_title="Blog | Esubalew Chekol",
        og_description="Technical blog: Rust, Python, ML, DevOps — by Esubalew Chekol (Addis Ababa). Work with me for consulting and hiring.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-blog.png",
        og_image_alt="Blog | Esubalew Chekol",
        og_type="website",
        canonical_url=blog_url,
        content=content_html,
        website_schema_script=extra_schema,
    )
    
    blog_dir = OUTPUT / "blog"
    blog_dir.mkdir(exist_ok=True)
    (blog_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built blog/index.html")


MIN_INDEXABLE_TAG_POSTS = 2


def build_blog_tag_pages(posts: list[dict]):
    """Generate /blog/tags/<slug>/ archive pages for each tag found in blog posts."""
    all_tags = extract_all_tags(posts)
    if not all_tags:
        return

    template = read_template("base.html")
    tags_base = OUTPUT / "blog" / "tags"
    tags_base.mkdir(parents=True, exist_ok=True)

    tag_index_items = []
    for tag, tag_posts in sorted(all_tags.items()):
        slug = re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')
        tag_posts_sorted = sorted(tag_posts, key=lambda p: p["date"], reverse=True)

        post_list_html = '<ul class="post-list">\n'
        for post in tag_posts_sorted:
            post_list_html += f'''    <li>
        <span class="year">{post["year"]}</span>
        <span class="title"><a href="{post["url"]}">{post["title"]}</a></span>
    </li>\n'''
        post_list_html += '</ul>'

        content_html = f'''
            <section>
                <h1 class="section-header">Posts tagged &ldquo;{html_lib.escape(tag)}&rdquo;</h1>
                <p class="blog-intro">{len(tag_posts_sorted)} article{"s" if len(tag_posts_sorted) != 1 else ""} about {html_lib.escape(tag)}.</p>
                {post_list_html}
                <p><a href="/blog/">← All posts</a></p>
            </section>
        '''

        tag_url = canonical_url(f"/blog/tags/{slug}")
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("Blog", canonical_url("/blog")),
            (tag, tag_url),
        ])
        page_schema = collection_page_schema(
            f"Posts tagged \"{tag}\"",
            f"Blog posts about {tag} by Esubalew Chekol.",
            tag_url,
            tag_posts_sorted,
        )
        extra_schema = (
            '<script type="application/ld+json">\n' + page_schema + '\n</script>\n'
            '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
        )

        html = render_template(
            template,
            title=f"{tag} Articles",
            title_tag=title_for_tag(f"{tag} Articles"),
            description=f"Blog posts about {tag} by Esubalew Chekol. {len(tag_posts_sorted)} articles on {tag.lower()}, software engineering, and more.",
            keywords=f"{tag}, blog, software engineering, Esubalew Chekol",
            og_title=f"{tag} Articles | Esubalew Chekol",
            og_description=f"{len(tag_posts_sorted)} articles about {tag}.",
            og_image=f"{CANONICAL_SITE_URL}/assets/og-blog.png",
            og_image_alt=f"{tag} Articles | Esubalew Chekol",
            og_type="website",
            canonical_url=tag_url,
            content=content_html,
            website_schema_script=extra_schema,
            **(
                {}
                if len(tag_posts_sorted) >= MIN_INDEXABLE_TAG_POSTS
                else {"robots_meta": "noindex, follow", "googlebot_meta": "noindex, follow"}
            ),
        )

        tag_dir = tags_base / slug
        tag_dir.mkdir(exist_ok=True)
        (tag_dir / "index.html").write_text(html, encoding="utf-8")
        tag_index_items.append({"tag": tag, "slug": slug, "count": len(tag_posts_sorted)})

    tag_list_html = '<ul class="post-list">\n'
    for item in sorted(tag_index_items, key=lambda x: -x["count"]):
        tag_list_html += f'''    <li>
        <span class="title"><a href="/blog/tags/{item["slug"]}/">{html_lib.escape(item["tag"])}</a></span>
        <span class="year">{item["count"]} posts</span>
    </li>\n'''
    tag_list_html += '</ul>'

    tags_index_content = f'''
        <section>
            <h1 class="section-header">Blog Topics</h1>
            <p class="blog-intro">Browse articles by topic.</p>
            {tag_list_html}
                <p><a href="/blog/">← All posts</a></p>
        </section>
    '''
    tags_index_url = canonical_url("/blog/tags")
    tags_breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Blog", canonical_url("/blog")),
        ("Topics", tags_index_url),
    ])
    tags_index_html = render_template(
        template,
        title="Blog Topics",
        title_tag=title_for_tag("Blog Topics"),
        description="Browse blog posts by topic: Rust, Python, machine learning, tutorials, and more.",
        keywords="blog topics, tags, Rust, Python, machine learning, tutorials",
        og_title="Blog Topics | Esubalew Chekol",
        og_description="Browse articles by topic.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-blog.png",
        og_image_alt="Blog Topics | Esubalew Chekol",
        og_type="website",
        canonical_url=tags_index_url,
        content=tags_index_content,
        website_schema_script='<script type="application/ld+json">\n' + tags_breadcrumb + '\n</script>',
    )
    (tags_base / "index.html").write_text(tags_index_html, encoding="utf-8")
    print(f"✓ Built {len(tag_index_items)} blog tag pages + tags index")


def build_blog_posts(posts: list[dict]):
    """Build individual blog post pages."""
    template = read_template("blog-post.html")
    blog_dir = OUTPUT / "blog"
    blog_dir.mkdir(exist_ok=True)
    
    for post in posts:
        content_html = render_markdown(post["content"])
        tags_raw = post["meta"].get("tags", [])
        tags_meta = article_tag_meta(tags_raw)
        
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("Blog", canonical_url("/blog")),
            (post["title"], canonical_url(post["url"])),
        ])
        html = render_template(
            template,
            title=post["title"],
            title_tag=title_for_tag(post["title"]),
            description=post["description"],
            keywords=post["meta"].get("keywords", ""),
            og_title=post["meta"].get("og:title", post["title"]),
            og_description=post["meta"].get("og:description", post["description"]),
            og_image=f"{CANONICAL_SITE_URL}{post['meta'].get('og:image', '/assets/og-blog.png')}",
            og_image_alt=post["meta"].get("og:image:alt", f"{post['title']} - Esubalew Chekol"),
            og_type="article",
            canonical_url=canonical_url(post["url"]),
            date=post["date_str"],
            date_formatted=post["date_formatted"],
            content=content_html,
            breadcrumb_json=breadcrumb,
            article_tags=tags_meta,
        )
        
        post_dir = blog_dir / post["slug"]
        post_dir.mkdir(exist_ok=True)
        (post_dir / "index.html").write_text(html, encoding="utf-8")
    
    print(f"✓ Built {len(posts)} blog posts")


PROJECTS_SEARCH_JS = r"""
(function(){
  var list=document.getElementById('proj-list'),q=document.getElementById('proj-search'),
      chips=document.getElementById('proj-chips'),count=document.getElementById('proj-count'),
      empty=document.getElementById('proj-empty'),cat='';
  var groups=[],cur=null;
  Array.prototype.forEach.call(list.children,function(el){
    if(el.tagName==='H2'){cur={h:el,ul:null,name:el.textContent.trim()};groups.push(cur);}
    else if(el.tagName==='UL'&&cur){cur.ul=el;}
  });
  function chip(label,val){
    var b=document.createElement('button');b.type='button';b.textContent=label;b.className='proj-chip';
    b.onclick=function(){cat=val;run();};b.dataset.v=val;chips.appendChild(b);
  }
  chip('All','');groups.forEach(function(g){chip(g.name,g.name);});
  function run(){
    var t=q.value.toLowerCase().trim().split(/\s+/).filter(Boolean),n=0;
    groups.forEach(function(g){
      var shown=0;
      if(g.ul){Array.prototype.forEach.call(g.ul.children,function(li){
        var hay=(g.name+' '+li.textContent).toLowerCase();
        var ok=(!cat||cat===g.name)&&t.every(function(w){return hay.indexOf(w)>-1;});
        li.hidden=!ok;if(ok)shown++;
      });}
      g.h.hidden=!shown;if(g.ul)g.ul.hidden=!shown;n+=shown;
    });
    Array.prototype.forEach.call(chips.children,function(b){b.classList.toggle('active',b.dataset.v===cat);});
    count.textContent=n+(n===1?' project':' projects');
    empty.hidden=n>0;
    try{history.replaceState(null,'',q.value?'?q='+encodeURIComponent(q.value):location.pathname);}catch(e){}
  }
  q.addEventListener('input',run);
  var m=location.search.match(/[?&]q=([^&]*)/);if(m)q.value=decodeURIComponent(m[1].replace(/\+/g,' '));
  run();
})();
"""


def build_projects():
    """Build the projects page."""
    content = (CONTENT / "projects.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)
    
    body_html = render_markdown(body)
    
    content_html = f'''
        <section>
            <h1 class="section-header">Projects</h1>
            <div class="proj-tools">
                <input type="search" id="proj-search" placeholder="Search projects: rust, python, ai, telegram…" aria-label="Search projects" autocomplete="off" />
                <div class="proj-chips" id="proj-chips"></div>
                <p class="proj-count" id="proj-count" aria-live="polite"></p>
            </div>
            <div class="projects-content" id="proj-list">
                {body_html}
            </div>
            <p class="proj-empty" id="proj-empty" hidden>No projects match. Try another word.</p>
        </section>
        <script>{PROJECTS_SEARCH_JS}</script>
    '''
    
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Projects", canonical_url("/projects")),
    ])
    page_url = canonical_url("/projects")
    page_schema = collection_page_schema("Projects", meta.get("description", ""), page_url)
    extra_schema = (
        '<script type="application/ld+json">\n' + page_schema + '\n</script>\n'
        '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    )
    
    template = read_template("base.html")
    title = meta.get("title", "Projects")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=meta.get("description", ""),
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", "Projects"),
        og_description=meta.get("og_description", ""),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-projects.png')}",
        og_image_alt=meta.get("og_image_alt", "Projects - Esubalew Chekol"),
        og_type="website",
        canonical_url=page_url,
        content=content_html,
        website_schema_script=extra_schema,
    )
    
    projects_dir = OUTPUT / "projects"
    projects_dir.mkdir(exist_ok=True)
    (projects_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built projects/index.html")


def jump_nav(html: str) -> str:
    """Small in-page nav built from the h2 headings of rendered HTML."""
    items = re.findall(r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', html, flags=re.S)
    items = [(i, re.sub(r"<[^>]+>|¶", "", t).strip()) for i, t in items]
    if len(items) < 2:
        return ""
    links = "".join(f'<a href="#{i}" class="proj-chip">{t}</a>' for i, t in items)
    return f'<nav class="proj-chips jump-nav no-print" aria-label="On this page">{links}</nav>'


SEARCH_PAGE_JS = r"""
(function(){
  var q=document.getElementById('page-search'),box=document.getElementById('page-results'),I=window.SITE_INDEX;
  function esc(s){return s.replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function run(){
    var t=q.value.toLowerCase().trim().split(/\\s+/).filter(Boolean);
    if(!t.length){box.innerHTML='<li><span>Type to search '+I.length+' pages, projects and posts.</span></li>';return;}
    var r=I.filter(function(i){var h=(i.t+' '+i.d+' '+i.k).toLowerCase();return t.every(function(w){return h.indexOf(w)>-1;});});
    box.innerHTML=r.length?r.map(function(i){return '<li><a href="'+esc(i.u)+'">'+esc(i.t)+'</a><span>'+esc(i.d)+'</span></li>';}).join(''):'<li><span>No matches. Try another word.</span></li>';
    try{history.replaceState(null,'',q.value?'?q='+encodeURIComponent(q.value):location.pathname);}catch(e){}
  }
  q.addEventListener('input',run);
  var m=location.search.match(/[?&]q=([^&]*)/);if(m)q.value=decodeURIComponent(m[1].replace(/\\+/g,' '));
  run();q.focus();
})();
"""


def build_search_page(posts):
    """Site-wide search page at /search/."""
    idx = json.dumps(build_site_index(posts), ensure_ascii=False).replace("</", "<\\/")
    content_html = f'''
        <section>
            <h1 class="section-header">Search</h1>
            <div class="proj-tools">
                <input type="search" id="page-search" placeholder="Search projects, posts, pages…" aria-label="Search the site" autocomplete="off" />
            </div>
            <ul class="site-results" id="page-results"></ul>
        </section>
        <script>window.SITE_INDEX={idx};{SEARCH_PAGE_JS}</script>
    '''
    page_url = canonical_url("/search")
    html = render_template(
        read_template("base.html"),
        title="Search",
        title_tag=title_for_tag("Search"),
        description="Search projects, blog posts and pages on esubalew.et.",
        keywords="",
        og_title="Search | Esubalew Chekol",
        og_description="Search projects, blog posts and pages.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-image.png",
        og_image_alt="Search | Esubalew Chekol",
        og_type="website",
        canonical_url=page_url,
        content=content_html,
        website_schema_script="",
    )
    d = OUTPUT / "search"
    d.mkdir(exist_ok=True)
    (d / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built search/index.html")


def build_resume():
    """Build the resume page."""
    content = (CONTENT / "resume.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)
    
    body_html = render_markdown(body)

    resume_hint = '<p class="resume-hint no-print"><small>Use your browser print dialog to print or save this page.</small></p>'

    resume_actions = f'''
            <div class="resume-actions no-print">
                <button type="button" class="resume-btn" onclick="window.print()">Print Resume</button>
            </div>
            {resume_hint}
    '''
    
    content_html = f'''
        <section class="resume">
            <h1 class="section-header">Resume</h1>
            {resume_actions}
            {jump_nav(body_html)}
            <div class="resume-content">
                {body_html}
            </div>
        </section>
    '''
    
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Resume", canonical_url("/resume")),
    ])
    extra_schema = '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    
    template = read_template("base.html")
    title = meta.get("title", "Resume")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=meta.get("description", ""),
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", "Resume"),
        og_description=meta.get("og_description", ""),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-resume.png')}",
        og_image_alt=meta.get("og_image_alt", "Resume - Esubalew Chekol"),
        og_type="profile",
        canonical_url=canonical_url("/resume"),
        content=content_html,
        website_schema_script=extra_schema,
    )
    
    resume_dir = OUTPUT / "resume"
    resume_dir.mkdir(exist_ok=True)
    (resume_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built resume/index.html")


def build_links():
    """Build the links page."""
    content = (CONTENT / "links.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)
    
    body_html = render_markdown(body)
    
    content_html = f'''
        <section>
            <h1 class="section-header">Links</h1>
            <div class="links-content">
                {body_html}
            </div>
        </section>
    '''
    
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Links", canonical_url("/links")),
    ])
    extra_schema = '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    
    template = read_template("base.html")
    title = meta.get("title", "Links")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=meta.get("description", ""),
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", "Links"),
        og_description=meta.get("og_description", ""),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
        og_image_alt=meta.get("og_image_alt", "Links - Esubalew Chekol"),
        og_type="website",
        canonical_url=canonical_url("/links"),
        content=content_html,
        website_schema_script=extra_schema,
    )
    
    links_dir = OUTPUT / "links"
    links_dir.mkdir(exist_ok=True)
    (links_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built links/index.html")


def build_writing():
    """Build the writing/collections hub (literature + church landing)."""
    content = (CONTENT / "writing.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)

    counts = {
        "{n_getem}": str(_count_md(CONTENT / "getem")),
        "{n_medebil}": str(_count_md(CONTENT / "medebil")),
        "{n_wegoch}": str(_count_md(CONTENT / "wegoch")),
        "{n_geez}": str(_count_md(CONTENT / "geez")),
        "{n_kidase}": str(_count_json_list(CONTENT / "kidase" / "list.json")),
        "{n_mezmur}": str(_count_md(CONTENT / "mezmur")),
        "{n_misbak}": str(_count_md(CONTENT / "misbak")),
        "{n_tselote}": str(_count_json_list(CONTENT / "tselote-negih" / "list.json")),
    }
    for token, value in counts.items():
        body = body.replace(token, value)

    body_html = render_markdown(body)

    content_html = f'''
        <section>
            <h1 class="section-header">Writing</h1>
            <div class="links-content">
                {body_html}
            </div>
        </section>
    '''

    page_url = canonical_url("/writing")
    title = meta.get("title", "Writing")
    description = meta.get("description", "")
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Writing", page_url),
    ])
    collection = collection_page_schema(
        title,
        description,
        page_url,
        _writing_collection_items(),
    )
    extra_schema = (
        '<script type="application/ld+json">\n' + collection + '\n</script>\n'
        '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    )

    template = read_template("base.html")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=description,
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", title),
        og_description=meta.get("og_description", description),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
        og_image_alt=meta.get("og_image_alt", "Writing - Esubalew Chekol"),
        og_type="website",
        canonical_url=page_url,
        content=content_html,
        website_schema_script=extra_schema,
        html_lang="en",
    )

    writing_dir = OUTPUT / "writing"
    writing_dir.mkdir(exist_ok=True)
    (writing_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built writing/index.html")


def load_fidel_data() -> dict:
    """Load Amharic Fidel chart data."""
    return json.loads((DATA / "fidel.json").read_text(encoding="utf-8"))


def _fidel_cell_html(letter: dict, base_roman: str, family_id: str = "", ejective: bool = False) -> str:
    """Render one interactive Fidel cell (table td or standalone div)."""
    ch = html_lib.escape(letter["char"])
    roman = html_lib.escape(letter["roman"])
    slug = html_lib.escape(letter.get("audio_slug", ""))
    sound_hint = letter.get("roman", "").replace("ä", "uh").replace("'", "")
    search = html_lib.escape(
        f"{letter['char']} {letter['roman']} {base_roman} {sound_hint} {family_id}"
    )
    eject = "true" if ejective else "false"
    mouth = html_lib.escape(letter.get("mouth_diagram", ""))
    inner = (
        f'<div class="fidel-cell" data-char="{ch}" data-roman="{roman}" '
        f'data-audio-slug="{slug}" data-search="{search}" data-ejective="{eject}" '
        f'data-family-id="{html_lib.escape(family_id)}" data-audio-ready="true">'
        f'<span class="fidel-glyph">{ch}</span>'
        f'<span class="fidel-roman">({roman})</span>'
        f'<span class="fidel-speaker" aria-hidden="true">🔊</span>'
        f"</div>"
    )
    return inner


def _fidel_cell_td(letter: dict, base_roman: str, family_id: str = "", ejective: bool = False) -> str:
    return f"<td>{_fidel_cell_html(letter, base_roman, family_id, ejective)}</td>"


def _render_fidel_pronunciation_key(key: list[dict]) -> str:
    rows = []
    for item in key:
        label = html_lib.escape(item.get("label", ""))
        sound = html_lib.escape(f'"{item.get("sound", "")}"')
        example = html_lib.escape(item.get("example", ""))
        note = item.get("note", "")
        label_cell = f"<strong>{label}</strong>"
        if note:
            label_cell += f' <span style="color:var(--color-text-tertiary)">({html_lib.escape(note)})</span>'
        order_num = item.get("order", "")
        order_str = html_lib.escape(str(order_num))
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(order_num, "th")
        rows.append(
            f"<tr><th scope=\"row\">{order_str}{suffix}</th>"
            f"<td>{label_cell}</td><td>{sound}</td><td>{example}</td></tr>"
        )
    return (
        '<table class="fidel-key-table"><thead><tr>'
        '<th scope="col">Order</th><th scope="col">Vowel</th>'
        '<th scope="col">Sound</th><th scope="col">Example</th>'
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    )


def _render_fidel_chart_rows(families: list[dict]) -> str:
    rows = []
    for family in families:
        base_label = html_lib.escape(family.get("base_label", ""))
        base_roman = family.get("base_roman", "")
        family_id = family.get("family_id", base_roman)
        ejective = family.get("ejective", False)
        ejective_cls = " ejective" if ejective else ""
        cells = "".join(
            _fidel_cell_td(letter, base_roman, family_id, ejective)
            for letter in family.get("letters", [])
        )
        rows.append(
            f'<tr data-family="{html_lib.escape(family_id)}" data-family-roman="{html_lib.escape(base_roman.lower())}">'
            f'<th scope="row" class="fidel-base{ejective_cls}">{base_label}</th>{cells}</tr>'
        )
        lab = family.get("labialized") or []
        if lab:
            lab_cells = "".join(
                _fidel_cell_td(letter, base_roman, family_id, ejective) for letter in lab
            )
            pad = max(0, 7 - len(lab))
            lab_cells += "<td></td>" * pad
            label = html_lib.escape("↳ extended")
            rows.append(
                f'<tr class="fidel-extended" data-family="{html_lib.escape(family_id)}" '
                f'data-family-roman="{html_lib.escape(base_roman.lower())}-ext">'
                f'<th scope="row" class="fidel-base">{label}</th>{lab_cells}</tr>'
            )
    return "".join(rows)


def _render_fidel_grid(families: list[dict]) -> str:
    sections = []
    for family in families:
        base_label = html_lib.escape(family.get("base_label", ""))
        family_id = family.get("family_id", family.get("base_roman", ""))
        base_roman = family.get("base_roman", "")
        ejective = family.get("ejective", False)
        letters = family.get("letters", []) + family.get("labialized", [])
        cells = "".join(
            _fidel_cell_html(letter, base_roman, family_id, ejective) for letter in letters
        )
        sections.append(
            f'<div class="fidel-grid-family" data-family="{html_lib.escape(family_id)}">'
            f'<h3 class="fidel-grid-family-title">{base_label}</h3>'
            f'<div class="fidel-grid-cells">{cells}</div></div>'
        )
    return "".join(sections)


def _render_fidel_list(families: list[dict]) -> str:
    items = []
    for family in families:
        base_label = html_lib.escape(family.get("base_label", ""))
        family_id = family.get("family_id", family.get("base_roman", ""))
        base_roman = family.get("base_roman", "")
        ejective = family.get("ejective", False)
        letters = family.get("letters", []) + family.get("labialized", [])
        chips = "".join(
            _fidel_cell_html(letter, base_roman, family_id, ejective) for letter in letters
        )
        items.append(
            f'<details class="fidel-list-item" data-family="{html_lib.escape(family_id)}">'
            f'<summary>{base_label}</summary>'
            f'<div class="fidel-list-chips">{chips}</div></details>'
        )
    return "".join(items)


def _render_fidel_lookalike_options(groups: list[dict]) -> str:
    opts = ['<option value="">All families</option>']
    for group in groups:
        gid = html_lib.escape(group.get("id", ""))
        label = html_lib.escape(group.get("label", ""))
        ids = html_lib.escape(",".join(group.get("family_ids", [])))
        opts.append(f'<option value="{gid}" data-families="{ids}">{label}</option>')
    return "".join(opts)


def _render_fidel_lookalike_strip(groups: list[dict]) -> str:
    strips = []
    for group in groups:
        gid = html_lib.escape(group.get("id", ""))
        chars = " ".join(
            f'<span class="fidel-lookalike-char">{html_lib.escape(c)}</span>'
            for c in group.get("chars", [])
        )
        label = html_lib.escape(group.get("label", ""))
        strips.append(
            f'<div class="fidel-lookalike-strip" id="lookalike-{gid}" hidden>'
            f'<strong>{label}:</strong> {chars}</div>'
        )
    return "".join(strips)


def _render_fidel_punctuation(punctuation: list[dict]) -> str:
    if not punctuation:
        return ""
    cells = []
    for mark in punctuation:
        ch = html_lib.escape(mark.get("char", ""))
        name = html_lib.escape(mark.get("english", mark.get("name", "")))
        usage = html_lib.escape(mark.get("usage", ""))
        cells.append(
            f'<div class="fidel-punct-cell">'
            f'<span class="fidel-punct-glyph">{ch}</span>'
            f'<span class="fidel-punct-name">{name}</span>'
            f'<span class="fidel-punct-usage">{usage}</span></div>'
        )
    return "".join(cells)


def _build_fidel_client_data(data: dict) -> str:
    """Compact JSON for client-side practice tools."""
    letters = []
    for family in data.get("families", []):
        fid = family.get("family_id", "")
        ejective = family.get("ejective", False)
        for letter in family.get("letters", []) + family.get("labialized", []):
            letters.append({
                "char": letter.get("char", ""),
                "roman": letter.get("roman", ""),
                "audio_slug": letter.get("audio_slug", ""),
                "family_id": fid,
                "ejective": ejective,
            })
    payload = {
        "letters": letters,
        "lookalike_groups": data.get("lookalike_groups", []),
        "punctuation": data.get("punctuation", []),
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _render_fidel_extended_section(families: list[dict]) -> str:
    """Placeholder for optional standalone extended section (labialized rows are inline)."""
    return ""


def _render_fidel_numerals(numerals: list[dict]) -> str:
    cells = []
    for num in numerals:
        ch = html_lib.escape(num["char"])
        val = html_lib.escape(str(num["value"]))
        cells.append(
            f'<div class="fidel-num-cell" data-char="{ch}" data-roman="{val}" data-search="{ch} {val}">'
            f'<span class="fidel-num-glyph">{ch}</span>'
            f'<span class="fidel-num-value">{val}</span></div>'
        )
    return "".join(cells)


def _fidel_structured_data(
    title: str,
    subtitle: str,
    description: str,
    canonical: str,
    og_image: str,
) -> str:
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": ["LearningResource", "WebPage"],
            "name": title,
            "headline": f"{title} – Amharic Alphabet",
            "alternativeHeadline": subtitle,
            "description": description,
            "image": og_image,
            "url": canonical,
            "author": {
                "@type": "Person",
                "name": "Esubalew Chekol",
                "url": CANONICAL_SITE_URL,
            },
            "publisher": {
                "@type": "Person",
                "name": "Esubalew Chekol",
                "url": CANONICAL_SITE_URL,
            },
            "inLanguage": ["am", "en"],
            "learningResourceType": "Interactive reference chart",
            "teaches": {
                "@type": "Language",
                "name": "Amharic",
                "sameAs": "https://en.wikipedia.org/wiki/Amharic",
            },
            "about": [
                {
                    "@type": "Thing",
                    "name": "Ge'ez script",
                    "sameAs": "https://en.wikipedia.org/wiki/Ge%CA%BDez_script",
                },
                {
                    "@type": "Thing",
                    "name": "Fidel",
                    "sameAs": "https://en.wikipedia.org/wiki/Amharic",
                },
            ],
            "isPartOf": {
                "@type": "WebSite",
                "name": "Esubalew Chekol",
                "url": CANONICAL_SITE_URL,
            },
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        },
        ensure_ascii=False,
    )


def build_fidel():
    """Build the Amharic Fidel reference page."""
    data = load_fidel_data()
    meta = data.get("meta", {})
    families = data.get("families", [])
    key = data.get("pronunciation_key", [])
    numerals = data.get("numerals", [])
    lookalikes = data.get("lookalike_groups", [])
    punctuation = data.get("punctuation", [])

    column_headers = "".join(
        f'<th scope="col">{html_lib.escape(item.get("column", ""))}</th>'
        for item in key
    )
    pronunciation_key_html = _render_fidel_pronunciation_key(key)
    chart_rows = _render_fidel_chart_rows(families)
    grid_html = _render_fidel_grid(families)
    list_html = _render_fidel_list(families)
    lookalike_options = _render_fidel_lookalike_options(lookalikes)
    lookalike_strips = _render_fidel_lookalike_strip(lookalikes)
    punctuation_html = _render_fidel_punctuation(punctuation)
    extended_section = _render_fidel_extended_section(families)
    numerals_html = _render_fidel_numerals(numerals)
    fidel_data_script = (
        f'<script>window.FIDEL_DATA={_build_fidel_client_data(data)};</script>'
    )

    title = meta.get("title", "ፊደል")
    subtitle = meta.get("subtitle", "Complete Amharic alphabet (Fidel) organized by family")
    description = meta.get(
        "description",
        "Complete Amharic alphabet (Fidel) with English phonetic pronunciation.",
    )
    keywords = (
        "Amharic alphabet, Fidel, Ethiopian alphabet, Ge'ez script, Amharic letters, "
        "Amharic pronunciation, learn Amharic, ፊደል, Ethiopian language"
    )
    page_url = canonical_url("/fidel")
    og_image = f"{CANONICAL_SITE_URL}/assets/og-fidel.png"
    breadcrumb = _writing_crumbs(("ፊደል", page_url))
    structured_data_json = _fidel_structured_data(
        title, subtitle, description, page_url, og_image
    )

    template = read_template("fidel.html")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(f"{title} – Amharic Alphabet"),
        meta_title=html_lib.escape(title),
        meta_subtitle=html_lib.escape(subtitle),
        description=description,
        keywords=keywords,
        og_title=f"{title} – Amharic Alphabet | Esubalew Chekol",
        og_description=description,
        og_image=og_image,
        og_image_alt=f"{title} – Amharic alphabet chart with English pronunciation",
        canonical_url=page_url,
        breadcrumb_json=breadcrumb,
        structured_data_json=structured_data_json,
        pronunciation_key_html=pronunciation_key_html,
        column_headers=column_headers,
        chart_rows=chart_rows,
        grid_html=grid_html,
        list_html=list_html,
        lookalike_options=lookalike_options,
        lookalike_strips=lookalike_strips,
        punctuation_html=punctuation_html,
        extended_section=extended_section,
        numerals_html=numerals_html,
        fidel_data_script=fidel_data_script,
    )

    out_dir = OUTPUT / "fidel"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built fidel/index.html")


def build_work_with_me():
    """Build the work-with-me page (clients, employers, collaborators)."""
    content = (CONTENT / "work-with-me.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)

    body_html = render_markdown(body)

    content_html = f'''
        <section>
            <h1 class="section-header">Work with me</h1>
            {jump_nav(body_html)}
            <div class="work-with-me-content">
                {body_html}
            </div>
        </section>
    '''

    page_url = canonical_url("/work-with-me")
    breadcrumb = breadcrumb_json_list(
        [("Home", CANONICAL_SITE_URL), ("Work with me", page_url)]
    )
    page_schema = collection_page_schema(
        meta.get("title", "Work with me"),
        meta.get("description", ""),
        page_url,
    )
    extra_schema = (
        '<script type="application/ld+json">\n' + page_schema + '\n</script>\n'
        '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    )

    template = read_template("base.html")
    title = meta.get("title", "Work with me")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=meta.get("description", ""),
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", title),
        og_description=meta.get("og_description", meta.get("description", "")),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
        og_image_alt=meta.get("og_image_alt", "Work with me — Esubalew Chekol"),
        og_type="website",
        canonical_url=page_url,
        content=content_html,
        website_schema_script=extra_schema,
    )

    wdir = OUTPUT / "work-with-me"
    wdir.mkdir(exist_ok=True)
    (wdir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built work-with-me/index.html")


LULU_ADERA_URL = (
    "https://www.lulu.com/shop/esubalew-chekol-muluye/adera/"
    "paperback/product-v8nr4wj.html"
)
LULU_ADERA_EBOOK_URL = (
    "https://www.lulu.com/shop/esubalew-chekol-muluye/"
    "%E1%8A%A0%E1%8B%B0%E1%88%AB-adera/ebook/product-2mg2g2m.html"
)
ADERA_ISBN = "978-0-557-92636-7"


def adera_book_schema(canonical: str, og_image: str, description: str) -> str:
    """Book + WebPage JSON-LD so ISBN, language, and the Lulu offers are crawlable."""
    author = {
        "@type": "Person",
        "name": "Esubalew Chekol Muluye",
        "alternateName": ["Esubalew Chekol", "እሱባለው ቸኮል ሙሉዬ"],
        "url": CANONICAL_SITE_URL,
    }
    publisher = {
        "@type": "Organization",
        "name": "Lulu Press, Inc.",
        "url": "https://www.lulu.com",
    }
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Book",
                    "@id": f"{canonical}#book",
                    "name": "Adera",
                    "alternateName": ["አደራ", "Adera የግጥም ስብስብ"],
                    "inLanguage": "am",
                    "genre": ["Poetry", "Amharic poetry"],
                    "description": description,
                    "image": og_image,
                    "url": canonical,
                    "sameAs": [LULU_ADERA_URL, LULU_ADERA_EBOOK_URL],
                    "datePublished": "2026-08-23",
                    "author": author,
                    "publisher": publisher,
                    "workExample": [
                        {
                            "@type": "Book",
                            "@id": f"{canonical}#paperback",
                            "bookFormat": "https://schema.org/Paperback",
                            "isbn": ADERA_ISBN,
                            "numberOfPages": 156,
                            "inLanguage": "am",
                            "url": LULU_ADERA_URL,
                            "offers": {
                                "@type": "Offer",
                                "url": LULU_ADERA_URL,
                                "priceCurrency": "USD",
                                "price": "18.99",
                                "availability": "https://schema.org/InStock",
                            },
                        },
                        {
                            "@type": "Book",
                            "@id": f"{canonical}#ebook",
                            "bookFormat": "https://schema.org/EBook",
                            "inLanguage": "am",
                            "url": LULU_ADERA_EBOOK_URL,
                            "offers": {
                                "@type": "Offer",
                                "url": LULU_ADERA_EBOOK_URL,
                                "priceCurrency": "USD",
                                "price": "2.99",
                                "availability": "https://schema.org/InStock",
                            },
                        },
                    ],
                },
                {
                    "@type": "WebPage",
                    "@id": canonical,
                    "url": canonical,
                    "name": "Adera",
                    "inLanguage": ["am", "en"],
                    "isPartOf": {
                        "@type": "WebSite",
                        "name": "Esubalew Chekol",
                        "url": CANONICAL_SITE_URL,
                    },
                    "mainEntity": {"@id": f"{canonical}#book"},
                },
            ],
        },
        ensure_ascii=False,
    )


def build_adera():
    """Build the Adera book page. Shop link only — no poems on this page."""
    content = (CONTENT / "adera.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)

    body_html = render_markdown(body)

    content_html = f'''
        <section>
            <h1 class="section-header">Adera</h1>
            <div class="post-content">
                {body_html}
            </div>
        </section>
    '''

    page_url = canonical_url("/adera")
    og_image = f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/adera-cover.jpg')}"
    description = meta.get("description", "")
    breadcrumb = _writing_crumbs(("Adera", page_url))
    book_schema = adera_book_schema(page_url, og_image, description)
    extra_schema = (
        '<script type="application/ld+json">\n' + book_schema + '\n</script>\n'
        '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    )

    template = read_template("base.html")
    title = meta.get("title", "Adera")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=description,
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", title),
        og_description=meta.get("og_description", description),
        og_image=og_image,
        og_image_alt=meta.get("og_image_alt", "Cover of Adera"),
        og_type="book",
        canonical_url=page_url,
        content=content_html,
        website_schema_script=extra_schema,
        html_lang="am",
    )

    adir = OUTPUT / "adera"
    adir.mkdir(exist_ok=True)
    (adir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built adera/index.html")


def build_contributions():
    """Build the OSS contributions page."""
    content = (CONTENT / "contributions.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)
    snapshot = load_merged_prs_data()
    stats = snapshot.get("stats", {})
    body_html = render_markdown(body)
    generated_at = format_iso_date(snapshot.get("generated_at"), "%B %d, %Y")
    source_label = {
        "graphql": "GitHub GraphQL",
        "rest-fallback": "GitHub public API",
    }.get(snapshot.get("source"), "GitHub snapshot")
    generated_note = (
        f'<p class="contributions-updated">Updated {generated_at} from {source_label}.</p>'
        if generated_at
        else '<p class="contributions-updated">Using the latest saved GitHub snapshot for merged public pull requests.</p>'
    )
    stat_cards = [
        ("Total merged PRs", f'{int(stats.get("total_merged_prs", 0))}'),
        ("Merge success rate", f'{float(stats.get("merge_success_rate", 0.0)):.1f}%'),
        ("Avg PR size", f'{round(float(stats.get("average_pr_size", 0.0)))} lines'),
        ("Reach", f'{int(stats.get("org_count", 0))} orgs · {int(stats.get("repo_count", 0))} repos'),
    ]
    stat_cards_html = "".join(
        f'''
        <article class="contribution-stat-card">
            <p class="contribution-stat-label">{label}</p>
            <p class="contribution-stat-value">{value}</p>
        </article>'''
        for label, value in stat_cards
    )
    content_html = f'''
        <section>
            <h1 class="section-header">Contributions</h1>
            <div class="projects-content contributions-content">
                {body_html}
                {generated_note}
                <div class="contribution-stat-grid">
                    {stat_cards_html}
                </div>

                <h2>Contributions over time</h2>
                {render_contribution_chart(snapshot.get("timeline", []))}

                <div class="contribution-panels">
                    <div>
                        <h2>Top repos contributed to</h2>
                        {render_ranked_list(snapshot.get("top_repos", []), "No repository contribution data yet.")}
                    </div>
                    <div>
                        <h2>Contributions by org</h2>
                        {render_ranked_list(snapshot.get("contributions_by_org", []), "No organization contribution data yet.")}
                    </div>
                </div>

                <h2>Merged PR feed</h2>
                {render_merged_pr_feed(snapshot.get("prs", []))}
            </div>
        </section>
    '''
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Contributions", canonical_url("/contributions")),
    ])
    extra_schema = '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    
    template = read_template("base.html")
    title = meta.get("title", "Contributions")
    html = render_template(
        template,
        title=title,
        title_tag=title_for_tag(title),
        description=meta.get("description", ""),
        keywords=meta.get("keywords", ""),
        og_title=meta.get("og_title", title),
        og_description=meta.get("og_description", meta.get("description", "")),
        og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-projects.png')}",
        og_image_alt=meta.get("og_image_alt", "Open source contributions - Esubalew Chekol"),
        og_type=meta.get("og_type", "website"),
        canonical_url=canonical_url("/contributions"),
        content=content_html,
        website_schema_script=extra_schema,
    )
    contributions_dir = OUTPUT / "contributions"
    contributions_dir.mkdir(exist_ok=True)
    (contributions_dir / "index.html").write_text(html, encoding="utf-8")

    data_dir = OUTPUT / "data"
    data_dir.mkdir(exist_ok=True)
    (data_dir / "merged-prs.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("✓ Built contributions/index.html")
    print("✓ Wrote data/merged-prs.json")


def build_wegoch():
    """Build all weg pages."""
    wegoch_dir = CONTENT / "wegoch"
    if not wegoch_dir.exists():
        return []
    
    works = []
    template = read_template("work.html")
    output_base = OUTPUT / "wegoch"
    output_base.mkdir(exist_ok=True)
    
    for md_file in wegoch_dir.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        
        date_str = meta.get("date", "")
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            date = datetime.now()
        slug = md_file.stem
        url = public_path(f"/wegoch/{slug}")
        
        content_html = render_markdown(body)
        title = meta.get("title", slug.replace("-", " ").title())
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("ወጎች", canonical_url("/wegoch")),
            (title, canonical),
        )
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title),
            description=_resolve_description(str(meta.get("description") or ""), str(title), body, "wegoch"),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og_title", meta.get("title", "")),
            og_description=_resolve_description(
                str(meta.get("og_description") or meta.get("description") or ""),
                str(title), body, "wegoch",
            ),
            og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og_image_alt", f"{title} - Esubalew Chekol"),
            og_type="article",
            canonical_url=canonical,
            date=date_str,
            date_formatted=date.strftime("%B {0}, %Y").format(date.day),
            content=content_html,
            back_url="/wegoch/",
            back_label="Back to Wegoch",
            breadcrumb_json=breadcrumb,
        )
        
        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")
        
        works.append({
            "title": title,
            "url": url,
            "slug": slug,
            "type": "weg",
            "date": date,
            "date_formatted": date.strftime("%B %d, %Y"),
            "date_humanized": humanize_date(date),
        })
    
    works.sort(key=lambda x: x["date"], reverse=True)
    if works:
        print(f"✓ Built {len(works)} weg pages")
    return works


def build_getem():
    """Build all poem pages."""
    getem_dir = CONTENT / "getem"
    if not getem_dir.exists():
        return []
    
    works = []
    template = read_template("work.html")
    output_base = OUTPUT / "getem"
    output_base.mkdir(exist_ok=True)
    
    for md_file in getem_dir.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        
        date_str = meta.get("date", "")
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            date = datetime.now()
        slug = md_file.stem
        url = public_path(f"/getem/{slug}")
        
        content_html = render_markdown(body)
        title = meta.get("title", slug.replace("-", " ").title())
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("ግጥሞች", canonical_url("/getem")),
            (title, canonical),
        )
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title),
            description=_resolve_description(str(meta.get("description") or ""), str(title), body, "getem"),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og_title", meta.get("title", "")),
            og_description=_resolve_description(
                str(meta.get("og_description") or meta.get("description") or ""),
                str(title), body, "getem",
            ),
            og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og_image_alt", f"{title} - Esubalew Chekol"),
            og_type="article",
            canonical_url=canonical,
            date=date_str,
            date_formatted=date.strftime("%B {0}, %Y").format(date.day),
            content=content_html,
            back_url="/getem/",
            back_label="Back to Getem",
            breadcrumb_json=breadcrumb,
        )
        
        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")
        
        works.append({
            "title": title,
            "url": url,
            "slug": slug,
            "type": "poem",
            "date": date,
            "date_formatted": date.strftime("%B %d, %Y"),
            "date_humanized": humanize_date(date),
        })
    
    works.sort(key=lambda x: x["date"], reverse=True)
    if works:
        print(f"✓ Built {len(works)} poem pages")
    return works


_READER_NOTE_HEADING_RE = re.compile(
    r"^##[ \t]+(?:ምንጭ|ማስታወሻ|Note for the reader)[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)


def _split_reader_note(meta: dict, body: str) -> tuple[str, str]:
    """Frontmatter reader_note, or a ## ምንጭ section.

    The section ends at the next ## heading, a --- rule, or the first blank line
    so the work body is not swallowed.
    """
    note = str(meta.get("reader_note") or "").strip()
    heading = _READER_NOTE_HEADING_RE.search(body)
    if not heading:
        return note, body
    after = body[heading.end():].lstrip("\n")
    next_h = re.search(r"^##[ \t]+", after, re.MULTILINE)
    hr = re.search(r"^---\s*$", after, re.MULTILINE)
    cuts = [m.start() for m in (next_h, hr) if m]
    if cuts:
        cut = min(cuts)
        section = after[:cut].strip()
        rest = after[cut:]
        if rest.lstrip().startswith("---"):
            rest = re.sub(r"^---\s*(?:\n|$)", "", rest.lstrip(), count=1)
        remaining = (body[: heading.start()] + rest).strip()
    else:
        blank = re.search(r"\n\s*\n", after)
        if blank:
            section = after[: blank.start()].strip()
            remaining = (body[: heading.start()] + after[blank.end():]).strip()
        else:
            section = after.strip()
            remaining = body[: heading.start()].strip()
    if not note:
        note = section
    return note, remaining



def _reader_note_html(note_md: str) -> str:
    """Render the reader note in a box above the work body (not a poem stanza)."""
    if not note_md:
        return ""
    inner = render_markdown(note_md)
    return (
        '<aside class="reader-note" aria-label="ምንጭ">'
        '<p class="reader-note-label">ምንጭ</p>'
        f"{inner}"
        "</aside>"
    )


def build_medebil():
    """Build መድብል: poems by others, collected here. Not original getem."""
    medebil_dir = CONTENT / "medebil"
    medebil_dir.mkdir(exist_ok=True)

    works = []
    template = read_template("work.html")
    output_base = OUTPUT / "medebil"
    output_base.mkdir(exist_ok=True)

    for md_file in medebil_dir.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        note_md, body = _split_reader_note(meta, body)

        date_str = meta.get("date", "")
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            date = datetime.now()
        slug = md_file.stem
        url = public_path(f"/medebil/{slug}")

        content_html = render_markdown(body)
        title = meta.get("title", slug.replace("-", " ").title())
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("መድብል", canonical_url("/medebil")),
            (title, canonical),
        )
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title),
            description=_resolve_description(str(meta.get("description") or ""), str(title), body, "medebil"),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og_title", meta.get("title", "")),
            og_description=_resolve_description(
                str(meta.get("og_description") or meta.get("description") or ""),
                str(title), body, "medebil",
            ),
            og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', f'/assets/og-medebil-{slug}.png')}",
            og_image_alt=meta.get("og_image_alt", f"{title} - Esubalew Chekol"),
            og_type="article",
            canonical_url=canonical,
            date=date_str,
            date_formatted=date.strftime("%B {0}, %Y").format(date.day),
            reader_note_html=_reader_note_html(note_md),
            content=content_html,
            back_url="/medebil/",
            back_label="ወደ መድብል",
            breadcrumb_json=breadcrumb,
        )

        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")

        works.append({
            "title": title,
            "url": url,
            "slug": slug,
            "type": "note",
            "date": date,
            "date_formatted": date.strftime("%B %d, %Y"),
            "date_humanized": humanize_date(date),
        })

    works.sort(key=lambda x: x["date"], reverse=True)
    if works:
        print(f"✓ Built {len(works)} medebil pages")
    else:
        print("✓ Built medebil collection (empty)")
    return works


_MEZMUR_REPEAT_RE = re.compile(r"(?:/|\()\s*(\d+|[\u1369-\u137C]+)\s*(?:/|\))")
_MEZMUR_CREDIT_RE = re.compile(r"ዘማሪት?|^(?:ግጥም(?: እና ዜማ)?|ዜማ)\b")
_MEZMUR_DATE_CAT_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}$")
_MEZMUR_PART_TITLE_RE = re.compile(r"(?:ቁ\.?\s*[0-9፩-፼]+|(?:^|\s)[0-9፩-፼]+\s*$)")
_MEZMUR_CANONICAL_PAIRS = (
    ("awde-1923", "awde-1922"),
)
_MEZMUR_LYRIC_FIXES = (
    ("ሲሰደደድ", "ሲሰደድ"),
    ("መልካ  ነው", "መልካም  ነው"),
    ("መልካ ነው", "መልካም ነው"),
)
_MEZMUR_EXTRA_REDIRECTS = (
    ("egziabher-melkam-new-2", "egziabher-melkam-new", "እግዚአብሔር መልካም ነው"),
    ("awde-1923", "egziabher-melkam-new", "እግዚአብሔር መልካም ነው"),
)
_MEZMUR_TITLE_FOLD = str.maketrans({
    "ዐ": "አ", "ኣ": "አ", "ዓ": "አ",
    "ዑ": "ኡ", "ዒ": "ኢ", "ዔ": "ኤ",
    "ዕ": "እ", "ዖ": "ኦ",
})
_ETHIOPIC_LETTER_RE = re.compile(r"[\u1200-\u137F]")


def _mezmur_is_english(title: str, body: str) -> bool:
    """English lyrics/titles stay off this mezmur collection."""
    plain = re.sub(r"<[^>]+>", " ", f"{title}\n{body}")
    latin = len(re.findall(r"[A-Za-z]", plain))
    ethiopic = len(_ETHIOPIC_LETTER_RE.findall(plain))
    total = latin + ethiopic
    if latin >= 60 and (not total or latin / total >= 0.7):
        return True
    title_latin = len(re.findall(r"[A-Za-z]", title or ""))
    title_ethiopic = len(_ETHIOPIC_LETTER_RE.findall(title or ""))
    return title_latin >= 10 and title_latin > title_ethiopic * 2


def _ethiopic_slug_map() -> tuple[dict[str, str], set[str]]:
    """SERA-style ASCII for title slugs: dinq-new, cheru-hoy, twedso."""
    vowels = ("e", "u", "i", "a", "e", "", "o")
    families = (
        (0x1200, "h"),
        (0x1208, "l"),
        (0x1210, "h"),
        (0x1218, "m"),
        (0x1220, "s"),
        (0x1228, "r"),
        (0x1230, "s"),
        (0x1238, "sh"),
        (0x1240, "q"),
        (0x1250, "q"),
        (0x1260, "b"),
        (0x1268, "v"),
        (0x1270, "t"),
        (0x1278, "ch"),
        (0x1280, "h"),
        (0x1290, "n"),
        (0x1298, "ny"),
        (0x12A8, "k"),
        (0x12B0, "h"),
        (0x12C8, "w"),
        (0x12D8, "z"),
        (0x12E0, "zh"),
        (0x12E8, "y"),
        (0x12F0, "d"),
        (0x1300, "j"),
        (0x1308, "g"),
        (0x1320, "t"),
        (0x1328, "ch"),
        (0x1330, "p"),
        (0x1338, "ts"),
        (0x1340, "ts"),
        (0x1348, "f"),
        (0x1350, "p"),
    )
    mapping: dict[str, str] = {}
    for start, cons in families:
        for i, vow in enumerate(vowels):
            mapping[chr(start + i)] = cons + vow
    mapping.update({
        "አ": "a", "ኡ": "u", "ኢ": "i", "ኣ": "a", "ኤ": "ie", "እ": "e", "ኦ": "o",
        "ዐ": "a", "ዑ": "u", "ዒ": "i", "ዓ": "a", "ዔ": "ie", "ዕ": "e", "ዖ": "o",
        "ኈ": "hwe", "ቈ": "qwe", "ኰ": "kwe", "ጐ": "gwe",
    })
    sixth = {chr(start + 5) for start, _ in families}
    return mapping, sixth


_ETHIOPIC_SLUG_MAP, _ETHIOPIC_SIXTH = _ethiopic_slug_map()
_mezmur_slug_cache: dict[str, str] | None = None


def _title_to_mezmur_slug(title: str) -> str:
    """Title-based public slug, same idea as /geez/twedso/."""
    words: list[str] = []
    current: list[str] = []
    at_word_start = True
    for ch in (title or "").strip():
        if ch.isspace() or ch in "-_/":
            if current:
                words.append("".join(current))
                current = []
            at_word_start = True
            continue
        mapped = _ETHIOPIC_SLUG_MAP.get(ch)
        if mapped is not None:
            if at_word_start and ch in _ETHIOPIC_SIXTH:
                mapped = mapped + "i"
            current.append(mapped)
            at_word_start = False
        elif ch.isascii() and ch.isalnum():
            current.append(ch.lower())
            at_word_start = False
    if current:
        words.append("".join(current))
    slug = "-".join(part for part in words if part)
    slug = re.sub(r"-+", "-", slug).strip("-")
    if len(slug) > 60:
        clipped = slug[:60].rsplit("-", 1)[0]
        slug = clipped or slug[:60]
    return slug or "mezmur"


def _mezmur_public_slugs() -> dict[str, str]:
    """File stem → public title slug. Named files keep their filename."""
    global _mezmur_slug_cache
    if _mezmur_slug_cache is not None:
        return _mezmur_slug_cache
    mezmur_dir = CONTENT / "mezmur"
    result: dict[str, str] = {}
    used: set[str] = set()
    files = sorted(mezmur_dir.glob("*.md")) if mezmur_dir.exists() else []
    for md_file in files:
        if not md_file.stem.startswith("awde-"):
            used.add(md_file.stem)
            result[md_file.stem] = md_file.stem
    for md_file in files:
        if not md_file.stem.startswith("awde-"):
            continue
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        title = str(meta.get("title") or md_file.stem)
        if _mezmur_is_english(title, body):
            continue
        base = _title_to_mezmur_slug(title)
        slug = base
        n = 2
        while slug in used:
            slug = f"{base}-{n}"
            n += 1
        used.add(slug)
        result[md_file.stem] = slug
    _mezmur_slug_cache = result
    return result


def _mezmur_redirect_html(title: str, dest: str) -> str:
    safe_dest = html_lib.escape(dest, quote=True)
    canonical = canonical_url(dest)
    safe_canonical = html_lib.escape(canonical, quote=True)
    image_path = "/assets/og-metsehaf.png" if dest.startswith("/metsehaf") else "/assets/og-mezmur.png"
    safe_image = html_lib.escape(absolute_canonical(image_path), quote=True)
    description = html_lib.escape(f"Redirect to the canonical page: {canonical}", quote=True)
    return (
        "<!DOCTYPE html>\n<html lang=\"am\"><head><meta charset=\"utf-8\">"
        f"<title>{html_lib.escape(title)}</title>"
        f'<meta name="description" content="{description}">'
        '<meta name="robots" content="noindex, follow">'
        f'<link rel="canonical" href="{safe_canonical}">'
        f'<meta property="og:url" content="{safe_canonical}">'
        f'<meta property="og:image" content="{safe_image}">'
        f'<meta name="twitter:image" content="{safe_image}">'
        f'<meta http-equiv="refresh" content="0;url={safe_dest}">'
        f"<script>location.replace({json.dumps(dest)}+location.hash)</script></head>"
        f"<body><p><a href=\"{safe_dest}\">{html_lib.escape(title)}</a></p></body></html>\n"
    )


def _mezmur_write_slug_redirects(
    output_base: Path, file_slug: str, public_slug: str, title: str, dest: str,
) -> None:
    dest_slug = dest.strip("/").rsplit("/", 1)[-1]
    targets = {public_slug}
    if file_slug.startswith("awde-"):
        targets.add(file_slug)
    for slug in targets:
        if slug == dest_slug:
            continue
        dest_dir = output_base / slug
        dest_dir.mkdir(exist_ok=True)
        (dest_dir / "index.html").write_text(
            _mezmur_redirect_html(title, dest), encoding="utf-8",
        )


def _mezmur_lyric_letters(text: str) -> str:
    text = _HTML_TAG_RE.sub(" ", text or "")
    text = html_lib.unescape(text)
    text = _ETHIOPIC_REPEAT_RE.sub(" ", text)
    text = _ETHIOPIC_PUNCT_RE.sub(" ", text)
    return "".join(_ETHIOPIC_LETTER_RE.findall(text))


def _mezmur_fold_title_letters(title: str) -> str:
    return _mezmur_lyric_letters(title).translate(_MEZMUR_TITLE_FOLD)


def _mezmur_consonant_key(letters: str) -> str:
    """Collapse Ethiopic vowel orders so ኪዳን / ክዳን compare as the same stem."""
    out: list[str] = []
    for ch in letters or "":
        code = ord(ch)
        if 0x1200 <= code <= 0x135A:
            out.append(chr(0x1200 + ((code - 0x1200) // 8) * 8))
        else:
            out.append(ch)
    return "".join(out)


def _mezmur_titles_related(a: str, b: str) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    if min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)):
        return True
    return abs(len(a) - len(b)) <= 1 and (a[:-1] == b[:-1] or a == b[:-1] or b == a[:-1])


def _mezmur_tirgum_state(body: str) -> str:
    """none / empty / present — whether the file has a real ትርጉም gloss."""
    spans = re.findall(r"<span>(.*?)</span>", body or "", flags=re.S)
    started = False
    gloss = []
    for raw in spans:
        plain = _mezmur_plain_line(raw)
        headed = _MEZMUR_TIRGUM_RE.match(plain)
        if headed:
            started = True
            rest = _MEZMUR_TIRGUM_PREFIX_RE.sub("", plain).strip()
            if rest:
                gloss.append(rest)
            continue
        if started:
            gloss.append(plain)
    if not started:
        return "none"
    return "present" if any(_mezmur_lyric_letters(item) for item in gloss) else "empty"


def _mezmur_title_fit(title_letters: str, body_letters: str) -> int:
    n = 0
    for i, ch in enumerate(title_letters):
        if i < len(body_letters) and body_letters[i] == ch:
            n += 1
        else:
            break
    return n


_mezmur_canonical_cache: dict[str, str] | None = None


def _mezmur_canonical_stems() -> dict[str, str]:
    """Map file stem → fuller/duplicate canonical stem. Self if unique."""
    global _mezmur_canonical_cache
    if _mezmur_canonical_cache is not None:
        return _mezmur_canonical_cache

    mezmur_dir = CONTENT / "mezmur"
    items: list[dict] = []
    if mezmur_dir.exists():
        for md_file in sorted(mezmur_dir.glob("*.md")):
            meta, body = parse_frontmatter(md_file.read_text(encoding="utf-8"))
            title = str(meta.get("title") or md_file.stem)
            if _mezmur_is_english(title, body):
                continue
            mid_raw = str(meta.get("awde_mid") or "")
            try:
                mid = int(mid_raw)
            except ValueError:
                mid = 10**9
            items.append({
                "stem": md_file.stem,
                "title": title,
                "body": body,
                "letters": _mezmur_lyric_letters(body),
                "title_letters": _mezmur_fold_title_letters(title),
                "spans": len(re.findall(r"<span>(.*?)</span>", body or "", flags=re.S)),
                "tirgum": _mezmur_tirgum_state(body),
                "part": bool(_MEZMUR_PART_TITLE_RE.search(title)),
                "mid": mid,
            })

    canonical = {item["stem"]: item["stem"] for item in items}

    def _mark(src: str, dest: str) -> None:
        while dest != canonical.get(dest, dest):
            dest = canonical[dest]
        if src == dest:
            return
        canonical[src] = dest

    for short in items:
        if len(short["letters"]) < 8 or short["part"]:
            continue
        best = None
        for full in items:
            if short["stem"] == full["stem"] or full["part"]:
                continue
            if not full["letters"].startswith(short["letters"]):
                continue
            extra = len(full["letters"]) - len(short["letters"])
            if extra < 8:
                continue
            related = _mezmur_titles_related(short["title_letters"], full["title_letters"])
            fuller_tirgum = full["tirgum"] == "present" and short["tirgum"] != "present"
            one_line = short["spans"] == 1 and full["spans"] >= 2
            more_lines = related and short["spans"] < full["spans"] and extra >= 16
            if not (related and one_line) and not fuller_tirgum and not more_lines:
                continue
            if best is None or extra > best[0]:
                best = (extra, full)
        if best:
            _mark(short["stem"], best[1]["stem"])

    for stub in items:
        if stub["part"] or canonical.get(stub["stem"], stub["stem"]) != stub["stem"]:
            continue
        if stub["spans"] > 2 or len(stub["letters"]) >= 24:
            continue
        sig = stub["title_letters"] if len(stub["title_letters"]) >= len(stub["letters"]) else stub["letters"]
        sig_c = _mezmur_consonant_key(sig)
        body_c = _mezmur_consonant_key(stub["letters"])
        if len(sig_c) < 8 and len(body_c) < 7:
            continue
        best = None
        for full in items:
            if stub["stem"] == full["stem"] or full["part"]:
                continue
            extra = len(full["letters"]) - len(stub["letters"])
            if extra < 8:
                continue
            full_c = _mezmur_consonant_key(full["letters"])
            title_hit = len(sig_c) >= 8 and full_c.startswith(sig_c)
            body_hit = (
                len(body_c) >= 7
                and full_c.startswith(body_c)
                and full["spans"] > stub["spans"]
            )
            if not title_hit and not body_hit:
                continue
            if best is None or extra > best[0]:
                best = (extra, full)
        if best:
            _mark(stub["stem"], best[1]["stem"])

    by_body: dict[str, list[dict]] = {}
    for item in items:
        if len(item["letters"]) >= 16:
            by_body.setdefault(item["letters"], []).append(item)
    for group in by_body.values():
        if len(group) < 2:
            continue
        winner = max(
            group,
            key=lambda item: (
                _mezmur_title_fit(item["title_letters"], item["letters"]),
                len(item["title_letters"]),
                -item["mid"],
            ),
        )
        for item in group:
            if item["stem"] != winner["stem"]:
                _mark(item["stem"], winner["stem"])

    stems = {item["stem"] for item in items}
    for src, dest in _MEZMUR_CANONICAL_PAIRS:
        if src in stems and dest in stems:
            _mark(src, dest)

    _mezmur_canonical_cache = canonical
    return canonical


def _mezmur_is_junk_category(category: str) -> bool:
    """Drop Awde upload folders: dates, DMKM_TSSS, A&L, and other Latin codes."""
    cat = (category or "").strip()
    if not cat:
        return True
    if _MEZMUR_DATE_CAT_RE.match(cat):
        return True
    return not _ETHIOPIC_LETTER_RE.search(cat)


def _mezmur_clean_keywords(raw: str) -> str:
    kept = []
    for part in (raw or "").split(","):
        token = part.strip()
        if not token:
            continue
        if _ETHIOPIC_LETTER_RE.search(token) or re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", token):
            kept.append(token)
    return ", ".join(dict.fromkeys(kept))


def _mezmur_repeat_to_geez(text: str) -> str:
    """Turn (2), /2/, /፪/ repeat marks into the site's small Ge'ez superscripts."""
    def _replace_repeat(m):
        token = m.group(1)
        n = int(token) if token.isascii() and token.isdigit() else _geez_num_string_to_int(token)
        if not n or n < 1 or n > 20:
            return m.group(0)
        geez = _int_to_geez_numeral(n)
        return (
            f'<span class="mezmur-repeat">'
            f'<sup class="mezmur-repeat-geez" aria-label="×{n}">{geez}</sup>'
            f'</span>'
        )
    return _MEZMUR_REPEAT_RE.sub(_replace_repeat, text)


def _mezmur_plain_line(line: str) -> str:
    text = re.sub(r"<[^>]+>", "", line)
    return html_lib.unescape(text).strip(" \t‘’\"'")


def _mezmur_is_credit_line(plain: str) -> bool:
    if not plain or len(plain) > 70:
        return False
    if "ያዘጋጀ" in plain and "ዘማሪ" not in plain:
        return False
    return bool(_MEZMUR_CREDIT_RE.search(plain))


def _mezmur_credit_name(plain: str) -> str:
    text = re.sub(r"^(ግጥም እና ዜማ|ግጥም|ዜማ)\s*", "", plain).strip()
    text = re.sub(r"^ዲ\.?\s*ን\s+", "ዲ.ን ", text)
    text = re.sub(r"^ዘማሪት?\s+", "", text).strip()
    return text


def _mezmur_extract_artist(html: str) -> tuple[str, str]:
    """Move lyric credit lines (ዘማሪ / ዜማ) into the artist field used by existing mezmurs."""
    spans = list(re.finditer(r"<span>(.*?)</span>", html, flags=re.S))
    if not spans:
        return "", html
    credit_idxs: list[int] = []
    names: list[str] = []
    for i in range(len(spans) - 1, -1, -1):
        plain = _mezmur_plain_line(spans[i].group(1))
        if _mezmur_is_credit_line(plain):
            credit_idxs.append(i)
            name = _mezmur_credit_name(plain)
            if name:
                names.append(name)
            continue
        if credit_idxs and re.fullmatch(r"[=\-./_…\s]+", plain or ""):
            credit_idxs.append(i)
            continue
        if credit_idxs:
            break
        if i < len(spans) - 3:
            break
    if not names:
        return "", html
    drop = set(credit_idxs)
    parts: list[str] = []
    last = 0
    for i, match in enumerate(spans):
        if i not in drop:
            continue
        parts.append(html[last:match.start()])
        last = match.end()
        # drop a leftover <br> sitting next to the removed span
        if last + 4 <= len(html) and html[last:last + 4].lower() == "<br>":
            last += 4
        elif parts and parts[-1].lower().endswith("<br>"):
            parts[-1] = parts[-1][:-4]
        elif parts and parts[-1].lower().endswith("<br>\n"):
            parts[-1] = parts[-1][:-5]
    parts.append(html[last:])
    artist = "፣ ".join(reversed(names))
    return artist, "".join(parts)


_MEZMUR_TIRGUM_RE = re.compile(
    r"^(?:\(\s*)?ትርጉም(?:\s*\(\s*Tirgum\s*\))?\s*[:፡፥፣፤]?\s*-?\s*(.*)$",
    re.I,
)
_MEZMUR_TIRGUM_INLINE_RE = re.compile(
    r"(ትርጉም(?:\s*\(\s*Tirgum\s*\))?\s*[:፡፥፣፤]?\s*-?\s*)",
    re.I,
)
_MEZMUR_TIRGUM_PREFIX_RE = re.compile(
    r"^(?:\(\s*)?ትርጉም(?:\s*\(\s*Tirgum\s*\))?\s*[:፡፥፣፤]?\s*-?\s*",
    re.I,
)


def _mezmur_meaning_block(lines: list[str]) -> str:
    """Render tirgum lines in the /geez meaning style: ትርጉም ፡ - then the gloss."""
    cleaned = [ln.strip() for ln in lines if ln and ln.strip()]
    if not cleaned:
        return ""
    first = cleaned[0]
    rest = cleaned[1:]
    parts = [
        '<div class="mezmur-meaning">',
        f'<span class="line"><span class="mezmur-tirgum-label">ትርጉም ፡ -</span> {first}</span>',
    ]
    for line in rest:
        parts.append(f'<span class="line">{line}</span>')
    parts.append("</div>")
    return "\n".join(parts)


def _mezmur_style_tirgum_poem(inner: str) -> str:
    spans = list(re.finditer(r"<span>(.*?)</span>", inner, flags=re.S))
    if not spans:
        return inner
    split_at = None
    meaning: list[str] = []
    lyrics_html = inner
    for i, match in enumerate(spans):
        raw = match.group(1)
        plain = _mezmur_plain_line(raw)
        headed = _MEZMUR_TIRGUM_RE.match(plain)
        if headed:
            rest = _MEZMUR_TIRGUM_PREFIX_RE.sub("", raw, count=1).strip()
            if rest:
                meaning.append(rest)
            meaning.extend(m.group(1).strip() for m in spans[i + 1 :] if m.group(1).strip())
            lyrics_html = inner[: match.start()]
            split_at = i
            break
        inline = _MEZMUR_TIRGUM_INLINE_RE.search(raw)
        if inline and inline.start() > 0:
            before = raw[: inline.start()].rstrip()
            after = raw[inline.end() :].strip()
            lyrics_html = inner[: match.start()] + (f"<span>{before}</span>" if before else "")
            if after:
                meaning.append(after)
            meaning.extend(m.group(1).strip() for m in spans[i + 1 :] if m.group(1).strip())
            split_at = i
            break
    if split_at is None:
        return inner
    lyrics_html = re.sub(r"(?:<br\s*/?>|\s)+$", "", lyrics_html, flags=re.I)
    meaning_html = _mezmur_meaning_block(meaning)
    if lyrics_html.strip() and meaning_html:
        return f"{lyrics_html}\n{meaning_html}"
    return lyrics_html.strip() or meaning_html


def _mezmur_style_tirgum(html: str) -> str:
    """Style ትርጉም like /geez meaning: smaller secondary type after the Ge'ez lines."""
    def repl(match: re.Match) -> str:
        rebuilt = _mezmur_style_tirgum_poem(match.group(1))
        if not rebuilt.strip():
            return ""
        if rebuilt.lstrip().startswith('<div class="mezmur-meaning">'):
            return rebuilt
        return f'<div class="poem spaced">\n{rebuilt}\n</div>'

    return re.sub(
        r'<div class="poem(?:\s+spaced)?">\s*(.*?)\s*</div>',
        repl,
        html,
        flags=re.S,
    )


# Geez ↔ mezmur also-read. Geez frontmatter `also_mezmur` is the usual way to
# add a pair. Mezmur files are rewritten by fetch_awdemehret, so durable
# defaults live here. `also_mezmur: none` / `also_geez: none` suppresses auto.
_GEEZ_MEZMUR_PAIRS = (
    ("twedso", "awde-339"),
    ("wereb-zemegabit-beleni-meharkuke", "awde-1077"),
    ("sebhat-leab-leahaze-kuelu-alem", "awde-1110"),
    ("emgeboke-wuhze", "awde-68"),
)
_ETHIOPIC_PUNCT_RE = re.compile(r"[፡፣፤፥፦፧፠፨።.,;:!?'\"()\[\]/\\|_–—\-…·•]+")
_ETHIOPIC_REPEAT_RE = re.compile(r"[/／]\s*[0-9፩-፼]+\s*[/／]?|\(\s*[0-9፩-፼]+\s*\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_SKIP_INCIPITS = (
    "እስመ ለዓለም ምሕረቱ",
    "ሃሌ ሉያ",
    "ቅዱስ ቅዱስ",
)
_geez_mezmur_also_cache: dict[str, dict[str, list[tuple[str, str]]]] | None = None


def _frontmatter_also_slugs(meta: dict, key: str) -> list[str] | None:
    """Slugs from also_geez / also_mezmur, or None if the key is unset."""
    if key not in meta:
        return None
    raw = meta[key]
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    text = str(raw).strip()
    if text.lower() in ("", "none", "false"):
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def _ethiopic_incipit(text: str) -> str:
    """First lyric line, stripped of HTML, repeats, and punctuation."""
    text = _HTML_TAG_RE.sub(" ", text or "")
    text = _ETHIOPIC_REPEAT_RE.sub(" ", text)
    for line in text.splitlines():
        cleaned = _WS_RE.sub(" ", _ETHIOPIC_PUNCT_RE.sub(" ", line)).strip()
        if cleaned:
            return cleaned
    return _WS_RE.sub(" ", _ETHIOPIC_PUNCT_RE.sub(" ", text)).strip()


def _incipit_is_common(incipit: str) -> bool:
    if len(incipit) < 16:
        return True
    return any(incipit == skip or incipit.startswith(skip + " ") for skip in _SKIP_INCIPITS)


def _geez_mezmur_also_maps() -> dict[str, dict[str, list[tuple[str, str]]]]:
    """Resolve geez_slug -> [(href, label)] and mezmur_slug -> [(href, label)]."""
    global _geez_mezmur_also_cache
    if _geez_mezmur_also_cache is not None:
        return _geez_mezmur_also_cache

    geez_dir = CONTENT / "geez"
    mezmur_dir = CONTENT / "mezmur"
    geez_items: dict[str, dict] = {}
    mezmur_items: dict[str, dict] = {}

    if geez_dir.exists():
        for md_file in geez_dir.glob("*.md"):
            meta, body = parse_frontmatter(md_file.read_text(encoding="utf-8"))
            parsed = parse_geez_content(body)
            slug = md_file.stem
            geez_items[slug] = {
                "title": meta.get("title", slug),
                "incipit": _ethiopic_incipit(parsed.get("geez", "")),
                "also": _frontmatter_also_slugs(meta, "also_mezmur"),
            }

    if mezmur_dir.exists():
        for md_file in mezmur_dir.glob("*.md"):
            meta, body = parse_frontmatter(md_file.read_text(encoding="utf-8"))
            slug = md_file.stem
            mezmur_items[slug] = {
                "title": meta.get("title", slug),
                "incipit": _ethiopic_incipit(body),
                "also": _frontmatter_also_slugs(meta, "also_geez"),
            }

    geez_to: dict[str, list[str]] = {slug: [] for slug in geez_items}
    mezmur_to: dict[str, list[str]] = {slug: [] for slug in mezmur_items}

    def add_pair(geez_slug: str, mezmur_slug: str) -> None:
        if geez_slug not in geez_items or mezmur_slug not in mezmur_items:
            return
        if mezmur_slug not in geez_to[geez_slug]:
            geez_to[geez_slug].append(mezmur_slug)
        if geez_slug not in mezmur_to[mezmur_slug]:
            mezmur_to[mezmur_slug].append(geez_slug)

    for geez_slug, mezmur_slug in _GEEZ_MEZMUR_PAIRS:
        add_pair(geez_slug, mezmur_slug)

    for geez_slug, item in geez_items.items():
        if item["also"] is None:
            continue
        for targets in mezmur_to.values():
            if geez_slug in targets:
                targets.remove(geez_slug)
        geez_to[geez_slug] = []
        for mezmur_slug in item["also"]:
            add_pair(geez_slug, mezmur_slug)

    for mezmur_slug, item in mezmur_items.items():
        if item["also"] is None:
            continue
        for targets in geez_to.values():
            if mezmur_slug in targets:
                targets.remove(mezmur_slug)
        mezmur_to[mezmur_slug] = []
        for geez_slug in item["also"]:
            add_pair(geez_slug, mezmur_slug)

    geez_by_incipit: dict[str, list[str]] = {}
    mezmur_by_incipit: dict[str, list[str]] = {}
    for slug, item in geez_items.items():
        key = item["incipit"]
        if not _incipit_is_common(key):
            geez_by_incipit.setdefault(key, []).append(slug)
    for slug, item in mezmur_items.items():
        key = item["incipit"]
        if not _incipit_is_common(key):
            mezmur_by_incipit.setdefault(key, []).append(slug)

    for incipit, geez_slugs in geez_by_incipit.items():
        mezmur_slugs = mezmur_by_incipit.get(incipit, [])
        if len(geez_slugs) == 1 and len(mezmur_slugs) == 1:
            geez_slug, mezmur_slug = geez_slugs[0], mezmur_slugs[0]
            if geez_items[geez_slug]["also"] is None and mezmur_items[mezmur_slug]["also"] is None:
                add_pair(geez_slug, mezmur_slug)

    public_mezmur = _mezmur_public_slugs()
    canonical_mezmur = _mezmur_canonical_stems()
    geez_nav = {
        slug: [
            (
                public_path(
                    f"/mezmur/{public_mezmur.get(canonical_mezmur.get(other, other), other)}"
                ),
                str(mezmur_items[canonical_mezmur.get(other, other)]["title"])
                if canonical_mezmur.get(other, other) in mezmur_items
                else str(mezmur_items[other]["title"]),
            )
            for other in others
        ]
        for slug, others in geez_to.items()
    }
    mezmur_nav = {
        slug: [
            (public_path(f"/geez/{other}"), str(geez_items[other]["title"]))
            for other in others
        ]
        for slug, others in mezmur_to.items()
    }
    _geez_mezmur_also_cache = {"geez": geez_nav, "mezmur": mezmur_nav}
    return _geez_mezmur_also_cache


def _also_nav_for(section: str, slug: str) -> str:
    pairs = _geez_mezmur_also_maps().get(section, {}).get(slug, [])
    return "".join(
        _also_read_nav(href, label, after="እዚህም ይገኛል")
        for href, label in pairs
    )


def build_mezmur():
    """Build all mezmur (Orthodox Tewahedo hymn lyrics) pages."""
    mezmur_dir = CONTENT / "mezmur"
    if not mezmur_dir.exists():
        return []

    works = []
    folded = 0
    template = read_template("mezmur.html")
    output_base = OUTPUT / "mezmur"
    output_base.mkdir(exist_ok=True)

    for md_file in sorted(mezmur_dir.glob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)

        file_slug = md_file.stem
        title = meta.get("title", file_slug.replace("-", " ").title())
        if _mezmur_is_english(str(title), body):
            continue
        slug = _mezmur_public_slugs().get(file_slug, file_slug)
        canon_stem = _mezmur_canonical_stems().get(file_slug, file_slug)
        if canon_stem != file_slug:
            dest_slug = _mezmur_public_slugs().get(canon_stem, canon_stem)
            dest_url = public_path(f"/mezmur/{dest_slug}")
            _mezmur_write_slug_redirects(
                output_base, file_slug, slug, str(title), dest_url,
            )
            folded += 1
            continue
        url = public_path(f"/mezmur/{slug}")

        for old, new in _MEZMUR_LYRIC_FIXES:
            body = body.replace(old, new)
        content_html = render_markdown(body)
        content_html = _mezmur_repeat_to_geez(content_html)
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("መዝሙር", canonical_url("/mezmur")),
            (title, canonical),
        )

        image_top = meta.get("image_top", "").strip() if isinstance(meta.get("image_top", ""), str) else ""
        image_bottom = meta.get("image_bottom", "").strip() if isinstance(meta.get("image_bottom", ""), str) else ""
        image_top_section = ""
        image_bottom_section = ""
        if image_top:
            alt = html_lib.escape(f"{title} - መዝሙር", quote=True)
            image_top_section = f'<figure class="mezmur-image"><img src="{image_top}" alt="{alt}" loading="lazy" decoding="async" /></figure>'
        if image_bottom:
            alt = html_lib.escape(f"{title} - መዝሙር", quote=True)
            image_bottom_section = f'<figure class="mezmur-image-bottom"><img src="{image_bottom}" alt="{alt}" loading="lazy" decoding="async" /></figure>'

        artist = meta.get("artist", "").strip() if isinstance(meta.get("artist", ""), str) else ""
        if not artist:
            extracted, content_html = _mezmur_extract_artist(content_html)
            artist = extracted
        content_html = _mezmur_style_tirgum(content_html)
        artist_section = ""
        if artist:
            artist_section = f'<div class="mezmur-artist"><span class="mezmur-artist-label">ዘማሪ</span> {html_lib.escape(artist)}</div>'

        category = ""
        if isinstance(meta.get("category"), str):
            category = meta.get("category", "").strip()
        if _mezmur_is_junk_category(category):
            category = ""
        if not category and not file_slug.startswith("awde-"):
            category = "የሰሙነ ሕማማት"

        description = _resolve_description(
            str(meta.get("description") or ""), str(title), body, "mezmur",
        )
        og_description = _resolve_description(
            str(meta.get("og_description") or meta.get("description") or ""),
            str(title), body, "mezmur",
        )
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title, " - መዝሙር | Esubalew Chekol"),
            description=description,
            keywords=_mezmur_clean_keywords(str(meta.get("keywords", ""))),
            og_title=meta.get("og_title", meta.get("title", "")),
            og_description=og_description,
            og_image=f"{CANONICAL_SITE_URL}/assets/og-mezmur-{file_slug}.png",
            og_image_alt=meta.get("og_image_alt", f"{title} - መዝሙር | Esubalew Chekol"),
            canonical_url=canonical,
            content=content_html,
            image_top_section=image_top_section,
            image_bottom_section=image_bottom_section,
            artist_section=artist_section,
            source_section="",
            also_nav=_also_nav_for("mezmur", file_slug),
            breadcrumb_json=breadcrumb,
        )

        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")
        if file_slug.startswith("awde-") and file_slug != slug:
            old_dir = output_base / file_slug
            old_dir.mkdir(exist_ok=True)
            (old_dir / "index.html").write_text(
                _mezmur_redirect_html(str(title), url),
                encoding="utf-8",
            )

        works.append({
            "title": title,
            "url": url,
            "slug": slug,
            "type": "mezmur",
            "category": category,
        })

    for slug, dest_slug, title in _MEZMUR_EXTRA_REDIRECTS:
        dest_url = public_path(f"/mezmur/{dest_slug}")
        dest_dir = output_base / slug
        dest_dir.mkdir(exist_ok=True)
        (dest_dir / "index.html").write_text(
            _mezmur_redirect_html(title, dest_url), encoding="utf-8",
        )

    if folded:
        print(f"✓ Folded {folded} mezmur fragments into fuller pages")
    if works:
        print(f"✓ Built {len(works)} mezmur pages")
    return works


def parse_geez_content(content: str) -> dict:
    """Parse Ge'ez content sections (geez:, meaning:, reference:, ማስታወሻ:)."""
    result = {"geez": "", "meaning": "", "reference": "", "memorial": ""}
    current_section = None
    
    for line in content.split("\n"):
        line_stripped = line.strip()
        if line_stripped.startswith("geez:"):
            current_section = "geez"
            after = line_stripped[5:].strip()
            if after:
                result["geez"] = after
        elif line_stripped.startswith("meaning:"):
            current_section = "meaning"
            after = line_stripped[8:].strip()
            if after:
                result["meaning"] = after
        elif line_stripped.startswith("reference:"):
            current_section = "reference"
            after = line_stripped[10:].strip()
            if after:
                result["reference"] = after
        elif line_stripped.startswith("ማስታወሻ:"):
            current_section = "memorial"
            after = line_stripped[7:].strip()
            if after:
                result["memorial"] = after
        elif current_section and line_stripped:
            if result[current_section]:
                result[current_section] += "\n" + line_stripped
            else:
                result[current_section] = line_stripped
    
    return result


_GEZ_NUM_1_9 = {0x1369 + i: i + 1 for i in range(9)}
_GEZ_NUM_10_90 = {0x1372 + i: (i + 1) * 10 for i in range(9)}
_GEZ_NUM_100 = {0x137B: 100}
_GEZ_NUM_10000 = {0x137C: 10000}
_GEZ_NUM_MAP = {**_GEZ_NUM_1_9, **_GEZ_NUM_10_90, **_GEZ_NUM_100, **_GEZ_NUM_10000}


def _int_to_geez_numeral(n: int) -> str:
    """Convert a small integer (1-100) to Ge'ez numeral string (e.g. 2 → ፪, 12 → ፲፪)."""
    if n <= 0 or n > 100:
        return str(n)
    inv_1_9 = {v: chr(k) for k, v in _GEZ_NUM_1_9.items()}
    inv_10_90 = {v: chr(k) for k, v in _GEZ_NUM_10_90.items()}
    if n == 100:
        return chr(0x137B)
    tens, ones = divmod(n, 10)
    result = ""
    if tens:
        result += inv_10_90.get(tens * 10, "")
    if ones:
        result += inv_1_9.get(ones, "")
    return result


def _geez_num_string_to_int(s: str) -> int | None:
    """Parse a string of Ge'ez numerals to an integer (e.g. ፷፯ → 67)."""
    if not s:
        return None
    total = 0
    current = 0
    for c in s:
        v = _GEZ_NUM_MAP.get(ord(c))
        if v is None:
            return None
        if v >= 100:
            current = (current or 1) * v
            if v == 10000:
                total += current
                current = 0
        else:
            current += v
    return total + current if current is not None else total


def _misbak_source_with_western_superscript(source_text: str) -> str:
    """Wrap Ge'ez numeral runs with Western (Arabic) equivalent as superscript for readability."""
    if not source_text:
        return ""
    result = []
    i = 0
    while i < len(source_text):
        c = source_text[i]
        if ord(c) in _GEZ_NUM_MAP:
            run = []
            while i < len(source_text) and ord(source_text[i]) in _GEZ_NUM_MAP:
                run.append(source_text[i])
                i += 1
            geez_run = "".join(run)
            western = _geez_num_string_to_int(geez_run)
            if western is not None:
                result.append(
                    f'<span class="misbak-num-wrap">'
                    f'<sup class="misbak-western-num" aria-label="{western}">{western}</sup>'
                    f'{html_lib.escape(geez_run)}</span>'
                )
            else:
                result.append(html_lib.escape(geez_run))
            continue
        result.append(html_lib.escape(c))
        i += 1
    return "".join(result)


def parse_misbak_content(content: str) -> dict:
    """Parse Misbak content sections (source:, geez:, meaning:)."""
    result = {"source": "", "geez": "", "meaning": ""}
    current_section = None
    for line in content.split("\n"):
        line_stripped = line.strip()
        if line_stripped.startswith("source:"):
            current_section = "source"
            after = line_stripped[7:].strip()
            if after:
                result["source"] = after
        elif line_stripped.startswith("geez:"):
            current_section = "geez"
            after = line_stripped[5:].strip()
            if after:
                result["geez"] = after
        elif line_stripped.startswith("meaning:"):
            current_section = "meaning"
            after = line_stripped[8:].strip()
            if after:
                result["meaning"] = after
        elif current_section and line_stripped:
            if result[current_section]:
                result[current_section] += "\n" + line_stripped
            else:
                result[current_section] = line_stripped
    return result


def build_misbak():
    """Build all Misbak (ምስባክ) pages from mytewahdo-style list."""
    misbak_dir = CONTENT / "misbak"
    if not misbak_dir.exists():
        return []
    template = read_template("misbak.html")
    output_base = OUTPUT / "misbak"
    output_base.mkdir(exist_ok=True)
    works = []

    md_files = sorted(misbak_dir.glob("*.md"))
    for md_file in md_files:
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        misbak_content = parse_misbak_content(body)
        
        slug = meta.get("slug")
        if not slug:
            stem = md_file.stem
            if stem and stem[0].isdigit():
                parts = stem.split("-", 1)
                slug = parts[1] if len(parts) > 1 else stem
            else:
                slug = stem
        url = public_path(f"/misbak/{slug}")
        geez_text_html = ""
        for line in misbak_content["geez"].split("\n"):
            if line.strip():
                geez_text_html += f'<span class="line">{line.strip()}</span>\n'
        meaning_html = ""
        if misbak_content["meaning"]:
            meaning_lines = "".join(
                f'<span class="line">{line.strip()}</span>\n'
                for line in misbak_content["meaning"].split("\n") if line.strip()
            )
            meaning_html = f'<div class="misbak-separator"></div><p class="misbak-tirgum">ትርጉም</p><div class="misbak-meaning">{meaning_lines}</div>'
        source_html = f'<p class="misbak-source">{_misbak_source_with_western_superscript(misbak_content["source"])}</p>' if misbak_content["source"] else ""
        title = meta.get("title", slug.replace("-", " ").title())
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("ምስባክ", canonical_url("/misbak")),
            (title, canonical),
        )
        misbak_body = "\n".join(
            part for part in (misbak_content["geez"], misbak_content["meaning"]) if part
        )
        description = _resolve_description(
            str(meta.get("description") or ""), str(title), misbak_body, "misbak",
        )
        og_description = _resolve_description(
            str(meta.get("og:description") or meta.get("description") or ""),
            str(title), misbak_body, "misbak",
        )
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title, " - ምስባክ | Esubalew Chekol"),
            title_transliterated=meta.get("title_transliterated", ""),
            description=description,
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og:title", meta.get("title", "")),
            og_description=og_description,
            og_image=f"{CANONICAL_SITE_URL}{meta.get('og:image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og:image:alt", f"{title} - ምስባክ | Esubalew Chekol"),
            canonical_url=canonical,
            source_section=source_html,
            geez_text=geez_text_html,
            meaning_section=meaning_html,
            breadcrumb_json=breadcrumb,
        )
        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")
        works.append({
            "title": title,
            "title_transliterated": meta.get("title_transliterated", ""),
            "url": url,
            "slug": slug,
            "type": "misbak",
        })
    if works:
        print(f"✓ Built {len(works)} Misbak pages")
    return works


def parse_himamat_content(raw: str) -> str:
    """Clean Himamat body: strip footer, remove page numbers, append closing lines."""
    raw = raw.replace("https://www.mytewahdo.org", "").replace("http://www.mytewahdo.org", "")
    footer_marker = "ይህ የዕለተ ዓርብ የስቅለት"
    if footer_marker in raw:
        raw = raw.split(footer_marker)[0]
    raw = raw.rstrip()
    closing = "\n\nንሴብሖ ንሴብሖ  ለእግዚያብሔር \nስቡሓ ዘተሰቡሐ ስቡሓ ዘተሰቡሐ  ። "
    raw = raw + closing
    lines = raw.split("\n")
    out = []
    for line in lines:
        line = line.replace("\x0c", "").replace("\r", "")
        if re.match(r"^[\s\d]+$", line):
            continue
        line = re.sub(r"\s+\d+$", "", line)
        out.append(line)
    return "\n".join(out)


def _ethiopic_char(c: str) -> bool:
    """True if c is in the Ethiopic (Ge'ez/Amharic) Unicode blocks."""
    o = ord(c)
    return (0x1200 <= o <= 0x137F) or (0x1380 <= o <= 0x1399) or (0x2D80 <= o <= 0x2DDF)


def _mostly_latin(line: str) -> bool:
    """True if the line is mostly Latin script (e.g. English)."""
    letters = [c for c in line if c.isalpha()]
    if not letters:
        return False
    latin = sum(1 for c in letters if ord(c) < 0x0300 and c.isascii())
    return latin / len(letters) >= 0.5


def _section_header_kind(line: str) -> str | None:
    """If line looks like a section header, return 'geez'|'amharic'|'english'; else None."""
    s = line.strip()
    if not s:
        return None
    lower = s.lower()
    
    if re.match(r"^english\s*[:.]?\s*$", lower) or s.startswith("እንግሊዝኛ") or re.match(r"^english\s*[:.]", lower):
        return "english"
    if re.match(r"^amharic\s*[:.]?\s*$", lower) or s.startswith("አማርኛ") or re.match(r"^amharic\s*[:.]", lower):
        return "amharic"
    if re.match(r"^(geez|ge'ez)\s*[:.]?\s*$", lower) or s.startswith("ግዕዝ") or re.match(r"^(geez|ge'ez)\s*[:.]", lower):
        return "geez"
    if lower.startswith("english") or lower.startswith("amharic") or lower.startswith("geez") or lower.startswith("ge'ez"):
        return "english" if "english" in lower[:10] else "amharic" if "amharic" in lower[:10] else "geez"
    return None


def _is_role_label(line: str) -> str | None:
    """If line is a liturgy role label, return slug for that role; else None."""
    s = line.strip()
    if re.match(r"^ካህን\s*\(Priest\)\s*$", s):
        return "priest"
    if re.match(r"^ካህን\s*/\s*[Pp]riest\s*/?\s*$", s) or re.match(r"^ካህን\s+/\s*[Pp]riest", s):
        return "priest"
    if re.match(r"^ንፍቅ\s+ካህን\s*\(Ass'?t Priest\)\s*$", s) or re.match(r"^ንፍቅ\s+ካህን\s*\(Assistant priest\)\s*$", s, re.I):
        return "priest"
    if re.match(r"^ካህን\s+ንፍቅ\s*\(Assistant priest\)\s*$", s, re.I):
        return "priest"
    if re.match(r"^ሕዝብ\s*\(People\)\s*$", s):
        return "people"
    if re.match(r"^ዲይቆን\s*\(Deacon\)\s*$", s) or re.match(r"^ዲያቆን\s*\(Deacon\)\s*$", s):
        return "deacon"
    return None


def clean_kidase_raw(raw: str) -> str:
    """Strip intro, sources/footer block, URLs, page numbers. Keep liturgy body."""
    raw = raw.replace("\x0c", "").replace("\r", "")
    lines = raw.split("\n")
    start_i = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("በስመ አብ") or stripped.startswith("አንድ አምላክ በሆነ"):
            start_i = i
            break
        if stripped.startswith("In the Name of the Father") or stripped.startswith("In the name of the Father"):
            start_i = i
            break
    lines = lines[start_i:]
    resume_markers = ("ኑ እንቅረብ", "ሥጋውን እንብላ", "ይህ ቁርባን ክቡር")
    out = []
    skip_block = False
    for line in lines:
        s = line.strip()
        if "ምንጭና ዋቢ" in s:
            skip_block = True
            continue
        if skip_block:
            if any(m in s for m in resume_markers):
                skip_block = False
            else:
                continue
        if re.match(r"^https?://[\w.]*mytewahdo\.org\s*$", s) or s in ("https://www.mytewahdo.org", "http://www.mytewahdo.org"):
            continue
        if "ፋይሎች" in s and "Facebook" in s:
            continue
        if "ምስጋና ዘወትር ለእግዚአብሔር ይሁን።" in s and len(s) < 50:
            continue
        if re.match(r"^(English|Amharic|Geez|Ge'ez)\s*$", s, re.I):
            continue
        if re.match(r"^\d+$", s):
            continue
        if re.match(r"^[•]\s*መጽሐፈ", s) or re.match(r"^[•]\s*ethiopianorthodox", s, re.I) or re.match(r"^[•]\s*google translate", s, re.I) or "በምስካየ ኅዙናን መድኃኔዓለም" in s:
            continue
        if s in ("ጌታሁን ተሾመ", "ኃይለ ገብርኤል") or re.match(r"^Columbus,?\s*OHIO", s, re.I):
            continue
        if "@gmail.com" in s and len(s) < 60:
            continue
        if re.match(r"^\(\d{3}\)\d{3}-\d{4}\s*$", s):
            continue
        line = re.sub(r"\s+\d+$", "", line)
        if re.match(r"^[\s\d]+$", line):
            continue
        out.append(line)
    text = "\n".join(out)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


def parse_kidase_content(raw: str) -> str:
    """Clean and split by role (Priest/People/Deacon) only. No language labeling or categorization."""
    text = clean_kidase_raw(raw)
    if not text:
        return ""
    lines = text.split("\n")
    role_labels = {"priest": "ካህን / Priest", "people": "ሕዝብ / People", "deacon": "ዲያቆን / Deacon"}
    sections = []
    current_role = None
    current_lines = []
    for line in lines:
        role = _is_role_label(line)
        if role is not None:
            if current_lines:
                label = role_labels.get(current_role, "") if current_role else ""
                sections.append((current_role or "opening", label, current_lines))
                current_lines = []
            current_role = role
            continue
        if current_role is None:
            current_role = "opening"
        current_lines.append(line)
    if current_lines:
        label = role_labels.get(current_role, "") if current_role and current_role != "opening" else ""
        sections.append((current_role or "opening", label, current_lines))
    if not sections:
        return _kidase_section_html("opening", "", text)
    out = []
    for role, role_label, section_lines in sections:
        block = "\n".join(section_lines).strip()
        if not block:
            continue
        out.append(_kidase_section_html(role, role_label, block))
    return "\n".join(out)


_STANZA_BREAK_RE = re.compile(r"(?m)^(?:---+|፨)\s*$")


def _kidase_section_html(role: str, role_label: str, block: str) -> str:
    """One card. --- / ፨ become in-box stanza dividers, not separate cards."""
    parts = [part.strip() for part in _STANZA_BREAK_RE.split(block) if part.strip()]
    if not parts:
        return ""
    role_label_html = f'<span class="kidase-section-label">{html_lib.escape(role_label)}</span>' if role_label else ""
    inner = []
    for i, part in enumerate(parts):
        if i:
            inner.append(
                '<div class="liturgy-stanza-break" aria-hidden="true"><span>፨</span></div>'
            )
        inner.append(f'<div class="kidase-section-text">{html_lib.escape(part)}</div>')
    return (
        f'<section class="kidase-section kidase-role" data-role="{html_lib.escape(role)}">'
        f"{role_label_html}{''.join(inner)}</section>"
    )


def build_himamat():
    """Build single Himamat (ህማማት) page – ዕለተ ዐርብ ስቅለት (Friday Siklet before Ethiopian Easter)."""
    body_file = CONTENT / "himamat" / "body.txt"
    if not body_file.exists():
        return False
    template = read_template("himamat.html")
    output_dir = OUTPUT / "himamat"
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_text = body_file.read_text(encoding="utf-8")
    body_text = parse_himamat_content(raw_text)
    title = "ህማማት"
    subtitle = "ዕለተ ዐርብ ስቅለት – በኢትዮጵያ ኦርቶዶክስ ተዋህዶ ቤተ ክርስቲያን በእሑድ ከመዓልት በፊት በዓለ ስቅለት የሚከበር"
    url = "/himamat"
    canonical = canonical_url(url)
    breadcrumb = _writing_crumbs(
        ("ህማማት", canonical),
    )
    html = render_template(
        template,
        title=title,
        title_tag=f"{title} - ዕለተ ዐርብ ስቅለት | Esubalew Chekol",
        subtitle=subtitle,
        description="ህማማት – ዕለተ ዐርብ ስቅለት (Friday Siklet) liturgy in Ge'ez and Amharic, Ethiopian Orthodox Tewahedo Church.",
        keywords="ህማማት, ዕለተ ዐርብ ስቅለት, Siklet, Ethiopian Easter, Ehud, EOTC, liturgy",
        og_title=f"{title} - ዕለተ ዐርብ ስቅለት",
        og_description=subtitle,
        og_image=f"{CANONICAL_SITE_URL}/assets/og-himamat.png",
        canonical_url=canonical,
        body_text=body_text,
        breadcrumb_json=breadcrumb,
        also_nav=_also_read_nav("/metsehaf/sirate-tselot-wesigdet-zesemone-himamat/", "ሰሙነ ሕማማት"),
        also_nav_end=_also_read_nav("/metsehaf/sirate-tselot-wesigdet-zesemone-himamat/", "ሰሙነ ሕማማት", extra_class="metsehaf-also-end"),
    )
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built Himamat page")
    return True


KIDASE_PDF_URLS = {
    "ቅዳሴ ሐዋርያት": "https://mytewahdo.org/wp-content/uploads/2025/06/1-1.pdf",
    "ቅዳሴ እግዚእ": "https://mytewahdo.org/wp-content/uploads/2025/06/7.pdf",
    "ዮሐንስ ወልደ ነጐድጓድ": "https://mytewahdo.org/wp-content/uploads/2025/06/15-2.pdf",
    "ቅዳሴ ማርያም": "https://mytewahdo.org/wp-content/uploads/2025/06/2-1.pdf",
    "ቅዳሴ ሠለስቱ ምዕት": "https://mytewahdo.org/wp-content/uploads/2025/06/8-1.pdf",
    "ቅዳሴ አትናቴዎስ": "https://mytewahdo.org/wp-content/uploads/2025/06/5.pdf",
    "ቅዳሴ ባስልዮስ": "https://mytewahdo.org/wp-content/uploads/2025/06/4.pdf",
    "ቅዳሴ ጎርጎርዮስ የሆሣዕና": "https://mytewahdo.org/wp-content/uploads/2025/04/13.pdf",
    "ቅዳሴ ኤጲፋንዮስ": "https://mytewahdo.org/wp-content/uploads/2025/06/6.pdf",
    "ቅዳሴ ዮሐንስ አፈወርቅ": "https://mytewahdo.org/wp-content/uploads/2025/06/10-1.pdf",
    "ቅዳሴ ቄርሎስ": "https://mytewahdo.org/wp-content/uploads/2025/06/3.pdf",
    "ቅዳሴ ያዕቆብ ዘሥሩግ": "https://mytewahdo.org/wp-content/uploads/2025/06/9-1.pdf",
    "ቅዳሴ ዲዮስቆሮስ": "https://mytewahdo.org/wp-content/uploads/2025/06/12.pdf",
    "ቅዳሴ ዲዮስቆሮስ የትንሣኤ ወቅት": "https://mytewahdo.org/wp-content/uploads/2025/06/e18985e18bb3e188b4-e18bb2e18baee188b5e18986e188aee188b5-e18ba8e189b5e18a95e188a3e18aa4-e18b88e18985e189b5.pdf",
    "ቅዳሴ ጎርጎርዮስ ካልዕ": "https://mytewahdo.org/wp-content/uploads/2025/06/14.pdf",
}


def build_kidase():
    """Build Kidase (ቅዳሴ) list page and one page per liturgy (parsed text or PDF link). Source: mytewahdo.org."""
    kidase_dir = CONTENT / "kidase"
    list_file = kidase_dir / "list.json"
    if not list_file.exists():
        return []
    items = json.loads(list_file.read_text(encoding="utf-8"))
    if not items:
        return []
    output_base = OUTPUT / "kidase"
    output_base.mkdir(parents=True, exist_ok=True)
    template_index = read_template("kidase-index.html")
    template_item = read_template("kidase-item.html")
    list_html = '<ul class="kidase-list">\n'
    for item in items:
        title = item["title"]
        slug = item["slug"]
        url = public_path(f"/kidase/{slug}")
        list_html += f'  <li><a href="{url}">{title}</a></li>\n'
    list_html += "</ul>\n"
    list_html += f'<p class="kidase-count">{len(items)} ቅዳሴዎች</p>'
    kidase_breadcrumb = _writing_crumbs(
        ("ቅዳሴ", canonical_url("/kidase")),
    )
    html_index = render_template(
        template_index,
        title_tag="ቅዳሴ | Kidase | Esubalew Chekol",
        title_ethiopic="ቅዳሴ",
        subtitle="ሥርዓተ ቅዳሴና ፍሬ ቅዳሴዎች በአንድ ላይ። Ge'ez liturgy anaphoras.",
        description="Ethiopian Orthodox Tewahedo Kidase – liturgy anaphoras (ቅዳሴ) in Ge'ez from mytewahdo.org.",
        keywords="ቅዳሴ, Kidase, liturgy, Ethiopian Orthodox, Ge'ez, mytewahdo",
        og_title="ቅዳሴ | Kidase | Esubalew Chekol",
        og_description="ሥርዓተ ቅዳሴና ፍሬ ቅዳሴዎች።",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-kidase.png",
        canonical_url=canonical_url("/kidase"),
        breadcrumb_json=kidase_breadcrumb,
        content=list_html,
    )
    (output_base / "index.html").write_text(html_index, encoding="utf-8")
    pages = []
    for item in items:
        title = item["title"]
        slug = item["slug"]
        body_file = kidase_dir / f"{slug}.txt"
        pdf_url = KIDASE_PDF_URLS.get(title, "")
        pdf_link = f'<a href="{html_lib.escape(pdf_url)}" target="_blank" rel="noopener">PDF (mytewahdo.org)</a>' if pdf_url else "mytewahdo.org"
        placeholder = (
            '<section class="kidase-section kidase-ethiopic">'
            f'<div class="kidase-section-text">ጽሑፍ ገና አልተዋሀደም። Text not yet on site. Download {pdf_link} to read.</div>'
            "</section>"
        )
        raw_body = ""
        if body_file.exists():
            raw_body = body_file.read_text(encoding="utf-8")
            body_html = parse_kidase_content(raw_body)
            if not body_html.strip():
                body_html = placeholder
        else:
            body_html = placeholder
        url = public_path(f"/kidase/{slug}")
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("ቅዳሴ", canonical_url("/kidase")),
            (title, canonical),
        )
        og_image_path = f"{CANONICAL_SITE_URL}/assets/og-kidase-{slug}.png"
        html = render_template(
            template_item,
            title=title,
            title_tag=f"{title} | ቅዳሴ | Esubalew Chekol",
            description=_item_meta_description(title, raw_body if body_file.exists() else "", "kidase"),
            keywords="ቅዳሴ, Ge'ez, liturgy, Ethiopian Orthodox",
            og_title=f"{title} – ቅዳሴ | Kidase | Esubalew Chekol",
            og_description=_item_meta_description(title, raw_body if body_file.exists() else "", "kidase"),
            og_image=og_image_path,
            og_image_alt=f"{title} – ቅዳሴ | Esubalew Chekol",
            canonical_url=canonical,
            body_html=body_html,
            breadcrumb_json=breadcrumb,
        )
        (output_base / slug).mkdir(exist_ok=True)
        (output_base / slug / "index.html").write_text(html, encoding="utf-8")
        pages.append({"url": url, "title": title, "slug": slug})
    print(f"✓ Built Kidase: list + {len(pages)} liturgy pages")
    return pages


def _tselote_negih_body_html(body_file: Path, title: str) -> str:
    raw_body = body_file.read_text(encoding="utf-8").replace("\f", "\n")
    title_key = re.sub(r"\s+", "", str(title))
    cleaned_lines = []
    for ln in raw_body.split("\n"):
        s = ln.strip()
        if s and re.sub(r"\s+", "", s) == title_key:
            continue
        cleaned_lines.append(ln)
    body_html = parse_kidase_content("\n".join(cleaned_lines))
    return (
        body_html.replace("kidase-section", "tselote-negih-section")
        .replace("kidase-section-text", "tselote-negih-section-text")
        .replace("kidase-section-label", "tselote-negih-section-label")
    )


def _tselote_prepend_first_section(html: str, prefix: str) -> str:
    match = re.search(r'<section class="tselote-negih-section[^"]*"[^>]*>', html)
    if not match:
        return prefix + html
    return html[: match.end()] + prefix + html[match.end() :]


def build_tselote_negih():
    """Build ጸሎተ ነግህ list page and one page per item (PDF link). Source: mytewahdo.org."""
    sn_dir = CONTENT / "tselote-negih"
    list_file = sn_dir / "list.json"
    if not list_file.exists():
        return []
    items = json.loads(list_file.read_text(encoding="utf-8"))
    if not items:
        return []
    output_base = OUTPUT / "tselote-negih"
    output_base.mkdir(parents=True, exist_ok=True)
    template_index = read_template("tselote-negih-index.html")
    template_item = read_template("tselote-negih-item.html")
    list_html = '<ul class="tselote-negih-list">\n'
    for item in items:
        title = item["title"]
        slug = item["slug"]
        url = public_path(f"/tselote-negih/{slug}")
        list_html += f'  <li><a href="{url}">{html_lib.escape(title)}</a></li>\n'
    list_html += "</ul>\n"
    list_html += f'<p class="tselote-negih-count">{len(items)} ጸሎቶች</p>'
    tselote_breadcrumb = _writing_crumbs(
        ("ጸሎተ ነግህ", canonical_url("/tselote-negih")),
    )
    html_index = render_template(
        template_index,
        title_tag="ጸሎተ ነግህ | Morning Prayer | Esubalew Chekol",
        title_ethiopic="ጸሎተ ነግህ",
        subtitle="የኪዳን ጸሎት — daily morning prayer of the Ethiopian Orthodox Tewahedo Church",
        description="ጸሎተ ነግህ (Prayer of the Covenant): daily morning service of prayer and supplication based on the promises of mercy given by Christ to humanity and to the saints; a time of repentance and protection. Ethiopian Orthodox Tewahedo.",
        keywords="ጸሎተ ነግህ, Kidan, Covenant, Ethiopian Orthodox, Ge'ez, prayers",
        og_title="ጸሎተ ነግህ | Esubalew Chekol",
        og_description="ጸሎተ ነግህ – Prayer of the Covenant: daily morning service of prayer and supplication.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-tselote-negih.png",
        canonical_url=canonical_url("/tselote-negih"),
        breadcrumb_json=tselote_breadcrumb,
        content=list_html,
    )
    (output_base / "index.html").write_text(html_index, encoding="utf-8")
    pages = []
    for item in items:
        title = item["title"]
        slug = item["slug"]
        pdf_url = item.get("pdf_url", "")
        pdf_link = f'<a href="{html_lib.escape(pdf_url)}" target="_blank" rel="noopener">PDF (mytewahdo.org)</a>' if pdf_url else "mytewahdo.org"
        placeholder = (
            '<section class="tselote-negih-section tselote-negih-placeholder">'
            f'<div class="tselote-negih-section-text">ጽሑፍ ገና አልተዋሀደም። Text not yet on site. Download {pdf_link} to read.</div>'
            "</section>"
        )
        body_file = sn_dir / f"{slug}.txt"
        if body_file.exists():
            body_html = _tselote_negih_body_html(body_file, title)
            if not body_html.strip():
                body_html = placeholder
        else:
            body_html = placeholder
        include_slug = item.get("include_end_slug") or ""
        if include_slug and include_slug != slug:
            extra_item = next((row for row in items if row.get("slug") == include_slug), None)
            extra_file = sn_dir / f"{include_slug}.txt"
            if extra_item and extra_file.exists():
                extra_html = _tselote_negih_body_html(extra_file, extra_item["title"])
                look = _also_read_nav(
                    item.get("also_end_href") or public_path(f"/tselote-negih/{include_slug}"),
                    item.get("also_end_label") or extra_item["title"],
                    after=item.get("also_end_after") or "እዚህ ይመልከቱ",
                )
                heading = (
                    f'<h2 class="tselote-negih-section-title">'
                    f"{html_lib.escape(extra_item['title'])}</h2>"
                )
                extra_html = _tselote_prepend_first_section(extra_html, heading + look)
                body_html = f"{body_html}\n{extra_html}" if body_html.strip() else extra_html
        url = public_path(f"/tselote-negih/{slug}")
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("ጸሎተ ነግህ", canonical_url("/tselote-negih")),
            (title, canonical),
        )
        tselote_src = body_file.read_text(encoding="utf-8") if body_file.exists() else ""
        description = _item_meta_description(title, tselote_src, "tselote")
        html = render_template(
            template_item,
            title=title,
            title_tag=f"{title} | ጸሎተ ነግህ | Esubalew Chekol",
            description=description,
            keywords="ጸሎተ ነግህ, Ge'ez, Ethiopian Orthodox",
            og_title=f"{title} – ጸሎተ ነግህ | Esubalew Chekol",
            og_description=description,
            og_image=f"{CANONICAL_SITE_URL}/assets/og-tselote-negih-{slug}.png",
            og_image_alt=f"{title} – ጸሎተ ነግህ | Esubalew Chekol",
            canonical_url=canonical,
            body_html=body_html,
            also_nav=_also_read_nav(
                item["also_href"],
                item["also_label"],
                after="እዚህም ይገኛል",
            )
            if item.get("also_href") and item.get("also_label")
            else "",
            breadcrumb_json=breadcrumb,
        )
        (output_base / slug).mkdir(exist_ok=True)
        (output_base / slug / "index.html").write_text(html, encoding="utf-8")
        pages.append({"url": url, "title": title, "slug": slug})
    print(f"✓ Built ጸሎተ ነግህ: list + {len(pages)} pages")
    return pages


_METSEHAF_MARKS = "ተቂጣፍ"
_METSEHAF_MARK_RE = re.compile(r"\^([" + _METSEHAF_MARKS + "])")
_METSEHAF_NAME_RE = re.compile(
    r"(?:(?<![ሀ-ፚ])|(?<=[ወዘለበከም]))"
    r"((?:እግዚአ ኃይላት|መንፈስ ቅዱስ|ቅዱስ መንፈስ|እግዚአብሔር|እግዚአ ኩሉ|እግዚኦ ኩሉ|እግዚአ ኪሉ|ሥሉስ ቅዱስ|እግዚትነ|እግእትነ|እግዚእነ|ክርስቶስ|እማርያም|ገብርኤል|አምላክነ|እግዚእ|እግዚኦ|እየሱሱ|እየሱስ|ኢየሱስ|ማርያም|ሚካኤል|አዶናይ|አማላክ|አምላክ)(?:ሆሙ|ነ|ኪ|ከ|ኩ|ኡ|ሙ|ያ|ም)?)"
    r"(?![ሀ-ፚ])"
)
_METSEHAF_NOTE_RE = re.compile(r"\(([^)]+)\)")
_METSEHAF_SLASH_RE = re.compile(r"/([^/<\n]{1,40})/")
_METSEHAF_JOIN_RE = re.compile(r"(?<=[\u1200-\u137F])-(?=[\u1200-\u137F])")
_METSEHAF_ETHIOPIC_RE = re.compile(r"[\u1200-\u137F]")
_METSEHAF_SCRIPTURE_HEADING_RE = re.compile(r"መዝሙረ|መዝሙር|ጸሎተ\s*ምናሴ|ማር\s*ይስሐቅ|፥")
# Longer / more specific day names first so ማክሰኞ is not read as ሰኞ.
_METSEHAF_DAYS: list[tuple[str, str, tuple[str, ...]]] = [
    ("", "ይዌድስዋ", ("ይዌድስዋ",)),
    ("makseno", "ማክሰኞ", ("ማክሰኞ", "ማከሰኞ", "ሠሉስ")),
    ("senoy", "ሰኞ", ("ሰኑይ", "ሰኞ")),
    ("rebu", "ረቡዕ", ("ረቡዕ",)),
    ("hamus", "ሐሙስ", ("ሐሙስ",)),
    ("arb", "ዓርብ", ("ዓርብ",)),
    ("kedamit", "ቀዳሚት", ("ቀዳሚት", "ቅዳሜ", "ቀዳም")),
    ("ehud", "እሁድ", ("እሑድ", "እሁድ", "ሰንበተ ክርስቲያን")),
    ("", "የዘወትር", ("የዘወትር", "ዘዘወትር", "ዘወትር")),
]
_METSEHAF_LANG_GROUPS = (
    (("wmg", "ግዕዝ"), ("wma", "አማርኛ")),
    (("psg", "ግዕዝ"), ("psa", "አማርኛ")),
    (("mab", "ግዕዝ"), ("maa", "አማርኛ")),
)
_WUDASIE_LANGS = _METSEHAF_LANG_GROUPS[0]
_METSEHAF_LANG_BY_BID = {
    code: group
    for group in _METSEHAF_LANG_GROUPS
    for code, _ in group
}


def _metsehaf_heading_is_incipit(heading: str, book_title: str) -> bool:
    """True when a source <h3> is the first sentence of the book, not a section title."""
    if not heading or not book_title:
        return False
    h, t = heading.strip(), book_title.strip()
    return h.startswith(t) and len(h) > len(t) + 2


def _metsehaf_heading_is_book_title(heading: str, book_title: str) -> bool:
    """True when a source heading repeats the page title or its opening words."""
    if not heading or not book_title:
        return False
    h, t = heading.strip(), book_title.strip()
    return h == t or t.startswith(h)


def _metsehaf_strip_title_echo(body: str, book_title: str, heading: str) -> str:
    """Drop opening lines that only repeat the book title."""
    title = book_title.strip()
    echoes = {title, heading.strip()}
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s or s in echoes or s in title:
            i += 1
            continue
        break
    return "\n".join(lines[i:]).strip()


def _metsehaf_section_id(heading: str) -> str:
    heading = heading.strip()
    if heading in _METSEHAF_SECTION_IDS:
        return _METSEHAF_SECTION_IDS[heading]
    slug = re.sub(r"[^\u1200-\u137F0-9]+", "-", heading).strip("-")
    return slug[:80]


def _metsehaf_toc_html(toc: list) -> str:
    items = []
    for row in toc or []:
        title = (row.get("title") or "").strip()
        href = (row.get("href") or "").strip()
        if not title or not href:
            continue
        items.append(
            f'<li><a href="{html_lib.escape(href, quote=True)}">'
            f"{html_lib.escape(title)}</a></li>"
        )
    if not items:
        return ""
    return (
        '<section class="metsehaf-section">'
        '<h2 class="metsehaf-section-title">ማውጫ</h2>'
        '<nav class="metsehaf-toc" aria-label="ማውጫ"><ul>'
        + "".join(items)
        + "</ul></nav></section>"
    )


def _metsehaf_split_raw(raw: str) -> list[tuple[str, str]]:
    """Split a book file into (# heading, body) blocks. The opener has heading ''."""
    sections: list[tuple[str, str]] = []
    heading = ""
    body_lines: list[str] = []

    def flush() -> None:
        nonlocal heading, body_lines
        body = "\n".join(body_lines).strip()
        if heading or body:
            sections.append((heading, body))
        heading = ""
        body_lines = []

    for line in raw.splitlines():
        line = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", line)
        if line.startswith("# "):
            flush()
            heading = line[2:].strip()
            continue
        body_lines.append(line)
    flush()
    return sections


def _metsehaf_norm_heading(heading: str) -> str:
    return re.sub(r"\s+", " ", (heading or "").strip())


def _also_read_nav(
    href: str,
    label: str,
    extra_class: str = "",
    after: str = "",
) -> str:
    cls = "translation-link" + (f" {extra_class}" if extra_class else "")
    link = f'<a href="{html_lib.escape(href, quote=True)}">{html_lib.escape(label)}</a>'
    if after:
        sentence = f"{link} {html_lib.escape(after)}"
    else:
        sentence = f"ይህንንም ሊመለከቱ ይችላሉ: {link}"
    return f'<p class="{cls}">{sentence}</p>'


_METSEHAF_ALSO = {
    "sht": {"href": "/himamat/", "label": "ህማማት"},
    "stt": {"href": "/tselote-negih/", "label": "ጸሎተ ነግህ"},
    "snk": {"href": "/tselote-negih/", "label": "ጸሎተ ነግህ"},
    "psg": {"href": "/metshaf-qidus/psalmus/", "label": "መዝሙራት ዘዳዊት", "after": "እዚህም ይገኛል"},
    "psa": {"href": "/metshaf-qidus/psalmus/", "label": "መዝሙራት ዘዳዊት", "after": "እዚህም ይገኛል"},
}
_METSEHAF_SECTION_IDS = {
    "ዘትንሣኤ እና የሰንበተ ክርስቲያን እሁድ": "ዘትንሣኤ",
}



def _metsehaf_day_info(heading: str) -> tuple[str, str] | None:
    """Map a section title to (weekday key, short tab label), or None."""
    if not heading:
        return None
    for weekday, short, keys in _METSEHAF_DAYS:
        if any(key in heading for key in keys):
            return (weekday, short)
    return None


def _metsehaf_lang_nav(item: dict, slug_by_bid: dict[str, str]) -> str:
    bid = item.get("bid") or item.get("slug")
    group = _METSEHAF_LANG_BY_BID.get(bid)
    if not group:
        return ""
    parts = ['<nav class="metsehaf-langs" aria-label="Language">']
    for code, label in group:
        safe = html_lib.escape(label)
        if code == bid:
            parts.append(f'<span class="metsehaf-lang is-active">{safe}</span>')
        else:
            href_slug = slug_by_bid.get(code, code)
            parts.append(f'<a class="metsehaf-lang" href="/metsehaf/{href_slug}/">{safe}</a>')
    parts.append("</nav>")
    return "".join(parts)


def _metsehaf_is_scripture_heading(heading: str) -> bool:
    return bool(heading and _METSEHAF_SCRIPTURE_HEADING_RE.search(heading))


def _format_metsehaf_plain_text(text: str) -> str:
    text = html_lib.escape(text)
    text = _METSEHAF_NOTE_RE.sub(r'<span class="metsehaf-note">(\1)</span>', text)
    text = _METSEHAF_SLASH_RE.sub(r'<span class="metsehaf-note">(\1)</span>', text)
    text = _METSEHAF_NAME_RE.sub(r'<span class="metsehaf-name">\1</span>', text)
    text = _METSEHAF_JOIN_RE.sub('<span class="metsehaf-join">-</span>', text)
    return text


def _metsehaf_paragraphs(body: str, marked: bool) -> list[str]:
    if marked:
        chunks = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        return chunks or [body.strip()]
    if _METSEHAF_ETHIOPIC_RE.search(body):
        return [ln.strip() for ln in body.splitlines() if ln.strip()]
    return [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", body) if p.strip()]


def _metsehaf_is_kicker(line: str) -> bool:
    if re.match(r"^[0-9፩-፼]", line):
        return False
    if "ሃሌ" in line:
        return False
    words = line.split()
    return 1 <= len(words) <= 8 and len(line) <= 48


def format_metsehaf_body(body: str) -> str:
    """Escape body text; turn ^ተ/^ቂ/^ጣ/^ፍ into reading-mark superscripts."""
    if not body:
        return ""
    marked = bool(_METSEHAF_MARK_RE.search(body))
    paragraphs = _metsehaf_paragraphs(body, marked)
    out = []
    for i, para in enumerate(paragraphs):
        if marked:
            parts: list[str] = []
            pos = 0
            for match in _METSEHAF_MARK_RE.finditer(para):
                parts.append(_format_metsehaf_plain_text(para[pos:match.start()]))
                parts.append(f'<sup class="metsehaf-mark">{html_lib.escape(match.group(1))}</sup>')
                pos = match.end()
            parts.append(_format_metsehaf_plain_text(para[pos:]))
            html = "".join(parts)
        else:
            html = _format_metsehaf_plain_text(para)
        kind = "metsehaf-kicker" if i == 0 and _metsehaf_is_kicker(para) else "metsehaf-verse"
        out.append(f'<p class="{kind}">{html}</p>')
    return "".join(out)


def _metsehaf_psalm_num(heading: str, fallback: int) -> str:
    match = re.search(r"(\d+)", heading or "")
    return match.group(1) if match else str(fallback)


def parse_metsehaf_text(raw: str, book_title: str = "", nav: str = "") -> str:
    """Turn fetched book text (# heading + body blocks) into section HTML."""
    sections: list[tuple[str, str]] = []
    heading = ""
    body_lines: list[str] = []

    def flush() -> None:
        nonlocal heading, body_lines
        body = "\n".join(body_lines).strip()
        if body:
            sections.append((heading, body))
        heading = ""
        body_lines = []

    for line in raw.splitlines():
        line = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", line)
        if line.startswith("# "):
            flush()
            heading = line[2:].strip()
            continue
        body_lines.append(line)
    flush()
    if not sections:
        return ""
    grouped: list[tuple[tuple[str, str] | None, list[tuple[str, str]]]] = []
    for label, body in sections:
        if nav != "psalm" and label and _metsehaf_heading_is_incipit(label, book_title):
            body = f"{label}\n\n{body}".strip()
            label = ""
        elif nav != "psalm" and label and _metsehaf_heading_is_book_title(label, book_title):
            body = _metsehaf_strip_title_echo(body, book_title, label)
            label = ""
        if not body:
            continue
        if nav == "psalm":
            grouped.append((None, [(label, body)]))
            continue
        info = _metsehaf_day_info(label) if label else None
        if info:
            grouped.append((info, [(label, body)]))
        elif grouped:
            grouped[-1][1].append((label, body))
        else:
            grouped.append((None, [(label, body)]))
    psalm_nav = nav == "psalm" and len(grouped) >= 2
    day_nav = (
        not psalm_nav
        and len(grouped) >= 5
        and all(info is not None for info, _ in grouped)
        and len({info[1] for info, _ in grouped}) == len(grouped)
    )
    has_marks = any("^" in body for _, pieces in grouped for _, body in pieces)
    out = []
    if day_nav and has_marks:
        out.append(
            '<div class="metsehaf-legend">'
            '<p class="metsehaf-legend-title">ንባብ ምልክት</p>'
            '<ul class="metsehaf-legend-list">'
            '<li><sup class="metsehaf-mark">ተ</sup> ተነሽ</li>'
            '<li><sup class="metsehaf-mark">ቂ</sup> ወዳቂ</li>'
            '<li><sup class="metsehaf-mark">ጣ</sup> ተጣይ</li>'
            '<li><sup class="metsehaf-mark">ፍ</sup> ስያፍ-ተነሽ</li>'
            '<li><span class="metsehaf-join">-</span> ተናባቢ</li>'
            "</ul>"
            "</div>"
        )
    if psalm_nav:
        out.append('<nav class="metsehaf-days metsehaf-psalms" role="tablist" aria-label="መዝሙር">')
        for i, (_, pieces) in enumerate(grouped):
            label = pieces[0][0] if pieces else ""
            tab_label = _metsehaf_psalm_num(label, i + 1)
            active = " is-active" if i == 0 else ""
            out.append(
                f'<button type="button" class="metsehaf-day-btn{active}" '
                f'data-day="{i}" role="tab">{html_lib.escape(tab_label)}</button>'
            )
        out.append("</nav>")
    elif day_nav:
        out.append('<nav class="metsehaf-days" role="tablist">')
        for i, (info, _) in enumerate(grouped):
            weekday, tab_label = info
            active = " is-active" if i == 0 else ""
            weekday_attr = f' data-weekday="{html_lib.escape(weekday, quote=True)}"' if weekday else ""
            out.append(
                f'<button type="button" class="metsehaf-day-btn{active}" '
                f'data-day="{i}"{weekday_attr} role="tab">{html_lib.escape(tab_label)}</button>'
            )
        out.append("</nav>")
    used_ids: set[str] = set()
    for i, (info, pieces) in enumerate(grouped):
        inner = []
        for label, body in pieces:
            companion = bool(day_nav and info and label and _metsehaf_day_info(label) is None)
            title = label if (label and (psalm_nav or not day_nav or companion)) else ""
            title_class = "metsehaf-section-title"
            if title and _metsehaf_is_scripture_heading(title):
                title_class += " metsehaf-cite"
            title_html = (
                f'<h2 class="{title_class}">{html_lib.escape(title)}</h2>'
                if title else ""
            )
            sid = _metsehaf_section_id(label) if label else ""
            if sid in used_ids:
                sid = ""
            elif sid:
                used_ids.add(sid)
            id_attr = f' id="{html_lib.escape(sid, quote=True)}"' if sid else ""
            inner.append(
                f'<section class="metsehaf-section"{id_attr}>{title_html}'
                f'<div class="metsehaf-section-text">{format_metsehaf_body(body)}</div></section>'
            )
        block = "\n".join(inner)
        if day_nav or psalm_nav:
            hidden = "" if i == 0 else " hidden"
            active = " is-active" if i == 0 else ""
            weekday_attr = ""
            if day_nav and info and info[0]:
                weekday_attr = f' data-weekday="{html_lib.escape(info[0], quote=True)}"'
            block = (
                f'<div class="metsehaf-day{active}" data-day="{i}"{weekday_attr}{hidden}>'
                f"{block}</div>"
            )
        out.append(block)
    return "\n".join(out)


def build_metsehaf():
    """Build liturgical books imported from awdemehret.org."""
    books_dir = CONTENT / "metsehaf"
    list_file = books_dir / "list.json"
    if not list_file.exists():
        return []
    items = json.loads(list_file.read_text(encoding="utf-8"))
    if not items:
        return []
    output_base = OUTPUT / "metsehaf"
    output_base.mkdir(parents=True, exist_ok=True)
    template_index = read_template("metsehaf-index.html")
    template_item = read_template("metsehaf-item.html")

    groups: dict[str, list[dict]] = {}
    group_order: list[str] = []
    for item in items:
        cat = item.get("category") or "መጽሐፍ"
        if cat not in groups:
            groups[cat] = []
            group_order.append(cat)
        groups[cat].append(item)

    list_html = ""
    text_count = 0
    for cat in group_order:
        list_html += f'<section class="metsehaf-group"><h2>{html_lib.escape(cat)}</h2>\n'
        list_html += '<ul class="metsehaf-list">\n'
        for item in groups[cat]:
            if item.get("listed") is False:
                continue
            title = item.get("index_title") or item["title"]
            latin = item.get("latin") or ""
            if item.get("bid") in {"psg", "psa"}:
                latin = ""
            latin_html = f'<span class="metsehaf-latin">{html_lib.escape(latin)}</span>' if latin else ""
            text_count += 1
            href = item.get("href") or public_path(f"/metsehaf/{item['slug']}")
            list_html += (
                f'  <li><a href="{href}">{html_lib.escape(title)}</a>{latin_html}</li>\n'
            )
        list_html += "</ul></section>\n"
    list_html += f'<p class="metsehaf-count">{text_count} books</p>'

    metsehaf_breadcrumb = _writing_crumbs(
        ("መጽሐፍ", canonical_url("/metsehaf")),
    )
    html_index = render_template(
        template_index,
        title_tag="መጽሐፍ | Books | Esubalew Chekol",
        title_ethiopic="መጽሐፍ",
        subtitle="መዝገበ ጸሎት፣ ማኅሌት፣ መልክአ መልክእ፣ ቅዳሴ ፣ ሰዓታት እና ኪዳን",
        description="Ethiopian Orthodox Tewahedo liturgical books: prayers, mahlet, melka, hours, and covenant texts from awdemehret.org.",
        keywords="መጽሐፍ, Books, ማኅሌት, መልክአ, ውዳሴ ማርያም, Ethiopian Orthodox, Ge'ez, awdemehret",
        og_title="መጽሐፍ | Books | Esubalew Chekol",
        og_description="Ethiopian Orthodox liturgical books: prayers, mahlet, and melka.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-metsehaf.png",
        canonical_url=canonical_url("/metsehaf"),
        breadcrumb_json=metsehaf_breadcrumb,
        content=list_html,
    )
    (output_base / "index.html").write_text(html_index, encoding="utf-8")

    pages = []
    slug_by_bid = {
        (item.get("bid") or item.get("slug")): item["slug"]
        for item in items
    }

    def write_book_page(
        *,
        page_title: str,
        page_slug: str,
        dest: Path,
        url: str,
        body_html: str,
        lang_nav: str = "",
        also_nav: str = "",
        also_nav_end: str = "",
        extra_script: str = "",
        back_href: str = "/metsehaf/",
        back_label: str = "መጽሐፍ",
        og_slug: str = "",
        crumbs: list[tuple[str, str]] | None = None,
        lastmod_slug: str = "",
    ) -> None:
        if not body_html.strip():
            body_html = (
                '<section class="metsehaf-section">'
                '<div class="metsehaf-section-text">Text is not available on this page.</div>'
                "</section>"
            )
        canonical = canonical_url(url)
        trail = crumbs or [
            ("Home", CANONICAL_SITE_URL),
            ("Writing", canonical_url("/writing")),
            ("መጽሐፍ", canonical_url("/metsehaf")),
            (page_title, canonical),
        ]
        og_name = og_slug or page_slug
        html = render_template(
            template_item,
            title=page_title,
            title_tag=f"{page_title} | መጽሐፍ | Esubalew Chekol",
            description=_item_meta_description(page_title, body_html, "metsehaf"),
            keywords="መጽሐፍ, Ge'ez, Ethiopian Orthodox, liturgical book",
            og_title=f"{page_title} – መጽሐፍ | Esubalew Chekol",
            og_description=_item_meta_description(page_title, body_html, "metsehaf"),
            og_image=f"{CANONICAL_SITE_URL}/assets/og-metsehaf-{og_name}.png",
            og_image_alt=f"{page_title} – መጽሐፍ | Esubalew Chekol",
            canonical_url=canonical,
            body_html=body_html,
            lang_nav=lang_nav,
            also_nav=also_nav,
            also_nav_end=also_nav_end,
            extra_script=extra_script,
            source_url=html_lib.escape(source_url, quote=True),
            back_href=back_href,
            back_label=back_label,
            breadcrumb_json=breadcrumb_json_list(trail),
        )
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "index.html").write_text(html, encoding="utf-8")
        pages.append({"url": url, "title": page_title, "slug": lastmod_slug or page_slug})

    for item in items:
        title = item["title"]
        slug = item["slug"]
        source_url = item.get("source_url", "https://awdemehret.org/apps/book/")
        if item.get("kind") == "link":
            continue
        bid = item.get("bid") or slug
        body_file = books_dir / f"{bid}.txt"
        if not body_file.exists():
            body_file = books_dir / f"{slug}.txt"
        raw = body_file.read_text(encoding="utf-8") if body_file.exists() else ""
        lang_nav = _metsehaf_lang_nav(item, slug_by_bid)
        also = _METSEHAF_ALSO.get(slug) or _METSEHAF_ALSO.get(bid)
        also_nav = _also_read_nav(**also) if also else ""
        also_nav_end = _also_read_nav(**also, extra_class="metsehaf-also-end") if also else ""
        extra_script = ""
        part_lookup = {
            _metsehaf_norm_heading(part.get("heading") or ""): part
            for part in (item.get("parts") or [])
            if part.get("heading")
        }
        split = bool(item.get("split_sections") or part_lookup)
        if split and raw:
            sections = _metsehaf_split_raw(raw)
            preamble = ""
            headed: list[tuple[str, str]] = []
            for heading, body in sections:
                if heading:
                    headed.append((heading, body))
                elif not preamble:
                    preamble = body
            used_slugs: set[str] = set()
            children: list[dict] = []
            hash_map: dict[str, str] = {}
            for heading, body in headed:
                part = part_lookup.get(_metsehaf_norm_heading(heading)) or {}
                child_slug = part.get("slug") or _title_to_mezmur_slug(heading)
                base_slug = child_slug
                n = 2
                while child_slug in used_slugs:
                    child_slug = f"{base_slug}-{n}"
                    n += 1
                used_slugs.add(child_slug)
                child_url = public_path(f"/metsehaf/{slug}/{child_slug}")
                sid = _metsehaf_section_id(heading)
                if sid:
                    hash_map[sid] = child_url
                children.append({
                    "title": heading,
                    "slug": child_slug,
                    "url": child_url,
                    "body": body,
                    "also_href": part.get("also_href") or "",
                    "also_label": part.get("also_label") or "",
                    "old_slugs": [
                        alias for alias in (part.get("old_slugs") or [])
                        if alias and alias != child_slug
                    ],
                })
            toc_rows = [{"title": child["title"], "href": child["url"]} for child in children]
            body_html = parse_metsehaf_text(preamble, book_title=title)
            toc_html = _metsehaf_toc_html(toc_rows)
            if toc_html:
                body_html = f"{toc_html}\n{body_html}" if body_html.strip() else toc_html
            if hash_map:
                extra_script = (
                    "(function(){var map="
                    + json.dumps(hash_map, ensure_ascii=False)
                    + ";var raw=(location.hash||'').replace(/^#/,'');"
                    "if(!raw)return;var key=decodeURIComponent(raw);"
                    "if(map[key])location.replace(map[key]);})();"
                )
            parent_url = public_path(f"/metsehaf/{slug}")
            write_book_page(
                page_title=title,
                page_slug=slug,
                dest=output_base / slug,
                url=parent_url,
                body_html=body_html,
                lang_nav=lang_nav,
                also_nav=also_nav,
                also_nav_end=also_nav_end,
                extra_script=extra_script,
                lastmod_slug=bid,
            )
            parent_crumb = [
                ("Home", CANONICAL_SITE_URL),
                ("Writing", canonical_url("/writing")),
                ("መጽሐፍ", canonical_url("/metsehaf")),
                (title, canonical_url(parent_url)),
            ]
            for child in children:
                child_also = ""
                if child["also_href"] and child["also_label"]:
                    child_also = _also_read_nav(
                        child["also_href"],
                        child["also_label"],
                        after="እዚህም ይገኛል",
                    )
                write_book_page(
                    page_title=child["title"],
                    page_slug=child["slug"],
                    dest=output_base / slug / child["slug"],
                    url=child["url"],
                    body_html=parse_metsehaf_text(child["body"], book_title=child["title"]),
                    also_nav=child_also,
                    also_nav_end=child_also,
                    back_href=parent_url,
                    back_label=title,
                    og_slug=f"{slug}-{child['slug']}",
                    crumbs=parent_crumb + [(child["title"], canonical_url(child["url"]))],
                    lastmod_slug=bid,
                )
                for alias in child.get("old_slugs") or []:
                    alias_dir = output_base / slug / alias
                    alias_dir.mkdir(parents=True, exist_ok=True)
                    (alias_dir / "index.html").write_text(
                        _mezmur_redirect_html(child["title"], child["url"]),
                        encoding="utf-8",
                    )
        else:
            body_html = parse_metsehaf_text(
                raw,
                book_title=title,
                nav="psalm" if bid in {"psa", "psg"} else "",
            ) if raw else ""
            toc_html = _metsehaf_toc_html(item.get("toc") or [])
            if toc_html:
                body_html = f"{body_html}\n{toc_html}" if body_html.strip() else toc_html
            write_book_page(
                page_title=title,
                page_slug=slug,
                dest=output_base / slug,
                url=public_path(f"/metsehaf/{slug}"),
                body_html=body_html,
                lang_nav=lang_nav,
                also_nav=also_nav,
                also_nav_end=also_nav_end,
            )
        if bid and bid != slug:
            old_dir = output_base / bid
            old_dir.mkdir(exist_ok=True)
            (old_dir / "index.html").write_text(
                _mezmur_redirect_html(title, public_path(f"/metsehaf/{slug}")),
                encoding="utf-8",
            )
    print(f"✓ Built መጽሐፍ: list + {len(pages)} book pages")
    return pages


def build_mezmur_index(works: list[dict]):
    """Mezmur index grouped by category so imported hymns stay readable."""
    if not works:
        return
    template = read_template("mezmur-index.html")
    output_dir = OUTPUT / "mezmur"
    output_dir.mkdir(exist_ok=True)

    groups: dict[str, list[dict]] = {}
    group_order: list[str] = []
    for work in works:
        cat = work.get("category") or ""
        if _mezmur_is_junk_category(cat):
            cat = ""
        cat = cat or "መዝሙር"
        if cat not in groups:
            groups[cat] = []
            group_order.append(cat)
        groups[cat].append(work)

    preferred = "የሰሙነ ሕማማት"
    if preferred in group_order:
        group_order.remove(preferred)
        group_order.insert(0, preferred)

    list_html = ""
    for cat in group_order:
        list_html += f'<section class="mezmur-group"><h2>{html_lib.escape(cat)}</h2>\n'
        list_html += '<ul class="works-list">\n'
        for work in groups[cat]:
            list_html += (
                f'  <li><a href="{work["url"]}">'
                f'<span class="work-title">{html_lib.escape(work["title"])}</span>'
                "</a></li>\n"
            )
        list_html += "</ul></section>\n"
    list_html += f'<p class="works-count">{len(works)} መዝሙራት</p>'

    section_url = canonical_url("/mezmur")
    breadcrumb = _writing_crumbs(
        ("መዝሙር", section_url),
    )
    breadcrumb_script = '<script type="application/ld+json">\n' + breadcrumb + "\n</script>"
    html = render_template(
        template,
        lang="am",
        title="መዝሙር – Ethiopian Orthodox Tewahedo Mezmur",
        title_tag=title_for_tag("መዝሙር – Ethiopian Orthodox Tewahedo Mezmur"),
        title_ethiopic="መዝሙር",
        subtitle="Lyrics of Ethiopian Orthodox Tewahedo Church hymns (መዝሙራት)",
        description="መዝሙር (Mezmur) – lyrics of Ethiopian Orthodox Tewahedo Church hymns and spiritual songs in Amharic.",
        keywords="መዝሙር, Mezmur, Ethiopian Orthodox, Tewahedo, hymns, mezmurat, spiritual songs, Amharic",
        og_title="መዝሙር – Ethiopian Orthodox Mezmur | Esubalew Chekol",
        og_description="Ethiopian Orthodox Tewahedo Church hymn lyrics in Amharic.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-mezmur.png",
        og_image_alt="መዝሙር - Esubalew Chekol",
        canonical_url=section_url,
        content=list_html,
        breadcrumb_script=breadcrumb_script,
        credit_html="",
        also_nav=_also_read_nav("/geez/", "ግእዝ", after="እዚህም ይገኛል"),
    )
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built mezmur/index.html")


def build_geez():
    """Build all Ge'ez qine pages (hidden SEO pages)."""
    geez_dir = CONTENT / "geez"
    if not geez_dir.exists():
        return []
    
    works = []
    template = read_template("geez.html")
    output_base = OUTPUT / "geez"
    output_base.mkdir(exist_ok=True)
    
    for md_file in geez_dir.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        geez_content = parse_geez_content(body)
        slug = md_file.stem
        url = public_path(f"/geez/{slug}")
        geez_text_html = ""
        for line in geez_content["geez"].split("\n"):
            if line.strip():
                geez_text_html += f'<span class="line">{line.strip()}</span>\n'
        meaning_section = ""
        if geez_content["meaning"]:
            meaning_lines = ""
            for line in geez_content["meaning"].split("\n"):
                if line.strip():
                    meaning_lines += f'<span class="line">{line.strip()}</span>\n'
            meaning_section = f'''
            <div class="geez-separator"></div>
            <div class="geez-meaning">
              {meaning_lines}
            </div>'''
        reference_section = ""
        if geez_content["reference"]:
            reference_section = f'''
            <div class="geez-reference">
              {geez_content["reference"]}
            </div>'''
        memorial_section = ""
        if geez_content["memorial"]:
            memorial_section = f'''
            <div class="geez-memorial">
              <span class="memorial-label">ማስታወሻ:</span> {geez_content["memorial"]}
            </div>'''
        image_section = ""
        image_src = meta.get("image", "").strip() if isinstance(meta.get("image", ""), str) else ""
        if image_src:
            alt = meta.get("image_alt") or meta.get("title", "Ge'ez")
            alt_escaped = html_lib.escape(str(alt), quote=True)
            image_section = f'''
          <figure class="geez-image">
            <img src="{image_src}" alt="{alt_escaped}" loading="lazy" decoding="async" />
          </figure>'''
        
        title = meta.get("title", slug.replace("-", " ").title())
        canonical = canonical_url(url)
        breadcrumb = _writing_crumbs(
            ("ግእዝ", canonical_url("/geez")),
            (title, canonical),
        )
        geez_body = "\n".join(
            part for part in (geez_content["geez"], geez_content["meaning"]) if part
        )
        description = _resolve_description(
            str(meta.get("description") or ""), str(title), geez_body, "geez",
        )
        og_description = _resolve_description(
            str(meta.get("og:description") or meta.get("description") or ""),
            str(title), geez_body, "geez",
        )
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title, " - ግእዝ | Esubalew Chekol"),
            title_transliterated=meta.get("title_transliterated", ""),
            description=description,
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og:title", meta.get("title", "")),
            og_description=og_description,
            og_image=f"{CANONICAL_SITE_URL}{meta.get('og:image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og:image:alt", f"{title} - Ge'ez | Esubalew Chekol"),
            canonical_url=canonical,
            geez_text=geez_text_html,
            image_section=image_section,
            meaning_section=meaning_section,
            reference_section=reference_section,
            memorial_section=memorial_section,
            also_nav=_also_nav_for("geez", slug),
            breadcrumb_json=breadcrumb,
        )
        
        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")
        
        works.append({
            "title": title,
            "title_transliterated": meta.get("title_transliterated", ""),
            "url": url,
            "slug": slug,
            "type": "geez",
        })
    
    if works:
        print(f"✓ Built {len(works)} Ge'ez pages")
    return works


def build_cs():
    """Build all CS (Computer Science) articles."""
    cs_dir = CONTENT / "cs"
    if not cs_dir.exists():
        return []
    
    articles = []
    template = read_template("cs.html")
    output_base = OUTPUT / "cs"
    output_base.mkdir(exist_ok=True)
    blog_slugs = {p.stem for p in BLOG.glob("*.md") if p.stem != "index"}
    
    for md_file in cs_dir.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)
        date_str = meta.get("date", "")
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            date = datetime.now()
        slug = md_file.stem
        url = public_path(f"/cs/{slug}")
        content_html = render_markdown(body)
        
        title = meta.get("title", slug.replace("-", " ").title())
        # A post that also exists under /blog/ keeps /blog/ as the one canonical URL.
        duplicate_of_blog = slug in blog_slugs
        canonical = canonical_url(f"/blog/{slug}") if duplicate_of_blog else canonical_url(url)
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("CS", canonical_url("/cs")),
            (title, canonical),
        ])
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title),
            description=meta.get("description", ""),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og_title", meta.get("title", "")),
            og_description=meta.get("og_description", meta.get("description", "")),
            og_image=f"{CANONICAL_SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og_image_alt", f"{title} - Esubalew Chekol"),
            canonical_url=canonical,
            date=date_str,
            date_formatted=date.strftime("%B {0}, %Y").format(date.day),
            content=content_html,
            breadcrumb_json=breadcrumb,
        )
        
        article_dir = output_base / slug
        article_dir.mkdir(exist_ok=True)
        (article_dir / "index.html").write_text(html, encoding="utf-8")
        
        articles.append({
            "title": title,
            "url": url,
            "slug": slug,
            "date": date,
            "date_formatted": date.strftime("%B %d, %Y"),
            "date_humanized": humanize_date(date),
            "description": meta.get("description", ""),
            "type": "cs",
            "duplicate_of_blog": duplicate_of_blog,
        })
    
    articles.sort(key=lambda x: x["date"], reverse=True)
    if articles:
        print(f"✓ Built {len(articles)} CS articles")
    return articles


_MQ_VERSE_SPLIT = re.compile(r"\[(\d+)\]")


def _mq_format_verse_text(text: str) -> str:
    """Escape verse text and keep source line breaks as <br>."""
    lines = [html_lib.escape(part.strip()) for part in text.split("\n") if part.strip()]
    return "<br/>\n".join(lines)


def _mq_format_chapter_html(raw: str) -> str:
    """Turn [n] verse markers into readable verse blocks. Number values stay unchanged."""
    parts = _MQ_VERSE_SPLIT.split(raw.strip())
    html_parts = []
    preamble = parts[0].strip()
    if preamble:
        html_parts.append(f'<p class="mq-heading">{_mq_format_verse_text(preamble)}</p>')
    for i in range(1, len(parts), 2):
        num = parts[i]
        text = parts[i + 1] if i + 1 < len(parts) else ""
        body = _mq_format_verse_text(text)
        html_parts.append(
            f'<p class="mq-verse"><span class="mq-verse-num">{num}</span>{body}</p>'
        )
    return "\n".join(html_parts)


def build_metshaf_qidus():
    """Build the Ethiopic Bible section: index, book pages, and chapter pages."""
    mq_dir = CONTENT / "metshaf-qidus"
    list_file = mq_dir / "list.json"
    if not list_file.exists():
        return []
    books = json.loads(list_file.read_text(encoding="utf-8"))
    if not books:
        return []
    output_base = OUTPUT / "metshaf-qidus"
    output_base.mkdir(parents=True, exist_ok=True)
    tpl_index = read_template("metshaf-qidus-index.html")
    tpl_book = read_template("metshaf-qidus-book.html")
    tpl_chapter = read_template("metshaf-qidus-chapter.html")
    all_pages = []
    categories_order = []
    categories = {}
    for book in books:
        cat = book["category"]
        if cat not in categories:
            categories[cat] = {"latin": book["category_latin"], "books": []}
            categories_order.append(cat)
        categories[cat]["books"].append(book)
    index_html = ""
    total_chapters = 0
    for cat in categories_order:
        info = categories[cat]
        index_html += f'<div class="mq-category">\n'
        index_html += f'  <h2 class="mq-category-title">{html_lib.escape(cat)}</h2>\n'
        index_html += f'  <span class="mq-category-latin">{html_lib.escape(info["latin"])}</span>\n'
        index_html += f'  <ul class="mq-books">\n'
        for b in info["books"]:
            ch = b["chapters"]
            total_chapters += ch
            index_html += (
                f'    <li>'
                f'<a class="mq-book-link" href="{public_path(f"/metshaf-qidus/{b["slug"]}")}">{html_lib.escape(b["geez"])}</a>'
                f' <span class="mq-book-latin">{html_lib.escape(b["latin"])}</span>'
                f' <span class="mq-book-chapters">{ch} ch.</span>'
                f'</li>\n'
            )
        index_html += f'  </ul>\n</div>\n'
    mq_breadcrumb = _writing_crumbs(
        ("መጽሐፍ ቅዱስ", canonical_url("/metshaf-qidus")),
    )
    html_out = render_template(
        tpl_index,
        title_tag="መጽሐፍ ቅዱስ — Ethiopic Bible | Esubalew Chekol",
        title_ethiopic="መጽሐፍ ቅዱስ",
        subtitle="Ethiopic Bible in Ge'ez — Biblia Veteris Testamenti Aethiopica",
        description="መጽሐፍ ቅዱስ — the complete Ethiopic Bible in Ge'ez script. Digitized from Dillmann et al., preserved for accessibility.",
        keywords="መጽሐፍ ቅዱስ, Ethiopic Bible, Ge'ez, Ethiopian Orthodox, Biblia Aethiopica, ኦሪት, መዝሙራት",
        og_title="መጽሐፍ ቅዱስ — Ethiopic Bible",
        og_description="The complete Ethiopic Bible in Ge'ez script",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-metshaf-qidus.png",
        canonical_url=canonical_url("/metshaf-qidus"),
        breadcrumb_json=mq_breadcrumb,
        content=index_html,
        book_count=str(len(books)),
        chapter_count=str(total_chapters),
    )
    (output_base / "index.html").write_text(html_out, encoding="utf-8")
    for idx, book in enumerate(books):
        slug = book["slug"]
        geez = book["geez"]
        latin = book["latin"]
        english = book["english"]
        ch_count = book["chapters"]
        book_dir = output_base / slug
        book_dir.mkdir(exist_ok=True)
        content_dir = mq_dir / slug
        img_dir = content_dir / "misloch"
        grid_html = ""
        for ch in range(1, ch_count + 1):
            ch_file = content_dir / f"{ch}.txt" if content_dir.exists() else None
            ch_img = img_dir / f"{ch}.png" if img_dir.exists() else None
            has_text = ch_file and ch_file.exists() and ch_file.stat().st_size > 0
            has_img = ch_img and ch_img.exists() and ch_img.stat().st_size > 0
            has_content = has_text or has_img
            cls = "mq-chapter-link" if has_content else "mq-chapter-link mq-missing"
            if has_content:
                grid_html += f'<a class="{cls}" href="{public_path(f"/metshaf-qidus/{slug}/{ch}")}">{ch}</a>\n'
            else:
                grid_html += f'<span class="{cls}">{ch}</span>\n'
        prev_link = f'<a href="{public_path(f"/metshaf-qidus/{books[idx-1]["slug"]}")}">← {html_lib.escape(books[idx-1]["geez"])}</a>' if idx > 0 else ""
        next_link = f'<a href="{public_path(f"/metshaf-qidus/{books[idx+1]["slug"]}")}">{html_lib.escape(books[idx+1]["geez"])} →</a>' if idx < len(books) - 1 else ""
        book_pagination = ""
        if idx > 0:
            book_pagination += f'<link rel="prev" href="{canonical_url(f"/metshaf-qidus/{books[idx-1]["slug"]}")}" />\n    '
        if idx < len(books) - 1:
            book_pagination += f'<link rel="next" href="{canonical_url(f"/metshaf-qidus/{books[idx+1]["slug"]}")}" />'
        book_url = public_path(f"/metshaf-qidus/{slug}")
        canonical = canonical_url(book_url)
        breadcrumb = _writing_crumbs(
            ("መጽሐፍ ቅዱስ", canonical_url("/metshaf-qidus")),
            (geez, canonical),
        )
        book_og = f"{CANONICAL_SITE_URL}/assets/og-metshaf-qidus-{slug}.png"
        book_html = render_template(
            tpl_book,
            title_tag=f"{geez} — {latin} | መጽሐፍ ቅዱስ | Esubalew Chekol",
            description=f"{geez} ({english}) — Ethiopic Bible in Ge'ez. {ch_count} chapters.",
            keywords=f"{geez}, {latin}, {english}, መጽሐፍ ቅዱስ, Ethiopic Bible, Ge'ez",
            og_title=f"{geez} — {latin}",
            og_description=f"{geez} ({english}) — {ch_count} chapters in Ge'ez",
            og_image=book_og,
            og_image_alt=f"{geez} — መጽሐፍ ቅዱስ",
            canonical_url=canonical,
            breadcrumb_json=breadcrumb,
            geez_title=geez,
            latin_title=latin,
            english_title=english,
            chapter_count=str(ch_count),
            chapter_grid=grid_html,
            prev_book_link=prev_link,
            next_book_link=next_link,
            pagination_links=book_pagination,
        )
        (book_dir / "index.html").write_text(book_html, encoding="utf-8")
        all_pages.append({"url": book_url, "title": geez, "slug": slug})
        if not content_dir.exists():
            continue
        for ch in range(1, ch_count + 1):
            ch_file = content_dir / f"{ch}.txt"
            ch_img_src = img_dir / f"{ch}.png" if img_dir.exists() else None
            has_text = ch_file.exists() and ch_file.stat().st_size > 0
            has_img = ch_img_src and ch_img_src.exists() and ch_img_src.stat().st_size > 0
            if not has_text and not has_img:
                continue
            if has_text:
                raw = ch_file.read_text(encoding="utf-8").strip()
                body_html = _mq_format_chapter_html(raw)
            else:
                img_rel = f"/metshaf-qidus/{slug}/misloch/{ch}.png"
                ch_out_img_dir = book_dir / "misloch"
                ch_out_img_dir.mkdir(exist_ok=True)
                shutil.copy2(ch_img_src, ch_out_img_dir / f"{ch}.png")
                body_html = (
                    f'<div class="mq-scan">'
                    f'<img src="{img_rel}" alt="{html_lib.escape(geez)} {ch}" loading="lazy" />'
                    f'<p class="mq-scan-note">Scanned manuscript page — digitized text not yet available</p>'
                    f'</div>'
                )
            ch_url = public_path(f"/metshaf-qidus/{slug}/{ch}")
            ch_canonical = canonical_url(ch_url)
            prev_ch = f'<a href="{public_path(f"/metshaf-qidus/{slug}/{ch-1}")}">← {ch-1}</a>' if ch > 1 else ""
            next_ch = f'<a href="{public_path(f"/metshaf-qidus/{slug}/{ch+1}")}">{ch+1} →</a>' if ch < ch_count else ""
            pagination_links = ""
            if ch > 1:
                pagination_links += f'<link rel="prev" href="{canonical_url(f"/metshaf-qidus/{slug}/{ch-1}")}" />\n    '
            if ch < ch_count:
                pagination_links += f'<link rel="next" href="{canonical_url(f"/metshaf-qidus/{slug}/{ch+1}")}" />'
            ch_breadcrumb = _writing_crumbs(
                ("መጽሐፍ ቅዱስ", canonical_url("/metshaf-qidus")),
                (geez, canonical_url(f"/metshaf-qidus/{slug}")),
                (f"Ch. {ch}", ch_canonical),
            )
            ch_og = f"{CANONICAL_SITE_URL}/assets/og-metshaf-qidus-{slug}-{ch}.png"
            ch_html = render_template(
                tpl_chapter,
                title_tag=f"{geez} {ch} — {latin} | መጽሐፍ ቅዱስ | Esubalew Chekol",
                description=f"{geez} chapter {ch} ({english}) — Ethiopic Bible in Ge'ez script.",
                keywords=f"{geez}, {latin}, chapter {ch}, መጽሐፍ ቅዱስ, Ge'ez",
                og_title=f"{geez} {ch} — {latin}",
                og_description=f"{geez} chapter {ch} in Ge'ez",
                og_image=ch_og,
                og_image_alt=f"{geez} {ch} — መጽሐፍ ቅዱስ",
                canonical_url=ch_canonical,
                breadcrumb_json=ch_breadcrumb,
                geez_title=geez,
                latin_title=latin,
                english_title=english,
                chapter_num=str(ch),
                book_slug=slug,
                book_url=canonical_url(f"/metshaf-qidus/{slug}"),
                body_html=body_html,
                prev_chapter_link=prev_ch,
                next_chapter_link=next_ch,
                pagination_links=pagination_links,
                verse_numbering_note=" · verse numbers follow Ludolf" if slug == "psalmus" else "",
            )
            ch_dir = book_dir / str(ch)
            ch_dir.mkdir(exist_ok=True)
            (ch_dir / "index.html").write_text(ch_html, encoding="utf-8")
            all_pages.append({"url": ch_url, "title": f"{geez} {ch}", "slug": f"{slug}-{ch}"})
    print(f"✓ Built መጽሐፍ ቅዱስ: {len(books)} books, {len(all_pages)} total pages")
    return all_pages


def build_works_index(works: list[dict], section: str, config: dict):
    """Build index page for a works section (geez, getem, wegoch, medebil)."""
    if not works and not config.get("allow_empty"):
        return
    
    template = read_template("works-index.html")
    output_dir = OUTPUT / section
    output_dir.mkdir(exist_ok=True)
    show_dates = config.get("show_dates", False)
    if not works:
        list_html = config.get(
            "empty_html",
            '<div class="empty-state"><p>nothing here yet</p></div>\n',
        )
    else:
        list_html = '<ul class="works-list">\n'
        for work in works:
            title = work.get("title", work["slug"])
            transliterated = work.get("title_transliterated", "")
            trans_html = f'<span class="work-transliterated">{transliterated}</span>' if transliterated else ""
            date_html = ""
            if show_dates and work.get("date"):
                date_formatted = work.get("date_formatted", "")
                date_humanized = work.get("date_humanized", "")
                date_html = f'''
      <span class="work-date">
        <time datetime="{work["date"].strftime("%Y-%m-%d")}" title="{date_formatted}">{date_humanized}</time>
      </span>'''
            list_html += f'''  <li>
    <a href="{work["url"]}">
      <span class="work-title">{title}</span>
      {trans_html}{date_html}
    </a>
  </li>\n'''
        list_html += '</ul>\n'
        list_html += f'<p class="works-count">{len(works)} {config["count_label"]}</p>'

    section_url = canonical_url(f"/{section}")
    if config.get("writing_hub", True):
        breadcrumb = _writing_crumbs((config["title_ethiopic"], section_url))
    else:
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            (config["title_ethiopic"], section_url),
        ])
    breadcrumb_script = '<script type="application/ld+json">\n' + breadcrumb + '\n</script>'
    
    html = render_template(
        template,
        lang=config.get("lang", "am"),
        title=config["title"],
        title_tag=title_for_tag(config["title"]),
        title_ethiopic=config["title_ethiopic"],
        subtitle=config["subtitle"],
        description=config["description"],
        keywords=config["keywords"],
        og_title=config["og_title"],
        og_description=config["og_description"],
        og_image=f"{CANONICAL_SITE_URL}/assets/og-{section}.png",
        og_image_alt=config.get("og_image_alt", f"{config['title']} - Esubalew Chekol"),
        canonical_url=section_url,
        content=list_html,
        breadcrumb_script=breadcrumb_script,
        also_nav=config.get("also_nav", ""),
        writing_back='<p class="works-count"><a href="/writing/">← Writing</a></p>' if config.get("writing_hub", True) else "",
    )
    
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"✓ Built {section}/index.html")


# Old or guessable paths that should land on the real section (static redirect pages).
ROUTE_ALIASES = {
    "/bible": ("መጽሐፍ ቅዱስ: Ethiopic Bible", "/metshaf-qidus/"),
}


def build_route_aliases():
    """Write static redirect pages (meta refresh + canonical) for ROUTE_ALIASES."""
    for src, (title, dest) in ROUTE_ALIASES.items():
        alias_dir = OUTPUT / src.strip("/")
        alias_dir.mkdir(parents=True, exist_ok=True)
        (alias_dir / "index.html").write_text(
            _mezmur_redirect_html(title, dest), encoding="utf-8",
        )
    if ROUTE_ALIASES:
        print(f"✓ Built {len(ROUTE_ALIASES)} route alias redirect(s)")


def build_404():
    """Build the 404 page."""
    content_html = '''
        <section class="error-page">
            <h1>404</h1>
            <p>Page not found</p>
            <a href="/">← Back to home</a>
        </section>
    '''
    
    template = read_template("base.html")
    html = render_template(
        template,
        title="404 - Page Not Found",
        title_tag=title_for_tag("404 - Page Not Found"),
        description="Page not found",
        keywords="",
        og_title="404 - Page Not Found",
        og_description="The page you're looking for doesn't exist.",
        og_image=f"{CANONICAL_SITE_URL}/assets/og-404.png",
        og_image_alt="404 - Esubalew Chekol",
        og_type="website",
        canonical_url=f"{CANONICAL_SITE_URL}/404.html",
        content=content_html,
        robots_meta="noindex, nofollow",
        googlebot_meta="noindex, nofollow",
    )
    (OUTPUT / "404.html").write_text(html, encoding="utf-8")
    print("✓ Built 404.html")


def write_robots_txt():
    """Write robots.txt using CANONICAL_SITE_URL (no broad query-string disallow; canonical + redirects handle dupes)."""
    text = "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "Disallow: /404.html",
            "",
            f"Sitemap: {CANONICAL_SITE_URL}/sitemap.xml",
            "",
        ]
    )
    (OUTPUT / "robots.txt").write_text(text, encoding="utf-8")
    print("✓ Wrote robots.txt")


def copy_static():
    """Copy static assets."""
    css_out = OUTPUT / "css"
    css_out.mkdir(exist_ok=True)
    for css_file in CSS.glob("*.css"):
        shutil.copy(css_file, css_out / css_file.name)
    print("✓ Copied CSS files")
    assets_out = OUTPUT / "assets"
    if ASSETS.exists():
        shutil.copytree(ASSETS, assets_out, dirs_exist_ok=True)
        print("✓ Copied assets")
    cname = ROOT / "CNAME"
    if cname.exists():
        shutil.copy(cname, OUTPUT / "CNAME")
        print("✓ Copied CNAME")
    write_robots_txt()
    (OUTPUT / "ads.txt").write_text(
        "google.com, pub-8324796388482112, DIRECT, f08c47fec0942fa0\n",
        encoding="utf-8",
    )
    print("✓ Wrote ads.txt")
    blog_out = OUTPUT / "blog"
    blog_out.mkdir(exist_ok=True)
    for og_file in BLOG.glob("og-*.png"):
        shutil.copy(og_file, blog_out / og_file.name)
    for og_file in BLOG.glob("og-*.svg"):
        shutil.copy(og_file, blog_out / og_file.name)
    print("✓ Copied blog OG images")
    wegoch_misloch = CONTENT / "wegoch" / "misloch"
    if wegoch_misloch.exists():
        wegoch_out = OUTPUT / "wegoch" / "misloch"
        wegoch_out.mkdir(parents=True, exist_ok=True)
        for img_file in wegoch_misloch.glob("*"):
            if img_file.is_file():
                shutil.copy(img_file, wegoch_out / img_file.name)
        print("✓ Copied wegoch images")
    getem_misloch = CONTENT / "getem" / "misloch"
    if getem_misloch.exists():
        getem_out = OUTPUT / "getem" / "misloch"
        getem_out.mkdir(parents=True, exist_ok=True)
        for img_file in getem_misloch.glob("*"):
            if img_file.is_file():
                shutil.copy(img_file, getem_out / img_file.name)
        print("✓ Copied getem images")
    medebil_misloch = CONTENT / "medebil" / "misloch"
    if medebil_misloch.exists():
        medebil_out = OUTPUT / "medebil" / "misloch"
        medebil_out.mkdir(parents=True, exist_ok=True)
        for img_file in medebil_misloch.glob("*"):
            if img_file.is_file():
                shutil.copy(img_file, medebil_out / img_file.name)
        print("✓ Copied medebil images")
    geez_misloch = CONTENT / "geez" / "misloch"
    if geez_misloch.exists():
        geez_out = OUTPUT / "geez" / "misloch"
        geez_out.mkdir(parents=True, exist_ok=True)
        for img_file in geez_misloch.glob("*"):
            if img_file.is_file():
                shutil.copy(img_file, geez_out / img_file.name)
        print("✓ Copied geez images")
    js_src = SRC / "js"
    if js_src.exists():
        js_out = OUTPUT / "js"
        js_out.mkdir(exist_ok=True)
        for js_file in js_src.glob("*.js"):
            shutil.copy(js_file, js_out / js_file.name)
        print("✓ Copied JS files")
    fidel_assets = SRC / "assets" / "fidel"
    if fidel_assets.exists():
        fidel_out = OUTPUT / "assets" / "fidel"
        shutil.copytree(fidel_assets, fidel_out, dirs_exist_ok=True)
        print("✓ Copied fidel assets")
    fidel_audio = SRC / "assets" / "audio" / "fidel"
    if fidel_audio.exists():
        audio_out = OUTPUT / "assets" / "audio" / "fidel"
        audio_out.mkdir(parents=True, exist_ok=True)
        for mp3 in fidel_audio.glob("*.mp3"):
            shutil.copy(mp3, audio_out / mp3.name)
        print("✓ Copied fidel audio")


def _file_lastmod(path: Path) -> str:
    """Get file modification date as YYYY-MM-DD string."""
    if path.exists():
        return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
    return datetime.now().strftime("%Y-%m-%d")


def _content_lastmod(section: str, slug: str, extensions: tuple = (".md",)) -> str:
    """Get lastmod for a content file by section/slug."""
    for ext in extensions:
        p = CONTENT / section / f"{slug}{ext}"
        if p.exists():
            return _file_lastmod(p)
    return datetime.now().strftime("%Y-%m-%d")


def _latest_lastmod(*paths: Path) -> str:
    """Get the latest modification date among the provided existing paths."""
    existing = [datetime.fromtimestamp(path.stat().st_mtime) for path in paths if path.exists()]
    if not existing:
        return datetime.now().strftime("%Y-%m-%d")
    return max(existing).strftime("%Y-%m-%d")


def _write_urlset(filename: str, entries: list[tuple[str, str, str, str]]):
    """Write a single <urlset> sitemap file."""
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for loc, priority, lastmod, changefreq in entries:
        xml += f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lastmod}</lastmod>\n    <changefreq>{changefreq}</changefreq>\n    <priority>{priority}</priority>\n  </url>\n'
    xml += '</urlset>'
    (OUTPUT / filename).write_text(xml, encoding="utf-8")


def generate_sitemap(posts: list[dict], wegs: list[dict], poems: list[dict], geez_pages: list[dict], misbak_pages: list[dict], cs_articles: list[dict], himamat_built: bool = False, kidase_pages: list[dict] = None, tselote_negih_pages: list[dict] = None, metshaf_qidus_pages: list[dict] = None, mezmur_pages: list[dict] = None, metsehaf_pages: list[dict] = None, medebil: list[dict] = None):
    """Generate a sitemap index with per-section sitemaps for better crawl efficiency."""
    today = datetime.now().strftime("%Y-%m-%d")
    home_mod = _file_lastmod(CONTENT / "index.md")
    sub_sitemaps: list[tuple[str, str]] = []

    # --- Main pages ---
    main_entries = [
        (CANONICAL_SITE_URL, "1.0", home_mod, "weekly"),
        (canonical_url("/contributions"), "0.8", _latest_lastmod(CONTENT / "contributions.md", DATA / "merged_prs.json"), "daily"),
        (canonical_url("/projects"), "0.8", _file_lastmod(CONTENT / "projects.md"), "monthly"),
        (canonical_url("/resume"), "0.7", _file_lastmod(CONTENT / "resume.md"), "monthly"),
        (canonical_url("/work-with-me"), "0.85", _file_lastmod(CONTENT / "work-with-me.md"), "monthly"),
        (canonical_url("/adera"), "0.8", _file_lastmod(CONTENT / "adera.md"), "monthly"),
        (canonical_url("/links"), "0.6", _file_lastmod(CONTENT / "links.md"), "monthly"),
        (canonical_url("/writing"), "0.85", _file_lastmod(CONTENT / "writing.md"), "weekly"),
        (canonical_url("/fidel"), "0.75", _file_lastmod(DATA / "fidel.json"), "monthly"),
    ]
    if himamat_built:
        main_entries.append((canonical_url("/himamat"), "0.7", _file_lastmod(CONTENT / "himamat" / "body.txt"), "yearly"))
    _write_urlset("sitemap-main.xml", main_entries)
    sub_sitemaps.append(("sitemap-main.xml", today))

    # --- Blog ---
    blog_entries = [(canonical_url("/blog"), "0.9", today, "weekly")]
    all_tags = extract_all_tags(posts)
    if all_tags:
        blog_entries.append((canonical_url("/blog/tags"), "0.5", today, "monthly"))
        for tag in sorted(all_tags.keys()):
            if len(all_tags[tag]) < MIN_INDEXABLE_TAG_POSTS:
                continue  # thin single-post tag pages are noindex, so keep them out of the sitemap
            slug = re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')
            blog_entries.append((canonical_url(f"/blog/tags/{slug}"), "0.5", today, "monthly"))
    for post in posts:
        blog_entries.append((canonical_url(post["url"]), "0.6", post["date_str"], "yearly"))
    _write_urlset("sitemap-blog.xml", blog_entries)
    sub_sitemaps.append(("sitemap-blog.xml", today))

    # --- Ethiopic literature (writing hub + wegoch, getem, geez, misbak, kidase, tselote-negih) ---
    lit_entries = [
        (canonical_url("/writing"), "0.85", _file_lastmod(CONTENT / "writing.md"), "weekly"),
    ]
    if wegs:
        lit_entries.append((canonical_url("/wegoch"), "0.7", today, "monthly"))
        for weg in wegs:
            lit_entries.append((canonical_url(weg["url"]), "0.6", weg["date"].strftime("%Y-%m-%d"), "yearly"))
    if poems:
        lit_entries.append((canonical_url("/getem"), "0.7", today, "monthly"))
        for poem in poems:
            lit_entries.append((canonical_url(poem["url"]), "0.6", poem["date"].strftime("%Y-%m-%d"), "yearly"))
    lit_entries.append((canonical_url("/medebil"), "0.7", today, "monthly"))
    if medebil:
        for note in medebil:
            lit_entries.append((canonical_url(note["url"]), "0.6", note["date"].strftime("%Y-%m-%d"), "yearly"))
    if geez_pages:
        lit_entries.append((canonical_url("/geez"), "0.8", today, "monthly"))
        for geez in geez_pages:
            slug = geez.get("slug", "")
            lit_entries.append((canonical_url(geez["url"]), "0.8", _content_lastmod("geez", slug), "yearly"))
    if misbak_pages:
        lit_entries.append((canonical_url("/misbak"), "0.8", today, "monthly"))
        for misbak in misbak_pages:
            slug = misbak.get("slug", "")
            lit_entries.append((canonical_url(misbak["url"]), "0.8", _content_lastmod("misbak", slug), "yearly"))
    if kidase_pages:
        kidase_mod = _file_lastmod(CONTENT / "kidase" / "list.json")
        lit_entries.append((canonical_url("/kidase"), "0.7", kidase_mod, "monthly"))
        for k in kidase_pages:
            slug = k.get("slug", "")
            lit_entries.append((canonical_url(k["url"]), "0.7", _content_lastmod("kidase", slug, (".txt",)), "yearly"))
    if tselote_negih_pages:
        tn_mod = _file_lastmod(CONTENT / "tselote-negih" / "list.json")
        lit_entries.append((canonical_url("/tselote-negih"), "0.7", tn_mod, "monthly"))
        for s in tselote_negih_pages:
            slug = s.get("slug", "")
            lit_entries.append((canonical_url(s["url"]), "0.7", _content_lastmod("tselote-negih", slug, (".txt",)), "yearly"))
    if metsehaf_pages:
        ms_mod = _file_lastmod(CONTENT / "metsehaf" / "list.json")
        lit_entries.append((canonical_url("/metsehaf"), "0.7", ms_mod, "monthly"))
        for book in metsehaf_pages:
            slug = book.get("slug", "")
            lit_entries.append((canonical_url(book["url"]), "0.6", _content_lastmod("metsehaf", slug, (".txt",)), "yearly"))
    if lit_entries:
        _write_urlset("sitemap-literature.xml", lit_entries)
        sub_sitemaps.append(("sitemap-literature.xml", today))

    # --- CS articles ---
    if cs_articles:
        cs_entries = [(canonical_url("/cs"), "0.8", today, "monthly")]
        for article in cs_articles:
            if article.get("duplicate_of_blog"):
                continue  # canonical is the /blog/ copy, so keep it out of this sitemap
            cs_entries.append((canonical_url(article["url"]), "0.7", article["date"].strftime("%Y-%m-%d"), "yearly"))
        _write_urlset("sitemap-cs.xml", cs_entries)
        sub_sitemaps.append(("sitemap-cs.xml", today))

    # --- Metshaf Qidus (biggest section — its own sitemap) ---
    if metshaf_qidus_pages:
        mq_mod = _file_lastmod(CONTENT / "metshaf-qidus" / "list.json")
        mq_entries = [(canonical_url("/metshaf-qidus"), "0.9", mq_mod, "monthly")]
        mq_base = CONTENT / "metshaf-qidus"
        for mq in metshaf_qidus_pages:
            slug = mq.get("slug", "")
            parts = slug.split("-", 1)
            if parts[0].isdigit() and len(parts) > 1:
                book_slug = slug.rsplit("-", 1)[0] if "-" in slug else slug
                ch = slug.rsplit("-", 1)[1] if "-" in slug else ""
                ch_file = mq_base / book_slug / f"{ch}.txt"
                ch_img = mq_base / book_slug / "misloch" / f"{ch}.png"
                mod = _file_lastmod(ch_file) if ch_file.exists() else (_file_lastmod(ch_img) if ch_img.exists() else mq_mod)
            else:
                book_dir = mq_base / slug
                mod = _file_lastmod(book_dir) if book_dir.exists() else mq_mod
            mq_entries.append((canonical_url(mq["url"]), "0.7", mod, "yearly"))
        _write_urlset("sitemap-metshaf-qidus.xml", mq_entries)
        sub_sitemaps.append(("sitemap-metshaf-qidus.xml", today))

    if mezmur_pages:
        mz_entries = [(canonical_url("/mezmur"), "0.7", today, "monthly")]
        for m in mezmur_pages:
            mz_entries.append((canonical_url(m["url"]), "0.6", today, "yearly"))
        _write_urlset("sitemap-mezmur.xml", mz_entries)
        sub_sitemaps.append(("sitemap-mezmur.xml", today))


    # --- Sitemap Index ---
    index_xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    index_xml += '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for fname, lastmod in sub_sitemaps:
        index_xml += f'  <sitemap>\n    <loc>{CANONICAL_SITE_URL}/{fname}</loc>\n    <lastmod>{lastmod}</lastmod>\n  </sitemap>\n'
    index_xml += '</sitemapindex>'
    (OUTPUT / "sitemap.xml").write_text(index_xml, encoding="utf-8")
    total = sum(1 for f, _ in sub_sitemaps for _ in [1])
    print(f"✓ Generated sitemap index ({len(sub_sitemaps)} sitemaps)")


def generate_og_images():
    """Try to generate OG images for blog posts without them."""
    try:
        import sys
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from scripts.generate_og_images import main as og_main
        print("Generating OG images...")
        og_main()
    except ImportError as e:
        print(f"OG generation skipped (missing dependency: {e})")
    except Exception as e:
        print(f"OG generation failed: {e}")


def main():
    """Build the site."""
    print("\nBuilding site...\n")
    if SITE_URL != "https://esubalew.et":
        print(f"  SITE_URL = {SITE_URL} (assets) | CANONICAL_SITE_URL = {CANONICAL_SITE_URL} (SEO)\n")
    generate_og_images()
    print()
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir()
    posts = get_blog_posts()
    print(f"Found {len(posts)} blog posts\n")
    build_home(posts)
    build_blog_index(posts)
    build_blog_posts(posts)
    build_blog_tag_pages(posts)
    build_contributions()
    build_projects()
    build_resume()
    build_work_with_me()
    build_search_page(posts)
    build_adera()
    build_links()
    build_writing()
    build_fidel()
    wegs = build_wegoch()
    poems = build_getem()
    medebil = build_medebil()
    notes_stub = OUTPUT / "notes"
    notes_stub.mkdir(exist_ok=True)
    notes_canonical = canonical_url("/medebil")
    notes_image = absolute_canonical("/assets/og-medebil.png")
    (notes_stub / "index.html").write_text(
        '<!DOCTYPE html><html lang="am"><head>'
        '<meta charset="utf-8">'
        '<title>Medebil – Poems by others | Esubalew Chekol</title>'
        f'<meta name="description" content="Redirect to the canonical page: {notes_canonical}">'
        f'<link rel="canonical" href="{notes_canonical}">'
        f'<meta property="og:url" content="{notes_canonical}">'
        f'<meta property="og:image" content="{notes_image}">'
        f'<meta name="twitter:image" content="{notes_image}">'
        '<meta name="robots" content="noindex, follow">'
        '<meta http-equiv="refresh" content="0;url=/medebil/">'
        '</head><body>'
        '<p><a href="/medebil/">መድብል</a></p></body></html>\n',
        encoding='utf-8',
    )
    geez_pages = build_geez()
    misbak_pages = build_misbak()
    mezmur_pages = build_mezmur()
    himamat_built = build_himamat()
    kidase_pages = build_kidase()
    tselote_negih_pages = build_tselote_negih()
    metsehaf_pages = build_metsehaf()
    cs_articles = build_cs()
    metshaf_qidus_pages = build_metshaf_qidus()
    build_works_index(wegs, "wegoch", {
        "lang": "am",
        "title": "ወጎች – Amharic Short Stories",
        "title_ethiopic": "ወጎች",
        "subtitle": "Short stories and reflections in Amharic by Esubalew Chekol",
        "description": "ወጎች (Wegs) – a collection of Ethiopian short stories and personal reflections written in Amharic by Esubalew Chekol. Themes of culture, identity, and modern Ethiopian life.",
        "keywords": "ወግ, ወጎች, Amharic stories, Ethiopian short stories, Ethiopian literature, Amharic writing, Esubalew Chekol, weg, wegs",
        "og_title": "ወጎች – Amharic Short Stories | Esubalew Chekol",
        "og_description": "Ethiopian short stories and reflections in Amharic.",
        "count_label": "ወጎች",
        "show_dates": True,
    })
    
    build_works_index(poems, "getem", {
        "lang": "am",
        "title": "ግጥሞች – Amharic Poems",
        "title_ethiopic": "ግጥሞች",
        "subtitle": "Poetry in Amharic by Esubalew Chekol",
        "description": "ግጥሞች (Getem) – Amharic poems on love, identity, faith, and Ethiopian life by Esubalew Chekol. Original Ethiopian poetry in Amharic script.",
        "keywords": "ግጥም, ግጥሞች, Amharic poetry, Ethiopian poetry, Amharic poems, getem, Esubalew Chekol, Ethiopian poet",
        "og_title": "ግጥሞች – Amharic Poems | Esubalew Chekol",
        "og_description": "Original Amharic poems on love, faith, and Ethiopian life.",
        "count_label": "ግጥሞች",
        "show_dates": True,
        "also_nav": _also_read_nav("/medebil/", "የሌሎች ደራሲያን ግጥሞችን", after="እዚህ ይመልከቱ"),
    })

    build_works_index(medebil, "medebil", {
        "lang": "am",
        "title": "መድብል – Poems by others",
        "title_ethiopic": "መድብል",
        "subtitle": "የውብ ግጥሞች ስብስብ",
        "description": "መድብል — Amharic poems by other writers, collected here.",
        "keywords": "መድብል, Amharic poetry anthology, Ethiopian poems, ከበደ ሚካኤል, Esubalew Chekol",
        "og_title": "መድብል – Poems by others | Esubalew Chekol",
        "og_description": "Poems by other writers I collect.",
        "count_label": "ሥራዎች",
        "show_dates": True,
        "allow_empty": True,
        "also_nav": _also_read_nav("/getem/", "የኔን ግጥሞች", after="እዚህ ይመልከቱ"),
    })
    
    build_works_index(geez_pages, "geez", {
        "lang": "gez",
        "title": "ግእዝ – Ge'ez Qine & Sacred Texts",
        "title_ethiopic": "ግእዝ",
        "subtitle": "Ethiopian Orthodox qine (ቅኔ), hymns, and liturgical poetry in Ge'ez with Amharic translation",
        "description": "ግእዝ (Ge'ez) – Ethiopian Orthodox qine (ቅኔ), sacred hymns, and liturgical poetry in the classical Ge'ez language. Each text includes Amharic translation and references.",
        "keywords": "ግእዝ, Ge'ez, ቅኔ, qine, Ethiopian Orthodox, sacred texts, liturgy, Ethiopic, Ge'ez poetry, Ge'ez hymns, Ethiopian church poetry, Amharic translation",
        "og_title": "ግእዝ – Ge'ez Qine & Sacred Texts | Esubalew Chekol",
        "og_description": "Ge'ez qine, hymns, and sacred verses with Amharic translations.",
        "count_label": "ቅኔዎች",
        "also_nav": _also_read_nav("/mezmur/", "መዝሙር", after="እዚህም ይገኛል"),
    })
    
    build_mezmur_index(mezmur_pages)

    build_works_index(misbak_pages, "misbak", {
        "lang": "am",
        "title": "ምስባክ – Responsorial Psalms in Ge'ez",
        "title_ethiopic": "ምስባክ",
        "subtitle": "Responsorial psalms (ምስባክ) from መዝሙረ ዳዊት in Ge'ez with Amharic translation",
        "description": "ምስባክ (Misbak) – Ethiopian Orthodox Tewahedo responsorial psalms from the Psalms of David (መዝሙረ ዳዊት) in Ge'ez script with Amharic translation and commentary.",
        "keywords": "ምስባክ, Misbak, መዝሙረ ዳዊት, Psalms of David, Ethiopian Orthodox, Ge'ez, Amharic, responsorial psalms, EOTC, Tewahedo",
        "og_title": "ምስባክ – Misbak | Esubalew Chekol",
        "og_description": "Ethiopian Orthodox responsorial psalms in Ge'ez with Amharic translation.",
        "count_label": "ምስባኮች",
    })
    
    build_works_index(cs_articles, "cs", {
        "writing_hub": False,
        "lang": "en",
        "title": "CS – Computer Science Articles",
        "title_ethiopic": "CS",
        "subtitle": "Technical articles, software reviews, and programming explorations by Esubalew Chekol",
        "description": "Computer Science articles by Esubalew Chekol: FuncScript analysis, programming language reviews, and software engineering explorations.",
        "keywords": "Computer Science articles, FuncScript, programming languages, software engineering, code review, technical writing, Esubalew Chekol",
        "og_title": "CS Articles | Esubalew Chekol",
        "og_description": "Technical articles on programming languages, software engineering, and CS explorations.",
        "count_label": "articles",
        "show_dates": True,
    })
    
    build_route_aliases()
    build_404()
    print()
    copy_static()
    generate_sitemap(posts, wegs, poems, geez_pages, misbak_pages, cs_articles, himamat_built, kidase_pages, tselote_negih_pages, metshaf_qidus_pages, mezmur_pages, metsehaf_pages, medebil)
    
    print("\nSite built successfully!")
    print(f"   Output: {OUTPUT}\n")


if __name__ == "__main__":
    main()

