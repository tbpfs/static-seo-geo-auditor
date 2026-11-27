"""Offline unit tests for scripts/seo_geo_audit.py (zero network)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import seo_geo_audit  # noqa: E402


GOOD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Clean Technical SEO &amp; GEO Reference Page</title>
  <meta name="description" content="A clean static page demonstrating zero-JS readability, valid JSON-LD, absolute canonical URL, and proper Open Graph tags.">
  <link rel="canonical" href="https://example.com/guide/">
  <link rel="alternate" hreflang="en" href="https://example.com/guide/">
  <link rel="alternate" hreflang="ja" href="https://example.com/ja/guide/">
  <link rel="alternate" hreflang="x-default" href="https://example.com/guide/">
  <meta property="og:title" content="Clean Technical SEO Guide">
  <meta property="og:description" content="Zero-JS AI crawler readiness checklist.">
  <meta property="og:image" content="https://example.com/og-cover.png">
  <meta name="twitter:card" content="summary_large_image">
  <script type="application/ld+json">
  {"@context": "https://schema.org", "@type": "TechArticle", "headline": "Clean Technical SEO Guide"}
  </script>
</head>
<body>
  <h1>Clean Technical SEO and AI Crawler Readiness Guide</h1>
  <p>Most AI search crawlers parse raw server HTML without executing JavaScript frameworks. Publishing semantic headings, comparison tables, structured data, and concise factual summaries directly inside static HTML ensures both Googlebot and retrieval bots understand every page reliably without rendering failures.</p>
  <img src="/diagram.png" alt="Architecture diagram of static HTML delivery">
</body>
</html>
"""


class TestStaticSeoGeoAuditor(unittest.TestCase):
    def test_clean_html_passes_with_zero_errors_and_warnings(self) -> None:
        res = seo_geo_audit.audit_html(GOOD_HTML, "guide/index.html", expected_url="https://example.com/guide/")
        self.assertEqual(res["issues"], [])
        self.assertEqual(res["h1Count"], 1)
        self.assertGreaterEqual(res["visibleUnits"], 35)
        self.assertEqual(res["jsonldBlocks"], 1)

    def test_empty_spa_shell_and_broken_tags_trigger_errors(self) -> None:
        bad_html = """<!DOCTYPE html>
<html>
<head>
  <title></title>
  <link rel="canonical" href="/relative-path">
  <link rel="alternate" hreflang="ja" href="/ja/">
  <meta property="og:image" content="https://example.com/logo.svg">
  <script type="application/ld+json">{bad json</script>
</head>
<body>
  <div id="root"></div>
  <script>document.getElementById("root").innerHTML = "<h1>Only rendered in JS</h1>";</script>
  <img src="/x.png">
</body>
</html>"""
        res = seo_geo_audit.audit_html(bad_html, "spa.html")
        codes = {i["code"] for i in res["issues"]}
        self.assertIn("ZERO_JS_MISSING_H1", codes)
        self.assertIn("ZERO_JS_THIN_OR_SPA_SHELL", codes)
        self.assertIn("MISSING_TITLE", codes)
        self.assertIn("MISSING_META_DESCRIPTION", codes)
        self.assertIn("NON_ABSOLUTE_HTTPS_CANONICAL", codes)
        self.assertIn("HREFLANG_NON_ABSOLUTE", codes)
        self.assertIn("HREFLANG_MISSING_X_DEFAULT", codes)
        self.assertIn("OG_IMAGE_SVG_UNSUPPORTED", codes)
        self.assertIn("INVALID_JSONLD", codes)
        self.assertIn("IMG_MISSING_ALT", codes)

    def test_robots_txt_detects_blocked_search_and_ai_bots(self) -> None:
        robots = """User-agent: *
Allow: /

User-agent: OAI-SearchBot
Disallow: /

User-agent: Googlebot
Disallow: /
"""
        issues = seo_geo_audit.audit_robots_txt(robots)
        codes = {i["code"]: i["severity"] for i in issues}
        self.assertEqual(codes.get("ROBOTS_BLOCKS_GOOGLEBOT"), "ERROR")
        self.assertEqual(codes.get("ROBOTS_BLOCKS_OAI_SEARCHBOT"), "WARN")
        self.assertIn("ROBOTS_MISSING_SITEMAP", codes)

    def test_sitemap_detects_uniform_fake_lastmod_and_llms_noise(self) -> None:
        sm = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.com/1</loc><lastmod>2026-11-27</lastmod></url>
  <url><loc>https://example.com/2</loc><lastmod>2026-11-27</lastmod></url>
  <url><loc>https://example.com/3</loc><lastmod>2026-11-27</lastmod></url>
  <url><loc>https://example.com/4</loc><lastmod>2026-11-27</lastmod></url>
  <url><loc>https://example.com/llms.txt</loc><lastmod>2026-11-27</lastmod></url>
</urlset>"""
        res = seo_geo_audit.audit_sitemap_xml(sm)
        codes = {i["code"] for i in res["issues"]}
        self.assertIn("SITEMAP_UNIFORM_LASTMOD", codes)
        self.assertIn("SITEMAP_INCLUDES_LLMS_TXT", codes)

    def test_cli_directory_audit_offline_json_and_md(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            site = Path(td)
            (site / "index.html").write_text(GOOD_HTML, encoding="utf-8")
            (site / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap.xml\n", encoding="utf-8")
            (site / "sitemap.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                "<url><loc>https://example.com/guide/</loc><lastmod>2026-11-20</lastmod></url></urlset>",
                encoding="utf-8",
            )
            out_json = site / "audit.json"
            rc = seo_geo_audit.main(["--dir", str(site), "--format", "json", "--out", str(out_json), "--fail-on-warn"])
            self.assertEqual(rc, 0)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertTrue(data["passed"])
            self.assertEqual(data["errorCount"], 0)
            self.assertEqual(data["warningCount"], 0)


if __name__ == "__main__":
    unittest.main()
