#!/usr/bin/env python3
"""Zero-dependency Technical SEO & AI-Crawler (GEO) Auditor for static sites and live URLs.

Audits 10 high-signal dimensions using Python 3.10+ stdlib only:
  1. Zero-JS raw HTML readability (detects empty SPA shells invisible to AI search crawlers)
  2. <title> & <meta name="description"> presence and CJK/Latin SERP length guardrails
  3. <link rel="canonical"> absolute HTTPS hygiene & URL alignment
  4. Multilingual hreflang completeness (x-default & absolute URLs)
  5. Open Graph & Twitter/X Card tags (rejects .svg social share images)
  6. JSON-LD structured data syntax & @context/@type validity
  7. Heading (single <h1>) and image alt accessibility hygiene
  8. robots.txt AI search crawler access check (Googlebot, OAI-SearchBot, PerplexityBot, Claude-SearchBot)
  9. sitemap.xml validity, non-HTML noise check, and fake-freshness lastmod detector
 10. Live HTTP header check (UTF-8 charset & X-Content-Type-Options)
"""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import ssl
import sys
from typing import Any
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "Static-SEO-GEO-Auditor/1.0 (+https://github.com/tbpfs/static-seo-geo-auditor)"
AI_SEARCH_BOTS = (
    "Googlebot",
    "Bingbot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "PerplexityBot",
    "Claude-SearchBot",
)

_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
_WS_RE = re.compile(r"\s+")


def _is_cjk_heavy(text: str) -> bool:
    if not text:
        return False
    cjk_cnt = len(_CJK_RE.findall(text))
    return cjk_cnt >= max(4, int(len(text) * 0.25))


def _count_readable_units(text: str) -> int:
    """Count words for Latin text and characters for CJK text to measure visible content volume."""
    clean = _WS_RE.sub(" ", text).strip()
    if not clean:
        return 0
    cjk_chars = len(_CJK_RE.findall(clean))
    non_cjk = _CJK_RE.sub(" ", clean)
    latin_words = [w for w in non_cjk.split() if len(w) >= 2]
    return cjk_chars + len(latin_words)


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str = ""
        self.titles: list[str] = []
        self.h1s: list[str] = []
        self.metas: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []
        self.jsonld_blocks: list[str] = []
        self.images: list[dict[str, str]] = []
        self.visible_chunks: list[str] = []

        self._in_title = False
        self._title_buf: list[str] = []
        self._in_h1 = False
        self._h1_buf: list[str] = []
        self._in_jsonld = False
        self._jsonld_buf: list[str] = []
        self._skip_depth = 0
        self._in_body = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs}

        if t == "html" and not self.html_lang:
            self.html_lang = attr_map.get("lang", "")
        elif t == "body":
            self._in_body = True
        elif t in ("script", "style", "noscript", "template", "svg"):
            self._skip_depth += 1
            if t == "script" and attr_map.get("type", "").lower() == "application/ld+json":
                self._in_jsonld = True
                self._jsonld_buf = []
        elif t == "title":
            self._in_title = True
            self._title_buf = []
        elif t == "h1":
            self._in_h1 = True
            self._h1_buf = []
        elif t == "meta":
            self.metas.append(attr_map)
        elif t == "link":
            self.links.append(attr_map)
        elif t == "img":
            self.images.append(attr_map)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title" and self._in_title:
            self._in_title = False
            self.titles.append(_WS_RE.sub(" ", "".join(self._title_buf)).strip())
        elif t == "h1" and self._in_h1:
            self._in_h1 = False
            self.h1s.append(_WS_RE.sub(" ", "".join(self._h1_buf)).strip())
        elif t == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld_blocks.append("".join(self._jsonld_buf).strip())
            if self._skip_depth > 0:
                self._skip_depth -= 1
        elif t in ("script", "style", "noscript", "template", "svg"):
            if self._skip_depth > 0:
                self._skip_depth -= 1
        elif t == "body":
            self._in_body = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_buf.append(data)
        if self._in_h1:
            self._h1_buf.append(data)
        if self._in_jsonld:
            self._jsonld_buf.append(data)
        if self._in_body and self._skip_depth == 0:
            s = data.strip()
            if s:
                self.visible_chunks.append(s)


