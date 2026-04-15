# SEO and growth (internal)

This file supports the **SEO & client growth** roadmap: positioning, content clusters, and measurement. The **live site** is built with `python build.py` from [`src/content`](../src/content/) and [`docs/blog`](../docs/blog/).

---

## 1. Positioning audit (page → intent)

| Page / route | Primary intent | Secondary intent | Notes |
| --- | --- | --- | --- |
| `/` (home) | Brand + **engineering credibility** | Route to Work with me, Projects, Blog | Hero CTAs and explicit “who this is for” reduce mixed-intent confusion with literature sections. |
| `/work-with-me/` | **Clients** (consulting), **employers**, **collaborators** | Conversion (email) | Funnel page; linked from nav and resume. |
| `/projects/` | Proof of delivery (case-style blurbs) | Long-tail tech keywords | Outcome bullets support snippets and trust. |
| `/resume/` | **Hiring** + credibility | Print-friendly resume page | Browser print flow only. |
| `/contributions/` | **OSS + hiring** signals | Collaborators | Distinct angle for recruiter searches. |
| `/blog/` | **Educational** + topical SEO | Inbound from tutorials | Cross-link to Projects and Work with me. |
| Literature (`/wegoch`, `/getem`, …) | Cultural / long-tail | Not lead-gen | Separated in sitemaps; professional brand reinforced from home. |

---

## 2. Content cluster (next high-intent topics)

Publish or refresh on a cadence you can sustain (e.g. **monthly**). Prefer **one pillar** per quarter.

### Rust + Python toolchain

- Pillar: “Polyglot runner + PyO3” — tie `run-kit`, AfrimPy, and existing PyO3 posts.
- Supporting: one short post on **when to reach for Rust vs Python** in prod.

### Deployment / hosting (Ethiopia-relevant)

- cPanel/Django/FastAPI deploy series — extend existing posts with internal links and a tag landing page feel.
- One **case-style** post: moving a bot or API from dev to production.

### AI / ML (proof over hype)

- BERT Telegram emotion / sentiment — architecture + lessons (from real projects).
- **Responsible** scope: one post on constraints (latency, cost, evaluation).

### Telegram / automation

- Bot patterns that scaled — error handling, webhooks vs polling, secrets.

### FuncScript CS articles vs blog duplicates

- Pick **canonical URLs** per topic and add “Related reading” cross-links to avoid splitting equity between `/blog/` and `/cs/`.

---

## 3. Measurement loop (monthly)

### Setup (once)

1. **Google Search Console** — verify `https://esubalew.dev` (DNS or HTML tag; tag can be injected via `GOOGLE_SITE_VERIFICATION` env in builds — see `build.py`).
2. **Submit sitemap** — `https://esubalew.dev/sitemap.xml`.
3. **Google Analytics** (optional) — `mkdocs.yml` uses `GOOGLE_ANALYTICS_KEY`; the static build uses `build.py`; use GSC as the source of truth for search if GA is not wired to the same deployment.

### Monthly (30 minutes)

| Check | Action |
| --- | --- |
| **Performance** (GSC) | Top queries, impressions, CTR, average position. |
| **Pages** | Top landing pages; fix titles/meta for low-CTR high-impression URLs. |
| **Experience** | Core Web Vitals / mobile usability if shown. |
| **Links** | New external links to your best pages; internal links from new posts to `/work-with-me/` and `/projects/`. |

### Targets (realistic)

- Grow **branded** impressions and clicks (`Esubalew Chekol`, `esubalew.dev`).
- Add **2–4** non-brand technical queries with steady impressions over 3–6 months.
- Improve **CTR** on home and Work with me by testing titles in Search Console (iterate title/description in frontmatter).

---

## 4. Resume delivery

The resume page is intentionally **print-only**.

- Visitors use the browser's **Print** dialog to print or save the page.
- There is no separate downloadable PDF file to maintain.
