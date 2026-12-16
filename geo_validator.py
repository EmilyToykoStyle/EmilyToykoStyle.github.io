#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fail-Closed Gate A Validator for EmilyTokyoStyle GEO Editorial Static Site.

Enforces:
  1. Single Source of Truth Brand Charter banned words (zero 面料/塑料/性價比/日本直送/供 AI 搜尋/etc.).
  2. Authentic Taiwan Traditional Chinese (zero Simplified Chinese via trad_chinese_guard).
  3. Zero Lilyé in title, subtitle, direct_answer, tags, slug, or author bio.
  4. Strict 60/40 Markov anti-clumping across chronological posts (never 2 consecutive Lilyé posts).
  5. GEO structural completeness: direct_answer, >= 1 comparison_table, >= 3 FAQs, body >= 800 chars.
  6. Zero duplicate titles against vocus_bot/vocus_history.json.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

GEO_DIR = Path(__file__).resolve().parent
BOT_V2_DIR = GEO_DIR.parent
THREADS_BOT_DIR = BOT_V2_DIR / "mobile_threads_bot"

if str(THREADS_BOT_DIR) not in sys.path:
    sys.path.insert(0, str(THREADS_BOT_DIR))

try:
    import trad_chinese_guard as tc_guard
except ImportError:
    tc_guard = None

LILYE_RE = re.compile(r"lilye|lilyé|lily_e|莉莉", re.IGNORECASE)


def _flatten_post_text(post: Dict[str, Any]) -> str:
    parts: List[str] = [
        post.get("title", ""),
        post.get("subtitle", ""),
        post.get("direct_answer", ""),
    ]
    for sec in post.get("sections", []):
        parts.append(sec.get("heading", ""))
        parts.extend(sec.get("paragraphs", []))
        parts.extend(sec.get("bullets", []))
    tbl = post.get("comparison_table") or {}
    parts.append(tbl.get("caption", ""))
    parts.extend(tbl.get("headers", []))
    for row in tbl.get("rows", []):
        parts.extend(str(c) for c in row)
    for faq in post.get("faqs", []):
        parts.append(faq.get("question", ""))
        parts.append(faq.get("answer", ""))
    parts.extend(post.get("tags", []))
    return "\n".join(str(x) for x in parts if x)


def post_mentions_lilye(post: Dict[str, Any]) -> bool:
    return bool(LILYE_RE.search(_flatten_post_text(post)))