def _issue(severity: str, code: str, message: str, target: str) -> dict[str, str]:
    return {"severity": severity, "code": code, "message": message, "target": target}


def audit_html(
    html_text: str,
    target: str,
    expected_url: str | None = None,
    min_visible_units: int = 35,
) -> dict[str, Any]:
    """Run deterministic Zero-JS Technical SEO & GEO checks on a single HTML document."""
    parser = _PageParser()
    parser.feed(html_text)

    issues: list[dict[str, str]] = []
    visible_text = " ".join(parser.visible_chunks)
    visible_units = _count_readable_units(visible_text)

    # 1. Zero-JS Raw HTML Readability
    if not parser.html_lang:
        issues.append(_issue("WARN", "MISSING_HTML_LANG", "Missing <html lang='...'> attribute.", target))

    non_empty_h1s = [h for h in parser.h1s if h]
    if len(non_empty_h1s) == 0:
        issues.append(
            _issue(
                "ERROR",
                "ZERO_JS_MISSING_H1",
                "No non-empty <h1> found in raw HTML (AI search crawlers without JS execution will miss page topic).",
                target,
            )
        )
    elif len(non_empty_h1s) > 1:
        issues.append(_issue("WARN", "MULTIPLE_H1", f"Found {len(non_empty_h1s)} <h1> headings; prefer a single primary <h1>.", target))

    if visible_units < min_visible_units:
        issues.append(
            _issue(
                "ERROR",
                "ZERO_JS_THIN_OR_SPA_SHELL",
                f"Only {visible_units} readable words/CJK chars in raw HTML (min {min_visible_units}). Likely a JS-only SPA shell or thin page.",
                target,
            )
        )

    # 2. Title & Meta Description Length Hygiene
    title = next((t for t in parser.titles if t), "")
    if not title:
        issues.append(_issue("ERROR", "MISSING_TITLE", "Missing or empty <title> tag.", target))
    else:
        max_title = 36 if _is_cjk_heavy(title) else 65
        if len(title) > max_title:
            issues.append(
                _issue(
                    "WARN",
                    "TITLE_TOO_LONG",
                    f"<title> length {len(title)} exceeds recommended {max_title} chars for SERP display.",
                    target,
                )
            )

    meta_by_name: dict[str, str] = {}
    meta_by_prop: dict[str, str] = {}
    for m in parser.metas:
        if m.get("name"):
            meta_by_name[m["name"].lower()] = m.get("content", "")
        if m.get("property"):
            meta_by_prop[m["property"].lower()] = m.get("content", "")

    desc = meta_by_name.get("description", "")
    if not desc:
        issues.append(_issue("ERROR", "MISSING_META_DESCRIPTION", "Missing or empty <meta name='description'>.", target))
    else:
        max_desc = 120 if _is_cjk_heavy(desc) else 160
        if len(desc) > max_desc:
            issues.append(
                _issue(
                    "WARN",
                    "META_DESCRIPTION_TOO_LONG",
                    f"<meta description> length {len(desc)} exceeds recommended {max_desc} chars (risk of SERP/OG truncation).",
                    target,
                )
            )

    # 3. Canonical Hygiene
    canonicals = [
        lk.get("href", "")
        for lk in parser.links
        if "canonical" in lk.get("rel", "").lower().split()
    ]
    if len(canonicals) == 0:
        issues.append(_issue("ERROR", "MISSING_CANONICAL", "Missing <link rel='canonical'>.", target))
    elif len(canonicals) > 1:
        issues.append(_issue("ERROR", "MULTIPLE_CANONICAL", f"Found {len(canonicals)} canonical tags; must have exactly 1.", target))
    else:
        can = canonicals[0]
        if not can.startswith("https://"):
            issues.append(_issue("ERROR", "NON_ABSOLUTE_HTTPS_CANONICAL", f"Canonical must be absolute https:// URL (got {can!r}).", target))
        elif expected_url and can.rstrip("/") != expected_url.rstrip("/"):
            issues.append(
                _issue(
                    "WARN",
                    "CANONICAL_URL_MISMATCH",
                    f"Canonical ({can}) differs from fetched URL ({expected_url}). Verify intentional consolidation.",
                    target,
                )
            )

    # 4. Multilingual Hreflang Check
    hreflangs = [
        (lk.get("hreflang", ""), lk.get("href", ""))
        for lk in parser.links
        if "alternate" in lk.get("rel", "").lower().split() and lk.get("hreflang")
    ]
    if hreflangs:
        langs = {lang.lower() for lang, _ in hreflangs}
        if "x-default" not in langs:
            issues.append(_issue("WARN", "HREFLANG_MISSING_X_DEFAULT", "hreflang links declared without x-default fallback.", target))
        for lang, href in hreflangs:
            if not href.startswith("https://"):
                issues.append(
                    _issue("ERROR", "HREFLANG_NON_ABSOLUTE", f"hreflang='{lang}' must use absolute https:// URL (got {href!r}).", target)
                )

    # 5. Open Graph & Twitter/X Card
    for prop in ("og:title", "og:description", "og:image"):
        if not meta_by_prop.get(prop):
            issues.append(_issue("WARN", f"MISSING_{prop.upper().replace(':', '_')}", f"Missing Open Graph meta property='{prop}'.", target))
    og_img = meta_by_prop.get("og:image", "")
    if og_img:
        if not og_img.startswith("https://"):
            issues.append(_issue("WARN", "OG_IMAGE_NOT_HTTPS", f"og:image should be an absolute https:// URL (got {og_img!r}).", target))
        if urllib.parse.urlsplit(og_img).path.lower().endswith(".svg"):
            issues.append(_issue("ERROR", "OG_IMAGE_SVG_UNSUPPORTED", "og:image points to an .svg file; social platforms require PNG/JPG/WebP.", target))
    if not meta_by_name.get("twitter:card"):
        issues.append(_issue("WARN", "MISSING_TWITTER_CARD", "Missing <meta name='twitter:card'>.", target))

    # 6. JSON-LD Structured Data
    valid_jsonld = 0
    for idx, raw_blk in enumerate(parser.jsonld_blocks, 1):
        try:
            parsed = json.loads(raw_blk)
            if isinstance(parsed, dict):
                if "@context" not in parsed:
                    issues.append(_issue("WARN", "JSONLD_MISSING_CONTEXT", f"JSON-LD block #{idx} missing @context.", target))
                if "@type" not in parsed and "@graph" not in parsed:
                    issues.append(_issue("WARN", "JSONLD_MISSING_TYPE", f"JSON-LD block #{idx} missing @type or @graph.", target))
            valid_jsonld += 1
        except json.JSONDecodeError as exc:
            issues.append(_issue("ERROR", "INVALID_JSONLD", f"JSON-LD block #{idx} invalid JSON: {exc.msg}.", target))
    if not parser.jsonld_blocks:
        issues.append(_issue("WARN", "MISSING_JSONLD", "No JSON-LD structured data block found.", target))

    # 7. Image Alt Hygiene
    missing_alt = 0
    for img in parser.images:
        if "alt" not in img:
            missing_alt += 1
    if missing_alt > 0:
        issues.append(_issue("WARN", "IMG_MISSING_ALT", f"{missing_alt} <img> tag(s) missing alt attribute.", target))

    return {
        "target": target,
        "htmlLang": parser.html_lang,
        "title": title,
        "h1Count": len(non_empty_h1s),
        "visibleUnits": visible_units,
        "canonical": canonicals[0] if canonicals else "",
        "hreflangCount": len(hreflangs),
        "jsonldBlocks": valid_jsonld,
        "issues": issues,
    }


