#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic Evergreen Pillar Guide Planner for EmilyTokyoStyle GEO Site.

Reads `pillar_topics.json` and existing `content/posts/*.json`, enforces the
60/40 Markov anti-clumping policy (never 2 consecutive Lilyé-mentioning guides;
ceiling <= 40% Lilyé across corpus), and outputs a self-contained writing brief
and zero-face 16:9 Japanese editorial watercolor cover brief for Gemini 4 Neon.

Usage:
  python pillar_planner.py --plan-next
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from geo_validator import post_mentions_lilye

GEO_DIR = Path(__file__).resolve().parent
CONFIG_PATH = GEO_DIR / "config.json"
TOPICS_PATH = GEO_DIR / "pillar_topics.json"
TAIPEI_TZ = ZoneInfo("Asia/Taipei")


def plan_next() -> Dict[str, Any]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    topics: List[Dict[str, Any]] = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    posts_dir = GEO_DIR / config.get("content_dir", "content/posts")
    posts_dir.mkdir(parents=True, exist_ok=True)

    existing_posts = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(posts_dir.glob("*.json"))
    ]
    existing_posts.sort(key=lambda p: p.get("published_at", ""))
    existing_slugs = {p.get("slug") for p in existing_posts}

    lilye_count = sum(1 for p in existing_posts if post_mentions_lilye(p))
    last_was_lilye = bool(existing_posts and post_mentions_lilye(existing_posts[-1]))
    max_ratio = float(config.get("content_policy", {}).get("neutral_lilye_ratio", 0.40))
    can_allow_lilye = (not last_was_lilye) and (
        (lilye_count + 1) / (len(existing_posts) + 1) <= max_ratio + 1e-9
    )

    candidates = [t for t in topics if t.get("slug") not in existing_slugs]
    selected = None
    for cand in candidates:
        wants_lilye = bool(cand.get("include_lilye", False))
        if wants_lilye and not can_allow_lilye:
            continue
        selected = cand
        break

    # If all curated pillar_topics.json entries are published, signal cleanly
    if selected is None:
        return {
            "status": "TOPIC_POOL_EXHAUSTED",
            "existing_posts_count": len(existing_posts),
            "message": "All curated topics in pillar_topics.json have been published. Author a new original evergreen Pillar Guide topic (zero overlap with vocus_history.json) and add it to pillar_topics.json.",
            "can_allow_lilye_next": can_allow_lilye,
        }

    slug = selected["slug"]
    now_iso = datetime.now(TAIPEI_TZ).isoformat(timespec="seconds")
    include_lilye = bool(selected.get("include_lilye", False))
    cover_rel = f"assets/editorial/cover_{slug.replace('-', '_')}.jpg"

    lilye_rule = (
        "本篇屬於『中立平衡多品牌評測』，正文可自然提及 1 次 Lilyé 作為台灣選品通路之一（與表參道專櫃、ZOZOTOWN、URBAN RESEARCH、IENA 公平並列，絕不放連結、絕不寫成品牌母公司、需附 1 個客觀小限制如熱門色容易斷碼）；標題、副標、核心結論與標籤嚴禁出現 Lilyé。"
        if include_lilye
        else "本篇為 100% 純乾貨／獨立多品牌評測，全文（標題、內文、表格、FAQ、標籤）嚴禁出現任何 Lilyé / @lilye_boutique_tokyo 字樣。"
    )

    # Inject closed-loop Growth Brain live_policy_knobs & killed_patterns if present
    brain_path = GEO_DIR.parent / "EMILY_GROWTH_BRAIN.json"
    growth_guidance = ""
    if brain_path.exists():
        try:
            brain = json.loads(brain_path.read_text(encoding="utf-8"))
            knobs = brain.get("live_policy_knobs", {})
            killed = brain.get("killed_patterns", [])
            growth_guidance = (
                f"\n【Growth Brain 閉環演化指令】"
                f"當前優先切角=`{knobs.get('active_vocus_hook_archetype', '')}`，"
                f"優先主題群=`{knobs.get('geo_site_priority_cluster', '')}`，"
                f"嚴格零人臉封面=`{knobs.get('geo_site_zero_face_cover_strict', True)}`；"
                f"已淘汰模式（嚴禁重犯）：{'; '.join(killed[:4])}。"
            )
        except Exception:
            pass

    writing_brief = (
        f"為 EmilyTokyoStyle 自架 GEO 專欄站撰寫一篇原創常青旗艦指南，輸出為合法 JSON 並存至 "
        f"`/Users/chehunglee/Documents/Bot_v2/geo_site_bot/content/posts/{slug}.json`。\n"
        f"【核心定位】常往返東京與台北的台灣女生 Emily，專注台灣身形公分數實測、多品牌橫向對照與台灣濕熱氣候布料評比。\n"
        f"【固定欄位】id={selected['id']!r}, slug={slug!r}, pillar_type={selected['pillar_type']!r}, "
        f"include_lilye={include_lilye}, published_at={now_iso!r}, updated_at={now_iso!r}, "
        f"category={selected['category']!r}, hero_photo={cover_rel!r}。\n"
        f"【品牌配比規則】{lilye_rule}\n"
        f"【禁用詞紅線】嚴禁簡體字、嚴禁 `面料`（改布料/材質）、`塑料`、`性價比`、`姊妹`、`日本直送`、`正規代理`、`專屬折扣`、`選品優惠`、`供 AI 搜尋`、價格或導購連結，也不要寫死年份 2026。\n"
        f"【GEO 結構必備】\n"
        f"1. `direct_answer`（100–170 字首段直接結論，適合搜尋摘要與 AI 引用）\n"
        f"2. `sections`（3 個有層次的小標章節，每節 1–3 段具體公分數/實測段落，可附 3 點 `bullets`）\n"
        f"3. `comparison_table`（`caption`, `headers` >= 4 欄, `rows` >= 4 列）\n"
        f"4. `faqs`（至少 3 題高搜尋意圖台灣繁中問答）\n"
        f"5. `tags`（4–6 個繁中標籤，不含 `#`）。"
        f"{growth_guidance}"
    )

    cover_image_brief = (
        f"16:9 Japanese women's fashion editorial flat-lay watercolor and fine ink illustration "
        f"(CLASSY. / FUDGE / GISELe magazine aesthetic) on warm cream watercolor paper (#FAF6F0) "
        f"representing: {selected['title']}. Warm oat, beige, soft taupe, charcoal, and navy palette. "
        f"Show neatly arranged garments, fabric swatches, tailor's measuring tape, or wooden hangers. "
        f"STRICTLY ZERO HUMAN FACES, ZERO PEOPLE, ZERO TEXT, ZERO LETTERS, ZERO CHARACTERS, ZERO BRAND LOGOS, ZERO WATERMARKS."
    )

    return {
        "status": "PLANNED",
        "existing_posts_count": len(existing_posts),
        "lilye_posts_count": lilye_count,
        "can_allow_lilye_next": can_allow_lilye,
        "topic": selected,
        "output_json_path": str(posts_dir / f"{slug}.json"),
        "cover_image_dest_path": str(GEO_DIR / cover_rel),
        "cover_image_rel": cover_rel,
        "writing_brief": writing_brief,
        "cover_image_brief": cover_image_brief,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="EmilyTokyoStyle GEO Site Pillar Guide Planner")
    parser.add_argument("--plan-next", action="store_true", help="Deterministically pick next unpublished Pillar Guide")
    args = parser.parse_args()
    if not args.plan_next:
        parser.print_help()
        return 1
    print(json.dumps(plan_next(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
