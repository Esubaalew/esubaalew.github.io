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

SITE_URL = os.environ.get("SITE_URL", "https://esubalew.dev").rstrip("/")
CANONICAL_SITE_URL = os.environ.get("CANONICAL_SITE_URL", SITE_URL).rstrip("/")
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
    kwargs.setdefault("favicon_url", f"{SITE_URL}/assets/favicon.png")
    kwargs.setdefault("apple_touch_icon_url", f"{SITE_URL}/assets/apple-touch-icon.png")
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
        "alternateName": ["Esubalew", "esubalew.dev"],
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


def build_home(posts: list[dict]):
    """Build the home page."""
    index_content = (CONTENT / "index.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(index_content)
    
    post_list_html = '<ul class="post-list">\n'
    current_year = None
    for post in posts[:10]:
        year_html = ""
        if post["year"] != current_year:
            current_year = post["year"]
            year_html = f'<span class="year">{current_year}</span>'
        else:
            year_html = '<span class="year"></span>'
        
        post_list_html += f'''    <li>
        {year_html}
        <span class="title"><a href="{post["url"]}">{post["title"]}</a></span>
    </li>\n'''
    post_list_html += '</ul>'
    intro_html = render_markdown(body)
    
    hero_title = meta.get("hero_title") or meta.get("title", "Esubalew Chekol")
    hero_subtitle = meta.get("subtitle", "Software Engineer & MSc AI Student")
    
    content_html = f'''
        <section class="intro">
            <h1>{html_lib.escape(hero_title)}</h1>
            <p class="subtitle">{html_lib.escape(hero_subtitle)}</p>
            {intro_html}
        </section>
        
        <section>
            <h2 class="section-header">Latest Posts</h2>
            {post_list_html}
            <p><a href="/blog/">All posts</a> · <a href="/blog/tags/">Browse by topic</a></p>
        </section>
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
        og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
        og_image_alt=meta.get("og_image_alt", "Esubalew Chekol - Software Engineer & AI Researcher"),
        og_type=meta.get("og_type", "website"),
        canonical_url=CANONICAL_SITE_URL,
        content=content_html,
        website_schema_script='<script type="application/ld+json">\n' + website_schema_json() + '\n</script>',
    )
    
    (OUTPUT / "index.html").write_text(html, encoding="utf-8")
    print("✓ Built index.html")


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

        post_list_html += f'''    <li>
        {year_html}
        <span class="title"><a href="{post["url"]}">{post["title"]}</a></span>
    </li>\n'''
    post_list_html += '</ul>'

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
            <p class="blog-intro">Technical writing by Esubalew Chekol — software engineer in <strong>Addis Ababa</strong>, <strong>Rust</strong>, <strong>Python</strong>, <strong>AI/ML</strong>, and shipping real systems.</p>
            {post_list_html}
        </section>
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
        og_image=f"{SITE_URL}/assets/og-blog.png",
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
            og_image=f"{SITE_URL}/assets/og-blog.png",
            og_image_alt=f"{tag} Articles | Esubalew Chekol",
            og_type="website",
            canonical_url=tag_url,
            content=content_html,
            website_schema_script=extra_schema,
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
        og_image=f"{SITE_URL}/assets/og-blog.png",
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
            og_image=f"{SITE_URL}{post['meta'].get('og:image', '/assets/og-blog.png')}",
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


def build_projects():
    """Build the projects page."""
    content = (CONTENT / "projects.md").read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)
    
    body_html = render_markdown(body)
    
    content_html = f'''
        <section>
            <h1 class="section-header">Projects</h1>
            <div class="projects-content">
                {body_html}
            </div>
        </section>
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
        og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-projects.png')}",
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
        og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-resume.png')}",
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
        og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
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
    og_image = f"{SITE_URL}/assets/og-fidel.png"
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("Links", canonical_url("/links")),
        ("ፊደል", page_url),
    ])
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
        og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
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
    og_image = f"{SITE_URL}{meta.get('og_image', '/assets/adera-cover.jpg')}"
    description = meta.get("description", "")
    breadcrumb = breadcrumb_json_list(
        [("Home", CANONICAL_SITE_URL), ("Adera", page_url)]
    )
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
        og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-projects.png')}",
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
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("Wegoch", canonical_url("/wegoch")),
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
            og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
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
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("Poems", canonical_url("/getem")),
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
            og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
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