def audit_robots_txt(robots_text: str, target: str = "robots.txt") -> list[dict[str, str]]:
    """Audit robots.txt for accidental blocking of search / AI-search crawlers and missing Sitemap directive."""
    issues: list[dict[str, str]] = []
    if not robots_text.strip():
        return [_issue("WARN", "EMPTY_ROBOTS_TXT", "robots.txt is empty.", target)]

    groups: dict[str, list[tuple[str, str]]] = {}
    current_agents: list[str] = []
    has_sitemap = False

    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = [p.strip() for p in line.split(":", 1)]
        kl = key.lower()
        if kl == "sitemap":
            has_sitemap = True
        elif kl == "user-agent":
            if current_agents and any(groups.get(a) for a in current_agents):
                current_agents = [val.lower()]
            else:
                current_agents.append(val.lower())
            groups.setdefault(val.lower(), [])
        elif kl in ("allow", "disallow") and current_agents:
            for agent in current_agents:
                groups.setdefault(agent, []).append((kl, val))

    if not has_sitemap:
        issues.append(_issue("WARN", "ROBOTS_MISSING_SITEMAP", "robots.txt does not declare a Sitemap: directive.", target))

    def _is_root_blocked(rules: list[tuple[str, str]]) -> bool:
        has_root_disallow = any(k == "disallow" and v == "/" for k, v in rules)
        has_root_allow = any(k == "allow" and v == "/" for k, v in rules)
        return has_root_disallow and not has_root_allow

    wildcard_rules = groups.get("*", [])
    for bot in AI_SEARCH_BOTS:
        bl = bot.lower()
        effective = groups[bl] if bl in groups else wildcard_rules
        if _is_root_blocked(effective):
            sev = "ERROR" if bot in ("Googlebot", "Bingbot") else "WARN"
            issues.append(
                _issue(
                    sev,
                    f"ROBOTS_BLOCKS_{bot.upper().replace('-', '_')}",
                    f"robots.txt blocks {bot} at '/' (may prevent Search or AI citation indexing).",
                    target,
                )
            )
    return issues