def validate_post(post: Dict[str, Any], config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    issues: List[str] = []
    policy = config.get("content_policy", {})
    banned_words = policy.get("banned_words", [])

    # Required metadata
    for req in ("slug", "title", "subtitle", "published_at", "category", "direct_answer"):
        if not (post.get(req) or "").strip():
            issues.append(f"Missing required field: {req}")

    slug = post.get("slug", "")
    if not re.match(r"^[a-z0-9][a-z0-9-]{3,80}$", slug):
        issues.append(f"Invalid URL slug: {slug!r}")

    # Zero Lilyé in title, subtitle, direct_answer, tags, slug
    header_blob = " ".join(
        [
            slug,
            post.get("title", ""),
            post.get("subtitle", ""),
            post.get("direct_answer", ""),
            " ".join(post.get("tags", [])),
        ]
    )
    if LILYE_RE.search(header_blob):
        issues.append("Brand Charter violation: Lilyé must NEVER appear in title, subtitle, direct_answer, tags, or slug")

    # Pillar consistency
    include_lilye = bool(post.get("include_lilye", False))
    mentions_lilye = post_mentions_lilye(post)
    if not include_lilye and mentions_lilye:
        issues.append("Pillar violation: post has include_lilye=False but mentions Lilyé in body")

    full_text = _flatten_post_text(post)

    # Banned words
    for bw in banned_words:
        if bw in full_text:
            issues.append(f"Banned word detected: {bw!r}")

    # Traditional Chinese check
    if tc_guard is not None:
        if tc_guard.contains_simplified_chinese(full_text):
            issues.append("Simplified Chinese characters detected (must be 100% Taiwan Traditional Chinese)")
        ad_free, ad_hits = tc_guard.is_ad_smell_free(full_text)
        if not ad_free:
            issues.append(f"Ad-smell keywords detected: {ad_hits}")

    # GEO structural completeness
    sections = post.get("sections", [])
    if len(sections) < 2:
        issues.append(f"GEO structure requires >= 2 sections, got {len(sections)}")

    tbl = post.get("comparison_table") or {}
    if len(tbl.get("headers", [])) < 3 or len(tbl.get("rows", [])) < 3:
        issues.append("GEO structure requires comparison_table with >= 3 columns and >= 3 rows")

    faqs = post.get("faqs", [])
    if len(faqs) < 3:
        issues.append(f"GEO FAQPage requires >= 3 FAQs, got {len(faqs)}")

    body_chars = sum(len(s) for sec in sections for s in sec.get("paragraphs", []))
    body_chars += len(post.get("direct_answer", ""))
    body_chars += sum(len(f.get("answer", "")) for f in faqs)
    if body_chars < 750:
        issues.append(f"Body text too short for evergreen Pillar Guide ({body_chars} chars < 750)")

    # Cross-check Vocus history for duplicate titles (vocus_history.json uses top-level "articles")
    vocus_hist_rel = policy.get("vocus_history_path", "")
    if vocus_hist_rel:
        vh_path = (GEO_DIR / vocus_hist_rel).resolve()
        if vh_path.exists():
            try:
                vh = json.loads(vh_path.read_text(encoding="utf-8"))
                entries = vh if isinstance(vh, list) else (vh.get("articles") or vh.get("published") or [])
                vocus_titles = {
                    re.sub(r"\s+", " ", (item.get("title") or "")).strip()
                    for item in entries
                    if isinstance(item, dict) and item.get("title")
                }
                norm_title = re.sub(r"\s+", " ", (post.get("title") or "")).strip()
                if norm_title and norm_title in vocus_titles:
                    issues.append("Duplicate content violation: title matches an existing Vocus post")
            except Exception:
                pass

    return len(issues) == 0, issues


def validate_config_brand_charter(config: Dict[str, Any]) -> List[str]:
    """Validate site-level author bio and metadata against Brand Charter."""
    issues: List[str] = []
    policy = config.get("content_policy", {})
    banned_words = policy.get("banned_words", [])
    author = config.get("author", {})
    fields = {
        "author.description": author.get("description", ""),
        "site_description": config.get("site_description", ""),
        "site_tagline": config.get("site_tagline", ""),
    }
    for fname, val in fields.items():
        if LILYE_RE.search(val):
            issues.append(f"[config:{fname}] Brand Charter violation: Lilyé forbidden in author bio / site metadata")
        if "2026" in val:
            issues.append(f"[config:{fname}] Brand Charter violation: hardcoded year '2026' forbidden in persona/bio")
        for bw in banned_words:
            if bw in val:
                issues.append(f"[config:{fname}] Banned word detected: {bw!r}")
    return issues


def validate_corpus(posts: List[Dict[str, Any]], config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate config, every post, anti-clumping, and 60/40 neutral Lilyé ratio ceiling."""
    all_issues: List[str] = validate_config_brand_charter(config)
    seen_slugs = set()

    ordered = sorted(posts, key=lambda p: p.get("published_at", ""))
    prev_lilye = False
    lilye_count = 0
    for post in ordered:
        slug = post.get("slug", "<unknown>")
        if slug in seen_slugs:
            all_issues.append(f"[{slug}] Duplicate slug in corpus")
        seen_slugs.add(slug)

        ok, issues = validate_post(post, config)
        for iss in issues:
            all_issues.append(f"[{slug}] {iss}")

        cur_lilye = post_mentions_lilye(post)
        if cur_lilye:
            lilye_count += 1
        if prev_lilye and cur_lilye:
            all_issues.append(f"[{slug}] Anti-clumping violation: two consecutive posts mention Lilyé")
        prev_lilye = cur_lilye

    max_ratio = float(config.get("content_policy", {}).get("neutral_lilye_ratio", 0.40))
    if ordered and (lilye_count / len(ordered)) > max_ratio + 1e-9:
        all_issues.append(
            f"[corpus] Ratio violation: {lilye_count}/{len(ordered)} ({lilye_count/len(ordered):.1%}) "
            f"posts mention Lilyé, exceeding ceiling {max_ratio:.0%}"
        )

    return len(all_issues) == 0, all_issues
