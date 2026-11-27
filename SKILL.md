---
name: static-seo-geo-auditor
description: Zero-dependency Technical SEO and AI-Search (GEO) auditor skill for static sites and live URLs. Checks zero-JS raw HTML readability for OAI-SearchBot/PerplexityBot/Claude-SearchBot/Googlebot, title & meta description CJK/Latin length guardrails, canonical & hreflang alignment, Open Graph/Twitter cards, JSON-LD syntax, robots.txt AI crawler access, and sitemap.xml fake-freshness lastmod traps.
---

# Static SEO & Zero-JS AI-Crawler (GEO) Auditor (`static-seo-geo-auditor`)

Use this skill whenever building, reviewing, or releasing static websites, documentation portals, SSG/SSR landing pages, or multilingual web tools that need to rank in Google Search and remain readable by zero-JavaScript AI search crawlers (`OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`).

## Why Zero-JS Raw HTML Matters for GEO (AI Search)

Most AI retrieval crawlers do **not** execute client-side JavaScript. If a page ships an empty `<div id="root"></div>` or renders primary headings/tables only after hydration, Googlebot may eventually render it while AI answer engines see a blank document. This skill enforces **raw HTML verifiability** before deployment.

## Quick CLI Commands (Python 3.10+ Stdlib Only — Zero Dependencies)

```bash
# Audit a local static build folder completely offline (great for CI / pre-commit)
python scripts/seo_geo_audit.py --dir ./dist

# Output structured JSON and fail CI on any warning
python scripts/seo_geo_audit.py --dir ./dist --format json --fail-on-warn

# Fetch and audit live URL(s) strictly as a zero-JS crawler (checks HTML, headers, robots.txt, sitemap.xml)
python scripts/seo_geo_audit.py --url https://example.com/ https://example.com/ja/
```

## 10 Deterministic Audit Checks

| # | Check | What It Catches | Severity |
| :-: | :--- | :--- | :---: |
| 1 | **Zero-JS Raw HTML Readability** | Empty SPA shells (`<div id="root">`), missing `<h1>`, thin raw DOM (< 35 words / CJK chars) | `ERROR` |
| 2 | **Title & Meta Description Lengths** | Missing tags or SERP truncation (`title > 36 CJK / 65 Latin`; `description > 120 CJK / 160 Latin`) | `ERROR` / `WARN` |
| 3 | **Canonical Hygiene** | Missing, duplicate, non-HTTPS/relative canonical, or canonical URL mismatch | `ERROR` / `WARN` |
| 4 | **Multilingual `hreflang`** | Missing `x-default` fallback or non-absolute `hreflang` URLs | `ERROR` / `WARN` |
| 5 | **Open Graph & X/Twitter Cards** | Missing `og:title`/`og:description`/`og:image`, non-HTTPS image, or unsupported `.svg` share images | `ERROR` / `WARN` |
| 6 | **JSON-LD Validity** | Broken JSON syntax, missing `@context` or `@type`/`@graph` | `ERROR` / `WARN` |
| 7 | **Heading & Image Accessibility** | Multiple `<h1>` tags or `<img>` elements missing `alt` attributes | `WARN` |
| 8 | **`robots.txt` AI Search Access** | Accidental `Disallow: /` blocking `Googlebot`, `Bingbot`, `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, or `Claude-SearchBot`, or missing `Sitemap:` | `ERROR` / `WARN` |
| 9 | **`sitemap.xml` Integrity & Fake Freshness** | Broken XML, non-HTML `llms*.txt` noise inside sitemap, missing `<lastmod>`, or all URLs sharing one identical `date.today()` timestamp | `ERROR` / `WARN` |
| 10 | **HTTP Response Headers (`--url`)** | Missing explicit `charset=utf-8` or `X-Content-Type-Options: nosniff` | `WARN` |

## Agent Fix Workflow

1. Run `python scripts/seo_geo_audit.py --dir <build_dir> --format json` before committing HTML/template changes.
2. Resolve **all `ERROR` findings first** (empty SPA shells, missing `<h1>`, broken JSON-LD, relative canonicals, `.svg` OG images, blocked `Googlebot`/`Bingbot`).
3. Verify `robots.txt` aligns with CDN edge rules (e.g., Cloudflare AI Crawl Control: keep `Search=Allow` and avoid blanket `Block` 403 rules that hit dual-purpose crawlers like `Googlebot`).
4. Re-run `seo_geo_audit.py` after fixes and verify exit code `0`.

## Author & Related Free Engineering Resources

- Maintained by **Purple Maple (王紫楓)** — [ai-purplemaple.com](https://ai-purplemaple.com/)
- Free open-access Python 3.12 Algorithms & AI Engineering monographs: [ai-purplemaple.com/learn/](https://ai-purplemaple.com/learn/)