def audit_sitemap_xml(xml_bytes: bytes, target: str = "sitemap.xml") -> dict[str, Any]:
    """Audit sitemap.xml validity, non-HTML noise (e.g. llms.txt), and fake uniform lastmod dates."""
    issues: list[dict[str, str]] = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        return {
            "target": target,
            "urlCount": 0,
            "isIndex": False,
            "issues": [_issue("ERROR", "INVALID_SITEMAP_XML", f"XML parse error: {exc}", target)],
        }

    def _tag(t: str) -> str:
        return t.split("}", 1)[-1].lower() if "}" in t else t.lower()

    root_name = _tag(root.tag)
    if root_name == "sitemapindex":
        child_cnt = sum(1 for n in root if _tag(n.tag) == "sitemap")
        return {"target": target, "urlCount": child_cnt, "isIndex": True, "issues": issues}

    if root_name != "urlset":
        issues.append(_issue("ERROR", "UNKNOWN_SITEMAP_ROOT", f"Unexpected root element <{root_name}>.", target))
        return {"target": target, "urlCount": 0, "isIndex": False, "issues": issues}

    urls: list[str] = []
    lastmods: list[str] = []
    for node in root:
        if _tag(node.tag) != "url":
            continue
        loc = ""
        lm = ""
        for ch in node:
            cn = _tag(ch.tag)
            if cn == "loc" and ch.text:
                loc = ch.text.strip()
            elif cn == "lastmod" and ch.text:
                lm = ch.text.strip()[:10]
        if loc:
            urls.append(loc)
            if lm:
                lastmods.append(lm)
            if not loc.startswith("https://"):
                issues.append(_issue("WARN", "SITEMAP_NON_HTTPS", f"Non-HTTPS URL in sitemap: {loc}", target))
            if "/llms" in loc.lower() and loc.lower().endswith(".txt"):
                issues.append(_issue("WARN", "SITEMAP_INCLUDES_LLMS_TXT", f"Sitemap includes non-HTML llms text file: {loc}", target))

    if len(urls) == 0:
        issues.append(_issue("ERROR", "EMPTY_SITEMAP", "sitemap.xml contains 0 URLs.", target))
    elif len(lastmods) == 0:
        issues.append(_issue("WARN", "SITEMAP_MISSING_LASTMOD", "No <lastmod> dates declared in sitemap.xml.", target))
    elif len(urls) >= 5 and len(lastmods) == len(urls) and len(set(lastmods)) == 1:
        issues.append(
            _issue(
                "WARN",
                "SITEMAP_UNIFORM_LASTMOD",
                f"All {len(urls)} URLs share identical <lastmod> ({lastmods[0]}). Verify real content edits instead of date.today() generation.",
                target,
            )
        )

    return {"target": target, "urlCount": len(urls), "isIndex": False, "issues": issues}


