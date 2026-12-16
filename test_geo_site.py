#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated Verification Suite for EmilyTokyoStyle GEO Static Site.

Verifies:
  1. Gate A fail-closed rules (banned words, Lilyé header ban, anti-clumping, Vocus dedupe).
  2. Valid JSON-LD parsing on Home, About, and every Pillar Guide (Person.sameAs,
     WebSite, BlogPosting, FAQPage, BreadcrumbList).
  3. Valid XML parsing for sitemap.xml and rss.xml.
  4. GEO crawler files: llms.txt, llms-full.txt, robots.txt, .nojekyll.
  5. Zero missing local image/CSS references in docs/.
"""

import copy
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

GEO_DIR = Path(__file__).resolve().parent
if str(GEO_DIR) not in sys.path:
    sys.path.insert(0, str(GEO_DIR))

import geo_validator
import site_builder


def _extract_json_ld(html_text: str):
    blocks = re.findall(
        r'<script type="application/ld\+json">\s*(.*?)\s*</script>',
        html_text,
        flags=re.DOTALL,
    )
    return [json.loads(b) for b in blocks]


class TestGeoSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((GEO_DIR / "config.json").read_text(encoding="utf-8"))
        cls.build_result = site_builder.build_site()
        cls.docs_dir = GEO_DIR / "docs"

    def test_01_build_succeeded_with_posts(self):
        self.assertEqual(self.build_result["status"], "BUILT")
        self.assertGreaterEqual(self.build_result["posts_count"], 2)

    def test_02_home_and_about_person_sameas_jsonld(self):
        for rel in ("index.html", "about/index.html"):
            txt = (self.docs_dir / rel).read_text(encoding="utf-8")
            lds = _extract_json_ld(txt)
            self.assertGreaterEqual(len(lds), 1, f"Missing JSON-LD in {rel}")
            graph = lds[0].get("@graph", [])
            persons = [n for n in graph if n.get("@type") == "Person"]
            self.assertEqual(len(persons), 1, f"Expected 1 Person node in {rel}")
            same_as = set(persons[0].get("sameAs", []))
            self.assertIn("https://vocus.cc/salon/emilytokyostyle", same_as)
            self.assertIn("https://www.threads.com/@emilytokyostyle", same_as)
            self.assertIn("https://www.instagram.com/emilytokyostyle/", same_as)

    def test_03_every_post_has_article_faq_and_breadcrumb_jsonld(self):
        for slug in self.build_result["slugs"]:
            p_html = (self.docs_dir / "posts" / slug / "index.html").read_text(encoding="utf-8")
            lds = _extract_json_ld(p_html)
            self.assertEqual(len(lds), 1)
            types = {n.get("@type") for n in lds[0].get("@graph", [])}
            self.assertIn("BlogPosting", types)
            self.assertIn("FAQPage", types)
            self.assertIn("BreadcrumbList", types)
            self.assertIn("Person", types)
            faq_node = next(n for n in lds[0]["@graph"] if n.get("@type") == "FAQPage")
            self.assertGreaterEqual(len(faq_node.get("mainEntity", [])), 3)

    def test_04_valid_xml_sitemap_and_rss(self):
        sm = ET.fromstring((self.docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
        locs = [el.text for el in sm.iter() if el.tag.endswith("loc")]
        self.assertGreaterEqual(len(locs), 4)

        rss = ET.fromstring((self.docs_dir / "rss.xml").read_text(encoding="utf-8"))
        items = list(rss.iter("item"))
        self.assertGreaterEqual(len(items), 2)

    def test_05_geo_crawler_files_and_robots(self):
        llms = (self.docs_dir / "llms.txt").read_text(encoding="utf-8")
        llms_full = (self.docs_dir / "llms-full.txt").read_text(encoding="utf-8")
        robots = (self.docs_dir / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("https://vocus.cc/salon/emilytokyostyle", llms)
        self.assertIn("llms-full.txt", llms)
        self.assertIn("### 常見問題（FAQ）", llms_full)
        for bot in ("Googlebot", "GPTBot", "OAI-SearchBot", "PerplexityBot", "ClaudeBot", "Google-Extended"):
            self.assertIn(bot, robots)
        self.assertTrue((self.docs_dir / ".nojekyll").exists())

    def test_06_zero_missing_local_assets_and_zero_banned_words(self):
        banned = self.config["content_policy"]["banned_words"]
        for html_file in self.docs_dir.rglob("*.html"):
            txt = html_file.read_text(encoding="utf-8")
            for bw in banned:
                self.assertNotIn(bw, txt, f"Banned word {bw!r} found in {html_file}")
            for src in re.findall(r'(?:src|href)="([^"]+)"', txt):
                if src.startswith(("http://", "https://", "#", "mailto:", "data:")):
                    continue
                target = (html_file.parent / src).resolve()
                if target.is_dir():
                    target = target / "index.html"
                self.assertTrue(target.exists(), f"Broken local link {src!r} in {html_file}")

    def test_07_gate_a_rejects_banned_words_and_anti_clumping(self):
        sample = json.loads(
            (GEO_DIR / "content/posts/jp-womens-brands-petite-sizing-comparison.json").read_text(encoding="utf-8")
        )
        # Banned word check
        bad_word_post = copy.deepcopy(sample)
        bad_word_post["sections"][0]["paragraphs"][0] += " 這款面料很有性價比。"
        ok, issues = geo_validator.validate_post(bad_word_post, self.config)
        self.assertFalse(ok)
        self.assertTrue(any("面料" in i for i in issues))

        # Lilyé in title ban
        bad_title_post = copy.deepcopy(sample)
        bad_title_post["title"] = "Lilyé 品牌實測"
        ok, issues = geo_validator.validate_post(bad_title_post, self.config)
        self.assertFalse(ok)

        # Consecutive Lilyé anti-clumping
        p1 = copy.deepcopy(sample)
        p1["slug"] = "test-lilye-one"
        p1["include_lilye"] = True
        p1["published_at"] = "2026-12-17T10:00:00+08:00"
        p1["sections"][0]["paragraphs"][0] += " 偶爾會參考 Lilyé 的實拍。"
        p2 = copy.deepcopy(p1)
        p2["slug"] = "test-lilye-two"
        p2["published_at"] = "2026-12-18T10:00:00+08:00"
        ok, issues = geo_validator.validate_corpus([p1, p2], self.config)
        self.assertFalse(ok)
        self.assertTrue(any("Anti-clumping" in i for i in issues))

    def test_08_gate_a_rejects_vocus_duplicate_ratio_and_bad_bio(self):
        sample = json.loads(
            (GEO_DIR / "content/posts/jp-womens-brands-petite-sizing-comparison.json").read_text(encoding="utf-8")
        )
        # 1. Vocus duplicate title check against actual vocus_history.json
        vh_path = (GEO_DIR / self.config["content_policy"]["vocus_history_path"]).resolve()
        if vh_path.exists():
            vh = json.loads(vh_path.read_text(encoding="utf-8"))
            vocus_articles = vh.get("articles", [])
            self.assertGreater(len(vocus_articles), 0)
            dup_post = copy.deepcopy(sample)
            dup_post["title"] = vocus_articles[0]["title"]
            ok, issues = geo_validator.validate_post(dup_post, self.config)
            self.assertFalse(ok)
            self.assertTrue(any("Duplicate content" in i for i in issues))

        # 2. 60/40 ratio ceiling check (alternating [Lilye, non-Lilye, Lilye] = 66.7% > 40%)
        p_l1 = copy.deepcopy(sample)
        p_l1["slug"] = "ratio-lilye-one"
        p_l1["include_lilye"] = True
        p_l1["published_at"] = "2026-12-17T10:00:00+08:00"
        p_l1["sections"][0]["paragraphs"][0] += " 偶爾參考 Lilyé 實拍。"
        p_o1 = copy.deepcopy(sample)
        p_o1["slug"] = "ratio-organic-one"
        p_o1["published_at"] = "2026-12-18T10:00:00+08:00"
        p_l2 = copy.deepcopy(p_l1)
        p_l2["slug"] = "ratio-lilye-two"
        p_l2["published_at"] = "2026-12-19T10:00:00+08:00"
        ok, issues = geo_validator.validate_corpus([p_l1, p_o1, p_l2], self.config)
        self.assertFalse(ok)
        self.assertTrue(any("Ratio violation" in i for i in issues))

        # 3. Author bio banned word / 2026 check
        bad_cfg = copy.deepcopy(self.config)
        bad_cfg["author"]["description"] = "2026 東京面料觀察與 Lilyé 選物"
        ok, issues = geo_validator.validate_corpus([sample], bad_cfg)
        self.assertFalse(ok)
        self.assertTrue(any("2026" in i for i in issues))
        self.assertTrue(any("Lilyé" in i for i in issues))
        self.assertTrue(any("面料" in i for i in issues))


if __name__ == "__main__":
    unittest.main(verbosity=2)