def _mezmur_repeat_to_geez(text: str) -> str:
    """Replace (2), (3) etc. in mezmur lyrics with styled Ge'ez numeral superscripts."""
    def _replace_repeat(m):
        n = int(m.group(1))
        geez = _int_to_geez_numeral(n)
        return (
            f'<span class="mezmur-repeat">'
            f'<sup class="mezmur-repeat-geez" aria-label="×{n}">{geez}</sup>'
            f'</span>'
        )
    return re.sub(r'\((\d+)\)', _replace_repeat, text)


def build_mezmur():
    """Build all mezmur (Orthodox Tewahedo hymn lyrics) pages."""
    mezmur_dir = CONTENT / "mezmur"
    if not mezmur_dir.exists():
        return []

    works = []
    template = read_template("mezmur.html")
    output_base = OUTPUT / "mezmur"
    output_base.mkdir(exist_ok=True)

    for md_file in sorted(mezmur_dir.glob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(content)

        slug = md_file.stem
        url = public_path(f"/mezmur/{slug}")

        content_html = render_markdown(body)
        content_html = _mezmur_repeat_to_geez(content_html)
        title = meta.get("title", slug.replace("-", " ").title())
        canonical = canonical_url(url)
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("መዝሙር", canonical_url("/mezmur")),
            (title, canonical),
        ])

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
        artist_section = ""
        if artist:
            artist_section = f'<div class="mezmur-artist"><span class="mezmur-artist-label">ዘማሪ</span> {html_lib.escape(artist)}</div>'

        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title, " - መዝሙር | Esubalew Chekol"),
            description=meta.get("description", ""),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og_title", meta.get("title", "")),
            og_description=meta.get("og_description", meta.get("description", "")),
            og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og_image_alt", f"{title} - መዝሙር | Esubalew Chekol"),
            canonical_url=canonical,
            content=content_html,
            image_top_section=image_top_section,
            image_bottom_section=image_bottom_section,
            artist_section=artist_section,
            breadcrumb_json=breadcrumb,
        )

        work_dir = output_base / slug
        work_dir.mkdir(exist_ok=True)
        (work_dir / "index.html").write_text(html, encoding="utf-8")

        works.append({
            "title": title,
            "url": url,
            "slug": slug,
            "type": "mezmur",
        })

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
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("ምስባክ", canonical_url("/misbak")),
            (title, canonical),
        ])
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title, " - ምስባክ | Esubalew Chekol"),
            title_transliterated=meta.get("title_transliterated", ""),
            description=meta.get("description", ""),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og:title", meta.get("title", "")),
            og_description=meta.get("og:description", meta.get("description", "")),
            og_image=f"{SITE_URL}{meta.get('og:image', '/assets/og-image.png')}",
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
        escaped = html_lib.escape(text)
        return '<section class="kidase-section"><div class="kidase-section-text">' + escaped + "</div></section>"
    out = []
    for role, role_label, section_lines in sections:
        block = "\n".join(section_lines).strip()
        if not block:
            continue
        escaped = html_lib.escape(block)
        role_label_html = f'<span class="kidase-section-label">{html_lib.escape(role_label)}</span>' if role_label else ""
        out.append(
            f'<section class="kidase-section kidase-role" data-role="{html_lib.escape(role)}">'
            f'{role_label_html}'
            f'<div class="kidase-section-text">{escaped}</div></section>'
        )
    return "\n".join(out)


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
    breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("ህማማት", canonical),
    ])
    html = render_template(
        template,
        title=title,
        title_tag=f"{title} - ዕለተ ዐርብ ስቅለት | Esubalew Chekol",
        subtitle=subtitle,
        description="ህማማት – ዕለተ ዐርብ ስቅለት (Friday Siklet) liturgy in Ge'ez and Amharic, Ethiopian Orthodox Tewahedo Church.",
        keywords="ህማማት, ዕለተ ዐርብ ስቅለት, Siklet, Ethiopian Easter, Ehud, EOTC, liturgy",
        og_title=f"{title} - ዕለተ ዐርብ ስቅለት",
        og_description=subtitle,
        og_image=f"{SITE_URL}/assets/og-himamat.png",
        canonical_url=canonical,
        body_text=body_text,
        breadcrumb_json=breadcrumb,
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
    kidase_breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("ቅዳሴ", canonical_url("/kidase")),
    ])
    html_index = render_template(
        template_index,
        title_tag="ቅዳሴ | Kidase | Esubalew Chekol",
        title_ethiopic="ቅዳሴ",
        subtitle="ሥርዓተ ቅዳሴና ፍሬ ቅዳሴዎች በአንድ ላይ። Ge'ez liturgy anaphoras.",
        description="Ethiopian Orthodox Tewahedo Kidase – liturgy anaphoras (ቅዳሴ) in Ge'ez from mytewahdo.org.",
        keywords="ቅዳሴ, Kidase, liturgy, Ethiopian Orthodox, Ge'ez, mytewahdo",
        og_title="ቅዳሴ | Kidase | Esubalew Chekol",
        og_description="ሥርዓተ ቅዳሴና ፍሬ ቅዳሴዎች።",
        og_image=f"{SITE_URL}/assets/og-kidase.png",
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
        if body_file.exists():
            raw_body = body_file.read_text(encoding="utf-8")
            body_html = parse_kidase_content(raw_body)
            if not body_html.strip():
                body_html = placeholder
        else:
            body_html = placeholder
        url = public_path(f"/kidase/{slug}")
        canonical = canonical_url(url)
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("ቅዳሴ", canonical_url("/kidase")),
            (title, canonical),
        ])
        og_image_path = f"{SITE_URL}/assets/og-kidase-{slug}.png"
        html = render_template(
            template_item,
            title=title,
            title_tag=f"{title} | ቅዳሴ | Esubalew Chekol",
            description=f"{title} – ቅዳሴ from Ethiopian Orthodox Tewahedo liturgy.",
            keywords="ቅዳሴ, Ge'ez, liturgy, Ethiopian Orthodox",
            og_title=f"{title} – ቅዳሴ | Kidase | Esubalew Chekol",
            og_description=f"{title} – Ge'ez liturgy (ቅዳሴ) from Ethiopian Orthodox Tewahedo.",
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
    tselote_breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("ጸሎተ ነግህ", canonical_url("/tselote-negih")),
    ])
    html_index = render_template(
        template_index,
        title_tag="ጸሎተ ነግህ | Esubalew Chekol",
        title_ethiopic="ጸሎተ ነግህ",
        subtitle="",
        description="ጸሎተ ነግህ (Prayer of the Covenant): daily morning service of prayer and supplication based on the promises of mercy given by Christ to humanity and to the saints; a time of repentance and protection. Ethiopian Orthodox Tewahedo.",
        keywords="ጸሎተ ነግህ, Kidan, Covenant, Ethiopian Orthodox, Ge'ez, prayers",
        og_title="ጸሎተ ነግህ | Esubalew Chekol",
        og_description="ጸሎተ ነግህ – Prayer of the Covenant: daily morning service of prayer and supplication.",
        og_image=f"{SITE_URL}/assets/og-tselote-negih.png",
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
            raw_body = body_file.read_text(encoding="utf-8")
            raw_lines = raw_body.split("\n")
            skip_first_title = True
            cleaned_lines = []
            for ln in raw_lines:
                s = ln.strip()
                if skip_first_title and s and not re.match(r"^\d+$", s):
                    skip_first_title = False
                    continue
                cleaned_lines.append(ln)
            raw_body = "\n".join(cleaned_lines)
            body_html = parse_kidase_content(raw_body)
            body_html = body_html.replace("kidase-section", "tselote-negih-section").replace("kidase-section-text", "tselote-negih-section-text").replace("kidase-section-label", "tselote-negih-section-label")
            if not body_html.strip():
                body_html = placeholder
        else:
            body_html = placeholder
        url = public_path(f"/tselote-negih/{slug}")
        canonical = canonical_url(url)
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("ጸሎተ ነግህ", canonical_url("/tselote-negih")),
            (title, canonical),
        ])
        html = render_template(
            template_item,
            title=title,
            title_tag=f"{title} | ጸሎተ ነግህ | Esubalew Chekol",
            description=f"{title} – ጸሎተ ነግህ (Prayer of the Covenant), Ethiopian Orthodox Tewahedo.",
            keywords="ጸሎተ ነግህ, Ge'ez, Ethiopian Orthodox",
            og_title=f"{title} – ጸሎተ ነግህ | Esubalew Chekol",
            og_description=f"{title} – ጸሎተ ነግህ (Prayer of the Covenant).",
            og_image=f"{SITE_URL}/assets/og-tselote-negih-{slug}.png",
            og_image_alt=f"{title} – ጸሎተ ነግህ | Esubalew Chekol",
            canonical_url=canonical,
            body_html=body_html,
            breadcrumb_json=breadcrumb,
        )
        (output_base / slug).mkdir(exist_ok=True)
        (output_base / slug / "index.html").write_text(html, encoding="utf-8")
        pages.append({"url": url, "title": title, "slug": slug})
    print(f"✓ Built ጸሎተ ነግህ: list + {len(pages)} pages")
    return pages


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
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("Ge'ez", canonical_url("/geez")),
            (title, canonical),
        ])
        html = render_template(
            template,
            title=title,
            title_tag=title_for_tag(title, " - ግእዝ | Esubalew Chekol"),
            title_transliterated=meta.get("title_transliterated", ""),
            description=meta.get("description", ""),
            keywords=meta.get("keywords", ""),
            og_title=meta.get("og:title", meta.get("title", "")),
            og_description=meta.get("og:description", meta.get("description", "")),
            og_image=f"{SITE_URL}{meta.get('og:image', '/assets/og-image.png')}",
            og_image_alt=meta.get("og:image:alt", f"{title} - Ge'ez | Esubalew Chekol"),
            canonical_url=canonical,
            geez_text=geez_text_html,
            image_section=image_section,
            meaning_section=meaning_section,
            reference_section=reference_section,
            memorial_section=memorial_section,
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
        canonical = canonical_url(url)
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
            og_image=f"{SITE_URL}{meta.get('og_image', '/assets/og-image.png')}",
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
    mq_breadcrumb = breadcrumb_json_list([
        ("Home", CANONICAL_SITE_URL),
        ("መጽሐፍ ቅዱስ", canonical_url("/metshaf-qidus")),
    ])
    html_out = render_template(
        tpl_index,
        title_tag="መጽሐፍ ቅዱስ — Ethiopic Bible | Esubalew Chekol",
        title_ethiopic="መጽሐፍ ቅዱስ",
        subtitle="Ethiopic Bible in Ge'ez — Biblia Veteris Testamenti Aethiopica",
        description="መጽሐፍ ቅዱስ — the complete Ethiopic Bible in Ge'ez script. Digitized from Dillmann et al., preserved for accessibility.",
        keywords="መጽሐፍ ቅዱስ, Ethiopic Bible, Ge'ez, Ethiopian Orthodox, Biblia Aethiopica, ኦሪት, መዝሙራት",
        og_title="መጽሐፍ ቅዱስ — Ethiopic Bible",
        og_description="The complete Ethiopic Bible in Ge'ez script",
        og_image=f"{SITE_URL}/assets/og-metshaf-qidus.png",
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
        breadcrumb = breadcrumb_json_list([
            ("Home", CANONICAL_SITE_URL),
            ("መጽሐፍ ቅዱስ", canonical_url("/metshaf-qidus")),
            (geez, canonical),
        ])
        book_og = f"{SITE_URL}/assets/og-metshaf-qidus-{slug}.png"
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
            ch_breadcrumb = breadcrumb_json_list([
                ("Home", CANONICAL_SITE_URL),
                ("መጽሐፍ ቅዱስ", canonical_url("/metshaf-qidus")),
                (geez, canonical_url(f"/metshaf-qidus/{slug}")),
                (f"Ch. {ch}", ch_canonical),
            ])
            ch_og = f"{SITE_URL}/assets/og-metshaf-qidus-{slug}-{ch}.png"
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
    """Build index page for a works section (geez, getem, wegoch)."""
    if not works:
        return
    
    template = read_template("works-index.html")
    output_dir = OUTPUT / section
    output_dir.mkdir(exist_ok=True)
    show_dates = config.get("show_dates", False)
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
        og_image=f"{SITE_URL}/assets/og-{section}.png",
        og_image_alt=config.get("og_image_alt", f"{config['title']} - Esubalew Chekol"),
        canonical_url=section_url,
        content=list_html,
        breadcrumb_script=breadcrumb_script,
    )
    
    (output_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"✓ Built {section}/index.html")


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
        og_image=f"{SITE_URL}/assets/og-404.png",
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


def generate_sitemap(posts: list[dict], wegs: list[dict], poems: list[dict], geez_pages: list[dict], misbak_pages: list[dict], cs_articles: list[dict], himamat_built: bool = False, kidase_pages: list[dict] = None, tselote_negih_pages: list[dict] = None, metshaf_qidus_pages: list[dict] = None, mezmur_pages: list[dict] = None):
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
        (canonical_url("/fidel"), "0.75", _file_lastmod(DATA / "fidel.json"), "monthly"),
    ]
    if himamat_built:
        main_entries.append((canonical_url("/himamat"), "0.7", _file_lastmod(CONTENT / "himamat.txt"), "yearly"))
    _write_urlset("sitemap-main.xml", main_entries)
    sub_sitemaps.append(("sitemap-main.xml", today))

    # --- Blog ---
    blog_entries = [(canonical_url("/blog"), "0.9", today, "weekly")]
    all_tags = extract_all_tags(posts)
    if all_tags:
        blog_entries.append((canonical_url("/blog/tags"), "0.5", today, "monthly"))
        for tag in sorted(all_tags.keys()):
            slug = re.sub(r'[^a-z0-9]+', '-', tag.lower()).strip('-')
            blog_entries.append((canonical_url(f"/blog/tags/{slug}"), "0.5", today, "monthly"))
    for post in posts:
        blog_entries.append((canonical_url(post["url"]), "0.6", post["date_str"], "yearly"))
    _write_urlset("sitemap-blog.xml", blog_entries)
    sub_sitemaps.append(("sitemap-blog.xml", today))

    # --- Ethiopic literature (wegoch, getem, geez, misbak, kidase, tselote-negih) ---
    lit_entries = []
    if wegs:
        lit_entries.append((canonical_url("/wegoch"), "0.7", today, "monthly"))
        for weg in wegs:
            lit_entries.append((canonical_url(weg["url"]), "0.6", weg["date"].strftime("%Y-%m-%d"), "yearly"))
    if poems:
        lit_entries.append((canonical_url("/getem"), "0.7", today, "monthly"))
        for poem in poems:
            lit_entries.append((canonical_url(poem["url"]), "0.6", poem["date"].strftime("%Y-%m-%d"), "yearly"))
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
    if mezmur_pages:
        lit_entries.append((canonical_url("/mezmur"), "0.7", today, "monthly"))
        for m in mezmur_pages:
            lit_entries.append((canonical_url(m["url"]), "0.6", today, "yearly"))
    if lit_entries:
        _write_urlset("sitemap-literature.xml", lit_entries)
        sub_sitemaps.append(("sitemap-literature.xml", today))

    # --- CS articles ---
    if cs_articles:
        cs_entries = [(canonical_url("/cs"), "0.8", today, "monthly")]
        for article in cs_articles:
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
        sys.path.insert(0, str(ROOT / "scripts"))
        from generate_og_images import main as og_main
        print("Generating OG images...")
        og_main()
    except ImportError as e:
        print(f"OG generation skipped (missing dependency: {e})")
    except Exception as e:
        print(f"OG generation failed: {e}")