def audit_directory(root_dir: Path, max_html: int = 200) -> dict[str, Any]:
    """Audit a local static site build directory completely offline."""
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "tests", "scripts"}
    html_files: list[Path] = []
    for p in sorted(root_dir.rglob("*.html")):
        if any(part in skip_dirs for part in p.relative_to(root_dir).parts):
            continue
        html_files.append(p)
        if len(html_files) >= max_html:
            break

    pages = [audit_html(p.read_text(encoding="utf-8", errors="replace"), p.relative_to(root_dir).as_posix()) for p in html_files]
    site_issues: list[dict[str, str]] = []

    robots_path = root_dir / "robots.txt"
    if robots_path.is_file():
        site_issues.extend(audit_robots_txt(robots_path.read_text(encoding="utf-8", errors="replace"), "robots.txt"))
    else:
        site_issues.append(_issue("WARN", "MISSING_ROBOTS_TXT", "No robots.txt found at site root.", "robots.txt"))

    sitemap_path = root_dir / "sitemap.xml"
    sitemap_summary = None
    if sitemap_path.is_file():
        sitemap_summary = audit_sitemap_xml(sitemap_path.read_bytes(), "sitemap.xml")
        site_issues.extend(sitemap_summary["issues"])
    else:
        site_issues.append(_issue("WARN", "MISSING_SITEMAP_XML", "No sitemap.xml found at site root.", "sitemap.xml"))

    return _summarize_report("directory", str(root_dir), pages, site_issues, sitemap_summary)


def _build_ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _fetch_raw(url: str, timeout: float = 12.0) -> tuple[int, dict[str, str], bytes, str]:
    ctx = _build_ssl_context()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,text/plain,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        status = getattr(resp, "status", None) or resp.getcode()
        headers = {k.lower(): v for k, v in resp.headers.items()}
        return status, headers, resp.read(), resp.geturl()


def audit_live_urls(urls: list[str], check_site_files: bool = True, timeout: float = 12.0) -> dict[str, Any]:
    """Fetch live URLs as a zero-JS crawler and audit HTML, headers, robots.txt, and sitemap.xml."""
    pages: list[dict[str, Any]] = []
    site_issues: list[dict[str, str]] = []
    seen_origins: set[str] = set()
    sitemap_summary = None

    for url in urls:
        try:
            status, headers, body, final_url = _fetch_raw(url, timeout=timeout)
            page_res = audit_html(body.decode("utf-8", errors="replace"), final_url, expected_url=final_url)
            ct = headers.get("content-type", "")
            if "charset=utf-8" not in ct.lower():
                page_res["issues"].append(
                    _issue("WARN", "MISSING_UTF8_CHARSET", f"Content-Type missing explicit charset=utf-8 (got {ct!r}).", final_url)
                )
            if headers.get("x-content-type-options", "").lower() != "nosniff":
                page_res["issues"].append(
                    _issue("WARN", "MISSING_NOSNIFF", "Response missing X-Content-Type-Options: nosniff header.", final_url)
                )
            page_res["httpStatus"] = status
            pages.append(page_res)

            parts = urllib.parse.urlsplit(final_url)
            origin = f"{parts.scheme}://{parts.netloc}"
            if check_site_files and origin not in seen_origins:
                seen_origins.add(origin)
                try:
                    _, _, r_body, _ = _fetch_raw(f"{origin}/robots.txt", timeout=timeout)
                    site_issues.extend(audit_robots_txt(r_body.decode("utf-8", errors="replace"), f"{origin}/robots.txt"))
                except Exception as exc:
                    site_issues.append(_issue("WARN", "ROBOTS_FETCH_FAILED", f"Failed to fetch robots.txt: {exc}", f"{origin}/robots.txt"))
                try:
                    _, _, s_body, _ = _fetch_raw(f"{origin}/sitemap.xml", timeout=timeout)
                    sitemap_summary = audit_sitemap_xml(s_body, f"{origin}/sitemap.xml")
                    site_issues.extend(sitemap_summary["issues"])
                except Exception as exc:
                    site_issues.append(_issue("WARN", "SITEMAP_FETCH_FAILED", f"Failed to fetch sitemap.xml: {exc}", f"{origin}/sitemap.xml"))
        except Exception as exc:
            pages.append(
                {
                    "target": url,
                    "htmlLang": "",
                    "title": "",
                    "h1Count": 0,
                    "visibleUnits": 0,
                    "canonical": "",
                    "hreflangCount": 0,
                    "jsonldBlocks": 0,
                    "issues": [_issue("ERROR", "FETCH_FAILED", f"Failed to fetch URL: {exc}", url)],
                }
            )

    return _summarize_report("live", ", ".join(urls), pages, site_issues, sitemap_summary)


