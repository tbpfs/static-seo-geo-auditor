# static-seo-geo-auditor — Zero-Dependency Technical SEO & AI-Crawler (GEO) CLI + Agent Skill

A lightweight, **100% Python stdlib (zero external packages)** auditor and `agentskills.io`-compliant **AI Agent Skill** that verifies whether your static website or SSR pages are cleanly readable by both traditional search engines (`Googlebot`, `Bingbot`) and **zero-JavaScript AI search crawlers** (`OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`).

Built and maintained by [Purple Maple (王紫楓)](https://ai-purplemaple.com/) · Free Python & AI Engineering monographs at [ai-purplemaple.com/learn/](https://ai-purplemaple.com/learn/).

> **繁體中文／日本語**：零外部依賴的靜態網站技術 SEO 與無 JS AI 爬蟲（GEO）健檢工具與 Agent Skill；一鍵檢查原始 HTML 可讀性、Canonical／Hreflang 對齊、JSON-LD、SVG 分享圖踩雷、`robots.txt` AI 爬蟲誤擋與 `sitemap.xml` 假更新日期。｜静的サイト向けゼロ依存テクニカルSEO・AIクローラー（GEO）監査CLI＆エージェントスキル。

## Use as an AI Agent Skill (Claude Code / Codex / Antigravity)

Install directly so your coding agent automatically audits every HTML change before release:

```bash
npx skills add tbpfs/static-seo-geo-auditor
```

## Quick Start (Python 3.10+ · Zero `pip install`)

```bash
# 1. Audit a local static build directory completely offline
python scripts/seo_geo_audit.py --dir ./dist

# 2. Emit structured JSON for CI or AI agents (strict mode fails on warnings too)
python scripts/seo_geo_audit.py --dir ./dist --format json --fail-on-warn

# 3. Audit live URLs strictly as a zero-JS crawler (HTML + headers + robots.txt + sitemap.xml)
python scripts/seo_geo_audit.py --url https://ai-purplemaple.com/
```

## What Gets Audited (10 Checks)

1. **Zero-JS Raw HTML Readability** — Strips `<script>`, `<style>`, `<noscript>`, and `<svg>` to detect empty SPA shells (`<div id="root">`) and thin raw HTML.
2. **Title & Meta Description Guardrails** — Enforces presence and CJK vs. Latin SERP display limits (`<= 36/65` title, `<= 120/160` description).
3. **Canonical Hygiene** — Requires a single absolute `https://` canonical and flags mismatches on live fetches.
4. **Multilingual `hreflang`** — Verifies `x-default` presence and absolute `https://` targets.
5. **Open Graph & Twitter/X Cards** — Checks `og:title`, `og:description`, `og:image`, `twitter:card`, and flags `.svg` social share images as errors.
6. **JSON-LD Validation** — Parses every `<script type="application/ld+json">` block for strict JSON syntax, `@context`, and `@type`/`@graph`.
7. **Heading & Image Alt Hygiene** — Flags missing/duplicate `<h1>` and `<img>` elements without `alt`.
8. **`robots.txt` AI Search Crawler Check** — Catches accidental `Disallow: /` blocking `Googlebot`, `Bingbot`, `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, or `Claude-SearchBot`.
9. **`sitemap.xml` Integrity & Fake-Freshness Detector** — Validates XML, flags non-HTML `llms*.txt` noise, and warns when every URL shares one identical `<lastmod>` date.
10. **HTTP Header Hygiene (`--url` mode)** — Checks explicit `charset=utf-8` and `X-Content-Type-Options: nosniff`.

## Use in GitHub Actions CI

```yaml
- name: Run Technical SEO & Zero-JS GEO Gate
  run: python scripts/seo_geo_audit.py --dir ./dist
```

## Run Unit Tests Locally

```bash
python -W error -m unittest discover -s tests -v
```

## Related Production Architecture Write-Ups

- **[Cloud Run Build Tarball Diet (761 MB to 4.58 MB) & Cloudflare Tiered Caching Playbook](https://ai-purplemaple.com/articles/cloud-run-dockerignore-cloudflare-caching.html)** — Live HTTP header verification (`Cache-Control: no-cache`, sensitive file 404 + `noindex`, and `*.run.app` 301 canonicalization).
- **[Solo Full-Stack CI/CD & Automated Release Engineering Notes](https://ai-purplemaple.com/build-in-public.html)** — End-to-end verification gates and postmortems across 20+ live sites.

## License

Released under the [MIT License](LICENSE).