def main():
    """Build the site."""
    print("\nBuilding site...\n")
    if SITE_URL != "https://esubalew.dev":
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
    build_adera()
    build_links()
    build_fidel()
    wegs = build_wegoch()
    poems = build_getem()
    geez_pages = build_geez()
    misbak_pages = build_misbak()
    mezmur_pages = build_mezmur()
    himamat_built = build_himamat()
    kidase_pages = build_kidase()
    tselote_negih_pages = build_tselote_negih()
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
    })
    
    build_works_index(mezmur_pages, "mezmur", {
        "lang": "am",
        "title": "መዝሙር – Ethiopian Orthodox Tewahedo Mezmur",
        "title_ethiopic": "መዝሙር",
        "subtitle": "Lyrics of Ethiopian Orthodox Tewahedo Church hymns (መዝሙራት)",
        "description": "መዝሙር (Mezmur) – lyrics of Ethiopian Orthodox Tewahedo Church hymns and spiritual songs in Amharic. A curated collection of beloved mezmurat.",
        "keywords": "መዝሙር, Mezmur, Ethiopian Orthodox, Tewahedo, hymns, mezmurat, spiritual songs, Amharic, church music, ኢትዮጵያ ኦርቶዶክስ",
        "og_title": "መዝሙር – Ethiopian Orthodox Mezmur | Esubalew Chekol",
        "og_description": "Ethiopian Orthodox Tewahedo Church hymn lyrics in Amharic.",
        "count_label": "መዝሙራት",
    })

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
    
    build_404()
    print()
    copy_static()
    generate_sitemap(posts, wegs, poems, geez_pages, misbak_pages, cs_articles, himamat_built, kidase_pages, tselote_negih_pages, metshaf_qidus_pages, mezmur_pages)
    
    print("\nSite built successfully!")
    print(f"   Output: {OUTPUT}\n")


if __name__ == "__main__":
    main()

