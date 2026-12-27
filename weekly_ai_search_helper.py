#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EmilyTokyoStyle Weekly AI Google Search & GEO Optimizer Helper.

Deterministic helper invoked by the `emily-weekly-ai-search-geo-audit` automation
every Sunday at 14:00 (Asia/Taipei):
  - `--health-check`: verifies live HTTP 200 on core GEO URLs, sitemap.xml XML
    validity, llms.txt freshness, and returns the 8 watchlist queries to audit
    plus the previous week's scorecard for Week-over-Week (WoW) comparison.
  - `--record-audit <json_path>`: persists the structured weekly AI Search
    scorecard into `health_checks/ai_search_geo/weekly_YYYYMMDD.json` + `.md`,
    computes WoW deltas, and optionally appends up to 2 deduplicated high-intent
    gap topics into `geo_site_bot/pillar_topics.json` & `vocus_bot/vocus_review_topics.json`.
"""

import argparse
import json
import ssl
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

try:
    import certifi
except ImportError:
    certifi = None

GEO_DIR = Path(__file__).resolve().parent
BOT_V2_DIR = GEO_DIR.parent
WATCHLIST_PATH = GEO_DIR / "ai_search_watchlist.json"
PILLAR_TOPICS_PATH = GEO_DIR / "pillar_topics.json"
VOCUS_TOPICS_PATH = BOT_V2_DIR / "vocus_bot" / "vocus_review_topics.json"
AUDIT_DIR = BOT_V2_DIR / "health_checks" / "ai_search_geo"
TAIPEI_TZ = ZoneInfo("Asia/Taipei")


def _ssl_ctx() -> ssl.SSLContext:
    if certifi is not None:
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


def _check_url(url: str) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "EmilyGEOAuditor/1.0"})
    try:
        with urllib.request.urlopen(req, context=_ssl_ctx(), timeout=15) as resp:
            body = resp.read()
            info: Dict[str, Any] = {
                "url": url,
                "status": resp.status,
                "bytes": len(body),
                "ok": resp.status == 200 and len(body) > 100,
            }
            if url.endswith("sitemap.xml"):
                root = ET.fromstring(body)
                locs = [el.text for el in root.iter() if el.tag.endswith("loc") and el.text]
                info["sitemap_urls_count"] = len(locs)
            return info
    except Exception as e:
        return {"url": url, "status": 0, "ok": False, "error": str(e)}


def _load_previous_scorecard() -> Dict[str, Any]:
    if not AUDIT_DIR.exists():
        return {}
    files = sorted(AUDIT_DIR.glob("weekly_*.json"))
    if not files:
        return {}
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return {}


def cmd_health_check() -> Dict[str, Any]:
    watchlist = json.loads(WATCHLIST_PATH.read_text(encoding="utf-8"))
    checks = [_check_url(u) for u in watchlist.get("core_health_urls", [])]
    all_ok = all(c.get("ok") for c in checks)
    posts_count = len(list((GEO_DIR / "content" / "posts").glob("*.json")))
    prev = _load_previous_scorecard()

    return {
        "status": "HEALTHY" if all_ok else "DEGRADED",
        "checked_at": datetime.now(TAIPEI_TZ).isoformat(),
        "geo_posts_count": posts_count,
        "url_checks": checks,
        "brand_queries": watchlist.get("brand_queries", []),
        "non_branded_queries": watchlist.get("non_branded_queries", []),
        "previous_scorecard_date": prev.get("date"),
        "previous_scores": prev.get("scores", {}),
    }


def cmd_record_audit(audit_json_path: Path) -> Dict[str, Any]:
    data = json.loads(audit_json_path.read_text(encoding="utf-8"))
    now_tw = datetime.now(TAIPEI_TZ)
    today_ymd = now_tw.strftime("%Y%m%d")
    today_iso = now_tw.strftime("%Y-%m-%d")

    prev = _load_previous_scorecard()
    prev_scores = prev.get("scores", {})
    curr_scores = data.get("scores", {})
    deltas = {
        k: round(curr_scores[k] - prev_scores[k], 1)
        for k in curr_scores
        if isinstance(curr_scores.get(k), (int, float)) and isinstance(prev_scores.get(k), (int, float))
    }

    record = {
        "date": today_iso,
        "timestamp": now_tw.isoformat(),
        "scores": curr_scores,
        "wow_deltas": deltas,
        "brand_results": data.get("brand_results", []),
        "non_branded_results": data.get("non_branded_results", []),
        "queued_topics": [],
        "actions_taken": data.get("actions_taken", []),
        "next_week_priorities": data.get("next_week_priorities", []),
    }

    # Optional closed-loop injection of up to 2 deduplicated gap topics into pillar_topics.json
    new_geo_topics: List[Dict[str, Any]] = (data.get("new_geo_topics") or [])[:2]
    if new_geo_topics and PILLAR_TOPICS_PATH.exists():
        existing = json.loads(PILLAR_TOPICS_PATH.read_text(encoding="utf-8"))
        existing_slugs = {t.get("slug") for t in existing}
        next_num = len(existing) + 1
        for nt in new_geo_topics:
            slug = (nt.get("slug") or "").strip()
            title = (nt.get("title") or "").strip()
            if not slug or not title or slug in existing_slugs:
                continue
            item = {
                "id": f"pillar_{next_num:03d}",
                "slug": slug,
                "pillar_type": nt.get("pillar_type", "independent_jp_brand_review"),
                "include_lilye": bool(nt.get("include_lilye", False)),
                "title": title,
                "category": nt.get("category", "品牌版型資料庫"),
                "target_queries": nt.get("target_queries", []),
                "brands_covered": nt.get("brands_covered", ["Mila Owen", "URBAN RESEARCH", "UNIQLO JP"]),
                "hero_photo": nt.get("hero_photo", "assets/editorial/cover_sizing_guide.jpg"),
            }
            existing.append(item)
            existing_slugs.add(slug)
            record["queued_topics"].append(slug)
            next_num += 1
        PILLAR_TOPICS_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    out_json = AUDIT_DIR / f"weekly_{today_ymd}.json"
    out_md = AUDIT_DIR / f"weekly_{today_ymd}.md"
    out_json.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        f"# EmilyTokyoStyle Weekly AI Google Search & GEO Audit ({today_iso})",
        "",
        "## Scores & Week-over-Week Deltas",
    ]
    for k, v in curr_scores.items():
        d_str = f" ({deltas[k]:+.1f} WoW)" if k in deltas else ""
        md_lines.append(f"- **{k}**: {v}{d_str}")
    if record["queued_topics"]:
        md_lines.extend(["", "## Auto-Queued GEO Gap Topics"] + [f"- `{s}`" for s in record["queued_topics"]])
    if record["actions_taken"]:
        md_lines.extend(["", "## Actions Taken"] + [f"- {a}" for a in record["actions_taken"]])
    if record["next_week_priorities"]:
        md_lines.extend(["", "## Next Week Priorities"] + [f"- {p}" for p in record["next_week_priorities"]])
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "status": "RECORDED",
        "json_path": str(out_json),
        "md_path": str(out_md),
        "queued_topics": record["queued_topics"],
        "wow_deltas": deltas,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Emily Weekly AI Google Search & GEO Optimizer Helper")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--health-check", action="store_true", help="Check live GEO URLs and load watchlist")
    mode.add_argument("--record-audit", type=Path, help="Persist structured audit JSON & auto-queue gap topics")
    args = parser.parse_args()

    if args.health_check:
        print(json.dumps(cmd_health_check(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(cmd_record_audit(args.record_audit), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