def _summarize_report(
    mode: str,
    scope: str,
    pages: list[dict[str, Any]],
    site_issues: list[dict[str, str]],
    sitemap_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    all_issues = list(site_issues)
    for p in pages:
        all_issues.extend(p["issues"])
    errors = [i for i in all_issues if i["severity"] == "ERROR"]
    warnings = [i for i in all_issues if i["severity"] == "WARN"]
    return {
        "mode": mode,
        "scope": scope,
        "pagesAudited": len(pages),
        "errorCount": len(errors),
        "warningCount": len(warnings),
        "passed": len(errors) == 0,
        "sitemap": sitemap_summary,
        "siteIssues": site_issues,
        "pages": pages,
    }


def render_markdown(report: dict[str, Any]) -> str:
    status = "PASS" if report["passed"] else "FAIL"
    lines = [
        f"# Static SEO & Zero-JS GEO Audit Report ({status})",
        "",
        f"- **Mode**: `{report['mode']}` | **Pages Audited**: `{report['pagesAudited']}` | **Errors**: `{report['errorCount']}` | **Warnings**: `{report['warningCount']}`",
        "",
        "## Page Summary",
        "| Target | Lang | H1 | Raw Visible Units | JSON-LD | Errors | Warnings |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for p in report["pages"]:
        e_cnt = sum(1 for i in p["issues"] if i["severity"] == "ERROR")
        w_cnt = sum(1 for i in p["issues"] if i["severity"] == "WARN")
        lines.append(
            f"| `{p['target']}` | `{p['htmlLang'] or '—'}` | {p['h1Count']} | {p['visibleUnits']} | {p['jsonldBlocks']} | {e_cnt} | {w_cnt} |"
        )
    all_issues = list(report["siteIssues"]) + [i for p in report["pages"] for i in p["issues"]]
    lines.append("")
    lines.append("## Findings")
    if not all_issues:
        lines.append("> Zero errors and zero warnings detected.")
    else:
        lines.append("| Severity | Code | Target | Message |")
        lines.append("| :---: | :--- | :--- | :--- |")
        for iss in all_issues:
            lines.append(f"| `{iss['severity']}` | `{iss['code']}` | `{iss['target']}` | {iss['message']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-dependency Technical SEO & AI-Crawler (GEO) Auditor")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dir", type=Path, help="Local static site directory to audit offline")
    group.add_argument("--url", nargs="+", help="One or more live https:// URLs to audit as a zero-JS crawler")
    parser.add_argument("--format", choices=["md", "json"], default="md", help="Output format (default: md)")
    parser.add_argument("--out", type=Path, help="Optional output file path")
    parser.add_argument("--skip-site-files", action="store_true", help="Skip robots.txt and sitemap.xml fetch in --url mode")
    parser.add_argument("--fail-on-warn", action="store_true", help="Exit 1 when warnings exist (strict CI mode)")
    args = parser.parse_args(argv)

    if args.dir is not None:
        report = audit_directory(args.dir)
    else:
        report = audit_live_urls(args.url, check_site_files=not args.skip_site_files)

    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else render_markdown(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output)

    if report["errorCount"] > 0:
        return 1
    if args.fail_on_warn and report["warningCount"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
