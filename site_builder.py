#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EmilyTokyoStyle Self-Hosted GEO Editorial Static Site Builder (Zero Dependencies).

Compiles validated JSON Pillar Guides in `content/posts/*.json` into a complete,
Japanese-magazine-grade static website in `docs/` ready for GitHub Pages or
Cloudflare Pages:
  - Semantic HTML5 pages: index.html, about/index.html, posts/<slug>/index.html
  - Full JSON-LD Structured Data:
      * WebSite + Person (with sameAs Entity Graph) on Home & About
      * Article / BlogPosting + FAQPage + BreadcrumbList on every Pillar Guide
  - GEO / AI Crawler Artifacts:
      * /llms.txt (concise structured directory)
      * /llms-full.txt (complete clean Markdown knowledge corpus)
      * /sitemap.xml (valid XML sitemap)
      * /rss.xml (valid RSS 2.0 feed)
      * /robots.txt (explicitly welcomes Googlebot, GPTBot, OAI-SearchBot,
        PerplexityBot, ClaudeBot, Google-Extended)
      * /.nojekyll (clean GitHub Pages serving)
  - Fail-closed Gate A validation via geo_validator.py before writing output.

Usage:
  python site_builder.py --build [--base-url https://...]
  python site_builder.py --build --deploy
"""

import argparse
import html
import json
import shutil
import subprocess
import sys
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from geo_validator import validate_corpus

GEO_DIR = Path(__file__).resolve().parent
CONFIG_PATH = GEO_DIR / "config.json"
TAIPEI_TZ = ZoneInfo("Asia/Taipei")


def _e(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def _json_ld_script(obj: Any) -> str:
    payload = json.dumps(obj, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def _build_css(tokens: Dict[str, str]) -> str:
    return f"""/* EmilyTokyoStyle — Certified Editorial Design Tokens */
:root {{
  --bg-cream: {tokens.get("bg_cream", "#FAF6F0")};
  --card-warm: {tokens.get("card_warm", "#F2EBE1")};
  --ink-dark: {tokens.get("ink_dark", "#2B231E")};
  --ink-body: {tokens.get("ink_body", "#443A33")};
  --ink-muted: {tokens.get("ink_muted", "#928070")};
  --accent-taupe: {tokens.get("accent_taupe", "#A88B72")};
  --border-hair: {tokens.get("border_hair", "#DDD3C6")};
  --white: #FFFFFF;
  --max-w: 880px;
}}

* {{ box-sizing: border-box; }}

html {{
  background: var(--bg-cream);
  color: var(--ink-body);
  font-family: "Noto Serif TC", "Songti TC", "PMingLiU", serif;
  font-size: 16.5px;
  line-height: 1.88;
  -webkit-font-smoothing: antialiased;
}}

body {{
  margin: 0;
  background: var(--bg-cream);
  color: var(--ink-body);
}}

a {{
  color: var(--ink-dark);
  text-decoration: underline;
  text-decoration-color: var(--border-hair);
  text-underline-offset: 4px;
  transition: color 0.18s ease, text-decoration-color 0.18s ease;
}}

a:hover {{
  color: var(--accent-taupe);
  text-decoration-color: var(--accent-taupe);
}}

.site-header {{
  position: sticky;
  top: 0;
  z-index: 20;
  background: rgba(250, 246, 240, 0.94);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border-hair);
}}

.header-inner {{
  max-width: var(--max-w);
  margin: 0 auto;
  padding: 16px 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}}

.brand {{
  font-family: "PT Serif", "Noto Serif TC", serif;
  font-size: 1.05rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  font-weight: 700;
  text-decoration: none;
  color: var(--ink-dark);
}}

.site-nav {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 20px;
  font-size: 0.9rem;
}}

.site-nav a {{
  text-decoration: none;
  color: var(--ink-muted);
  white-space: nowrap;
}}

.site-nav a:hover, .site-nav a.active {{
  color: var(--ink-dark);
}}

main {{
  max-width: var(--max-w);
  margin: 0 auto;
  padding: 36px 22px 72px;
}}

.hero {{
  display: grid;
  grid-template-columns: 150px 1fr;
  gap: 28px;
  align-items: center;
  padding: 28px 30px;
  background: var(--card-warm);
  border: 1px solid var(--border-hair);
  border-radius: 16px;
  margin-bottom: 42px;
}}

.hero-avatar {{
  width: 150px;
  height: 150px;
  border-radius: 50%;
  object-fit: cover;
  border: 3px solid var(--white);
  box-shadow: 0 4px 18px rgba(43, 35, 30, 0.08);
}}

.kicker {{
  font-family: "PT Serif", serif;
  font-size: 0.78rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--accent-taupe);
  margin: 0 0 8px;
}}

h1 {{
  font-size: 1.85rem;
  line-height: 1.38;
  color: var(--ink-dark);
  font-weight: 600;
  margin: 0 0 12px;
}}

h2 {{
  font-size: 1.36rem;
  line-height: 1.45;
  color: var(--ink-dark);
  font-weight: 600;
  margin: 42px 0 14px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border-hair);
}}

h3 {{
  font-size: 1.1rem;
  color: var(--ink-dark);
  font-weight: 600;
  margin: 22px 0 8px;
}}

.subtitle {{
  color: var(--ink-muted);
  font-size: 0.98rem;
  margin: 0 0 16px;
}}

.social-pills {{
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}}

.pill {{
  display: inline-block;
  padding: 4px 13px;
  border-radius: 999px;
  background: var(--bg-cream);
  border: 1px solid var(--border-hair);
  font-size: 0.82rem;
  color: var(--ink-body);
  text-decoration: none;
}}

.pill:hover {{
  border-color: var(--accent-taupe);
  color: var(--ink-dark);
}}

.post-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
  gap: 24px;
}}

.post-card {{
  background: var(--white);
  border: 1px solid var(--border-hair);
  border-radius: 14px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}}

.post-card:hover {{
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(43, 35, 30, 0.06);
}}

.post-card img {{
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  object-position: center;
  display: block;
}}

.post-card-body {{
  padding: 20px 22px 24px;
  display: flex;
  flex-direction: column;
  flex: 1;
}}

.meta-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  font-size: 0.82rem;
  color: var(--ink-muted);
  margin-bottom: 10px;
}}

.cat-badge {{
  background: var(--card-warm);
  color: var(--accent-taupe);
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
}}

.post-card h3 {{
  margin: 0 0 10px;
  font-size: 1.12rem;
  line-height: 1.48;
}}

.post-card h3 a {{
  text-decoration: none;
}}

.post-card p {{
  margin: 0;
  font-size: 0.9rem;
  color: var(--ink-muted);
}}

.breadcrumb {{
  font-size: 0.84rem;
  color: var(--ink-muted);
  margin-bottom: 18px;
}}

.breadcrumb a {{
  color: var(--ink-muted);
  text-decoration: none;
}}

.article-hero-img {{
  width: 100%;
  aspect-ratio: 16 / 9;
  max-height: 500px;
  object-fit: cover;
  object-position: center;
  border-radius: 14px;
  border: 1px solid var(--border-hair);
  margin: 18px 0 28px;
}}

.direct-answer {{
  background: var(--card-warm);
  border-left: 4px solid var(--accent-taupe);
  border-radius: 0 12px 12px 0;
  padding: 20px 24px;
  margin: 24px 0 32px;
}}

.direct-answer-label {{
  font-size: 0.82rem;
  letter-spacing: 0.08em;
  color: var(--accent-taupe);
  font-weight: 600;
  margin-bottom: 8px;
}}

.direct-answer p {{
  margin: 0;
  color: var(--ink-dark);
}}

.table-wrap {{
  overflow-x: auto;
  margin: 24px 0 34px;
  background: var(--white);
  border: 1px solid var(--border-hair);
  border-radius: 12px;
}}

table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
  min-width: 560px;
}}

caption {{
  text-align: left;
  padding: 14px 18px 10px;
  font-weight: 600;
  color: var(--ink-dark);
  background: var(--card-warm);
  border-bottom: 1px solid var(--border-hair);
}}

th, td {{
  padding: 12px 16px;
  text-align: left;
  border-bottom: 1px solid var(--border-hair);
  vertical-align: top;
}}

th {{
  background: #F7F2EA;
  color: var(--ink-dark);
  font-weight: 600;
}}

tr:last-child td {{
  border-bottom: none;
}}

.bullet-list {{
  padding-left: 20px;
  margin: 12px 0 20px;
}}

.bullet-list li {{
  margin-bottom: 8px;
}}

.faq-list {{
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 18px 0 36px;
}}

details.faq-item {{
  background: var(--white);
  border: 1px solid var(--border-hair);
  border-radius: 12px;
  padding: 16px 20px;
}}

details.faq-item summary {{
  cursor: pointer;
  font-weight: 600;
  color: var(--ink-dark);
  list-style: none;
}}

details.faq-item summary::before {{
  content: "Q. ";
  color: var(--accent-taupe);
  font-family: "PT Serif", serif;
}}

details.faq-item p {{
  margin: 12px 0 0;
  padding-top: 10px;
  border-top: 1px solid var(--border-hair);
  color: var(--ink-body);
}}

.author-box {{
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 22px 24px;
  background: var(--card-warm);
  border: 1px solid var(--border-hair);
  border-radius: 14px;
  margin-top: 44px;
}}

.author-box img {{
  width: 76px;
  height: 76px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  border: 2px solid var(--white);
}}

.photo-strip {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 18px;
  margin: 24px 0 32px;
}}

.photo-strip img {{
  width: 100%;
  aspect-ratio: 16 / 10;
  object-fit: cover;
  border-radius: 12px;
  border: 1px solid var(--border-hair);
}}

.site-footer {{
  border-top: 1px solid var(--border-hair);
  padding: 28px 22px 42px;
  text-align: center;
  font-size: 0.84rem;
  color: var(--ink-muted);
}}

@media (max-width: 640px) {{
  .header-inner {{
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
    padding: 14px 18px;
  }}
  .site-nav {{
    gap: 8px 16px;
    font-size: 0.86rem;
  }}
  .hero {{
    grid-template-columns: 1fr;
    text-align: center;
    padding: 24px 20px;
  }}
  .hero-avatar {{
    margin: 0 auto;
  }}
  .social-pills {{
    justify-content: center;
  }}
  h1 {{
    font-size: 1.52rem;
  }}
  .author-box {{
    flex-direction: column;
    text-align: center;
  }}
}}
"""


def _person_schema(config: Dict[str, Any], base_url: str) -> Dict[str, Any]:
    author = config["author"]
    return {
        "@type": "Person",
        "@id": f"{base_url}/#emily-person",
        "name": author["name"],
        "alternateName": author["alternate_name"],
        "jobTitle": author["job_title"],
        "description": author["description"],
        "url": f"{base_url}/about/",
        "image": f"{base_url}/{author['avatar']}",
        "sameAs": author["same_as"],
    }


def _website_schema(config: Dict[str, Any], base_url: str) -> Dict[str, Any]:
    return {
        "@type": "WebSite",
        "@id": f"{base_url}/#website",
        "name": config["site_name"],
        "alternateName": config["site_short_name"],
        "description": config["site_description"],
        "url": f"{base_url}/",
        "inLanguage": config.get("language", "zh-Hant-TW"),
        "publisher": {"@id": f"{base_url}/#emily-person"},
    }


def _page_shell(
    *,
    title: str,
    description: str,
    canonical_url: str,
    og_image: str,
    root_rel: str,
    active_nav: str,
    config: Dict[str, Any],
    json_ld_blocks: List[Any],
    body_html: str,
    og_type: str = "website",
) -> str:
    ld_html = "\n  ".join(_json_ld_script(b) for b in json_ld_blocks)
    gsc_token = (config.get("google_site_verification") or "").strip()
    gsc_meta = (
        f'\n  <meta name="google-site-verification" content="{_e(gsc_token)}" />'
        if gsc_token
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="{_e(config.get('language', 'zh-Hant-TW'))}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />{gsc_meta}
  <title>{_e(title)}</title>
  <meta name="description" content="{_e(description)}" />
  <link rel="canonical" href="{_e(canonical_url)}" />
  <meta property="og:type" content="{_e(og_type)}" />
  <meta property="og:site_name" content="{_e(config['site_short_name'])}" />
  <meta property="og:title" content="{_e(title)}" />
  <meta property="og:description" content="{_e(description)}" />
  <meta property="og:url" content="{_e(canonical_url)}" />
  <meta property="og:image" content="{_e(og_image)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_e(title)}" />
  <meta name="twitter:description" content="{_e(description)}" />
  <meta name="twitter:image" content="{_e(og_image)}" />
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23FAF6F0' stroke='%23DDD3C6' stroke-width='3'/%3E%3Ctext x='50%25' y='54%25' dominant-baseline='middle' text-anchor='middle' font-family='Georgia,serif' font-size='34' fill='%232B231E'%3EE%3C/text%3E%3C/svg%3E" />
  <link rel="alternate" type="application/rss+xml" title="{_e(config['site_short_name'])} RSS" href="{root_rel}rss.xml" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@500;600;700&family=PT+Serif:wght@400;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{root_rel}styles.css" />
  {ld_html}{
    f'{chr(10)}  <script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{{"token": "{_e(config.get("cloudflare_beacon_token", ""))}"}}\'></script>'
    if config.get("cloudflare_beacon_token")
    else ""
  }{
    f'{chr(10)}  <script data-goatcounter="https://{_e(config.get("goatcounter_code", ""))}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>'
    if config.get("goatcounter_code")
    else ""
  }
</head>
<body>
  <header class="site-header">
    <div class="header-inner">
      <a class="brand" href="{root_rel or './'}">{_e(config['site_short_name'])}</a>
      <nav class="site-nav" aria-label="主導覽">
        <a href="{root_rel or './'}" class="{'active' if active_nav == 'home' else ''}">指南總覽</a>
        <a href="{root_rel}posts/jp-brand-sizing-matrix-taiwan-women/" class="{'active' if active_nav == 'tool' else ''}">尺碼速查工具</a>
        <a href="{root_rel}about/" class="{'active' if active_nav == 'about' else ''}">關於 Emily</a>
        <a href="https://vocus.cc/salon/emilytokyostyle" target="_blank" rel="noopener noreferrer">方格子專欄</a>
      </nav>
    </div>
  </header>
  <main>
{body_html}
  </main>
  <footer class="site-footer">
    <p>&copy; {datetime.now(TAIPEI_TZ).year} {_e(config['site_short_name'])} ・ 常往返東京與台北的日系穿搭與版型實測資料庫</p>
    <p>
      <a href="https://vocus.cc/salon/emilytokyostyle" target="_blank" rel="noopener noreferrer">Vocus 方格子</a> ・
      <a href="https://www.threads.com/@emilytokyostyle" target="_blank" rel="noopener noreferrer">Threads</a> ・
      <a href="https://www.instagram.com/emilytokyostyle/" target="_blank" rel="noopener noreferrer">Instagram</a> ・
      <a href="{root_rel}rss.xml">RSS</a> ・
      <a href="{root_rel}sitemap.xml">Sitemap</a> ・
      <a href="{root_rel}llms.txt">llms.txt</a>
    </p>
  </footer>
</body>
</html>
"""


def _render_home(posts: List[Dict[str, Any]], config: Dict[str, Any], base_url: str) -> str:
    author = config["author"]
    cards_html = []
    for p in posts:
        date_str = (p.get("published_at") or "")[:10]
        hero = p.get("hero_photo", author["avatar"])
        cards_html.append(
            f"""      <article class="post-card">
        <a href="posts/{_e(p['slug'])}/">
          <img src="{_e(hero)}" alt="{_e(p['title'])}" loading="lazy" />
        </a>
        <div class="post-card-body">
          <div class="meta-row">
            <span class="cat-badge">{_e(p['category'])}</span>
            <time datetime="{_e(p['published_at'])}">{_e(date_str)}</time>
          </div>
          <h3><a href="posts/{_e(p['slug'])}/">{_e(p['title'])}</a></h3>
          <p>{_e(p['subtitle'])}</p>
        </div>
      </article>"""
        )

    body = f"""    <section class="hero">
      <img class="hero-avatar" src="{_e(author['avatar'])}" alt="{_e(author['alternate_name'])}" />
      <div>
        <p class="kicker">Tokyo &amp; Taipei Editorial Fitting Database</p>
        <h1>{_e(config['site_name'])}</h1>
        <p class="subtitle">{_e(author['description'])}</p>
        <div class="social-pills">
          <a class="pill" href="https://vocus.cc/salon/emilytokyostyle" target="_blank" rel="noopener noreferrer">方格子深度專欄</a>
          <a class="pill" href="https://www.threads.com/@emilytokyostyle" target="_blank" rel="noopener noreferrer">Threads @emilytokyostyle</a>
          <a class="pill" href="https://www.instagram.com/emilytokyostyle/" target="_blank" rel="noopener noreferrer">Instagram 圖卡筆記</a>
        </div>
      </div>
    </section>

    <section aria-labelledby="guides-heading">
      <h2 id="guides-heading">旗艦常青指南與品牌版型實測</h2>
      <div class="post-grid">
{chr(10).join(cards_html)}
      </div>
    </section>"""

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            _website_schema(config, base_url),
            _person_schema(config, base_url),
        ],
    }
    return _page_shell(
        title=config["site_name"],
        description=config["site_description"],
        canonical_url=f"{base_url}/",
        og_image=f"{base_url}/assets/editorial/og_default_emily.jpg",
        root_rel="",
        active_nav="home",
        config=config,
        json_ld_blocks=[graph],
        body_html=body,
    )


def _render_about(config: Dict[str, Any], base_url: str) -> str:
    author = config["author"]
    photos = [
        ("assets/editorial/about_select_shop_rack.jpg", "東京代官山選物店木質衣架與大地色單品實拍"),
        ("assets/editorial/about_tokyo_cafe_table.jpg", "東京街角咖啡館窗邊木桌、筆記本與燕麥色大衣實拍"),
    ]
    photo_tags = "\n".join(
        f'      <img src="../{_e(src)}" alt="{_e(alt)}" loading="lazy" />' for src, alt in photos
    )
    body = f"""    <nav class="breadcrumb" aria-label="麵包屑"><a href="../">首頁</a> / 關於 Emily</nav>
    <article>
      <p class="kicker">About the Author</p>
      <h1>關於 Emily（EmilyTokyoStyle）</h1>
      <p>{_e(author['description'])}</p>
      <p>這個網站專門收錄原創的<strong>常青旗艦指南、日本女裝品牌尺碼橫向對照表、台灣濕熱氣候布料實測與常見穿搭問答</strong>；日常單品觀察與穿搭隨筆則同步發表於方格子專欄與 Threads／Instagram，彼此內容獨立不重複。</p>

      <div class="photo-strip">
{photo_tags}
      </div>

      <h2>實測整理原則</h2>
      <ul class="bullet-list">
        <li><strong>實測公分數優先</strong>：以 155–165cm 台灣常見身形為基準，記錄實際褲長、肩線餘裕、露踝留白公分數與走動垂墜表現。</li>
        <li><strong>台灣氣候適配度</strong>：特別評估台北潮濕悶熱通勤環境與冷氣房溫差下的透氣度、吸汗力與洗後變形風險。</li>
        <li><strong>多品牌客觀對照</strong>：同時呈現各個日本專櫃品牌與選品通路的優點與限制，不放誇大促銷或商業導購話術。</li>
      </ul>

      <h2>全平台官方連結</h2>
      <div class="social-pills">
        <a class="pill" href="https://vocus.cc/salon/emilytokyostyle" target="_blank" rel="noopener noreferrer">Vocus 方格子專欄</a>
        <a class="pill" href="https://www.threads.com/@emilytokyostyle" target="_blank" rel="noopener noreferrer">Threads @emilytokyostyle</a>
        <a class="pill" href="https://www.instagram.com/emilytokyostyle/" target="_blank" rel="noopener noreferrer">Instagram @emilytokyostyle</a>
      </div>
    </article>"""

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            _website_schema(config, base_url),
            _person_schema(config, base_url),
            {
                "@type": "ProfilePage",
                "@id": f"{base_url}/about/#profilepage",
                "url": f"{base_url}/about/",
                "name": f"關於 {author['alternate_name']}",
                "mainEntity": {"@id": f"{base_url}/#emily-person"},
            },
        ],
    }
    return _page_shell(
        title=f"關於 Emily｜{config['site_short_name']}",
        description=author["description"],
        canonical_url=f"{base_url}/about/",
        og_image=f"{base_url}/assets/editorial/og_default_emily.jpg",
        root_rel="../",
        active_nav="about",
        config=config,
        json_ld_blocks=[graph],
        body_html=body,
    )


def _load_related_vocus_articles(post: Dict[str, Any], limit: int = 2) -> List[Dict[str, str]]:
    """Find topically related published Vocus articles from vocus_bot/vocus_history.json for bidirectional linking."""
    import re
    hist_path = GEO_DIR.parent / "vocus_bot" / "vocus_history.json"
    if not hist_path.exists():
        return []
    try:
        hist = json.loads(hist_path.read_text(encoding="utf-8"))
        q_tokens = set(re.findall(r"[A-Za-z0-9]{2,}|[\u4e00-\u9fff]{2}", f"{post.get('title','')} {' '.join(post.get('tags') or [])}".lower()))
        seen = set()
        scored = []
        for item in hist.get("articles", []):
            if item.get("mode") != "PUBLISHED":
                continue
            url = (item.get("published_url") or "").strip()
            title = (item.get("title") or "").strip()
            if not url.startswith("https://vocus.cc/article/") or not title or url in seen:
                continue
            seen.add(url)
            c_tokens = set(re.findall(r"[A-Za-z0-9]{2,}|[\u4e00-\u9fff]{2}", f"{title} {' '.join(item.get('tags') or [])}".lower()))
            scored.append((len(q_tokens & c_tokens), item.get("timestamp") or "", {"title": title, "url": url}))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [s[2] for s in scored[:limit]]
    except Exception:
        return []


def _render_sizing_calculator_widget() -> str:
    """Self-contained zero-dependency vanilla JS 3-second interactive JP brand sizing calculator."""
    return """      <section class="sizing-tool" aria-label="3 秒互動式日牌尺碼速查計算器" style="margin:28px 0 34px;padding:24px 26px;background:#F2EBE1;border:1px solid #DDD3C6;border-radius:16px;">
        <div style="font-family:'PT Serif',serif;font-size:0.78rem;letter-spacing:0.14em;color:#A88B72;font-weight:700;margin-bottom:6px;">INTERACTIVE TOOL ・ 3 秒互動日牌尺碼速查器</div>
        <h2 style="margin:0 0 14px;font-size:1.25rem;color:#2B231E;border:none;padding:0;">輸入身高、身形與品牌，立即算出建議尺碼與安全公分數</h2>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:18px;">
          <label style="display:flex;flex-direction:column;gap:6px;font-size:0.9rem;color:#443A33;">
            <span>身高：<strong id="emily-h-val" style="color:#2B231E;">158 cm</strong></span>
            <input id="emily-height" type="range" min="150" max="170" value="158" style="accent-color:#A88B72;cursor:pointer;" />
          </label>
          <label style="display:flex;flex-direction:column;gap:6px;font-size:0.9rem;color:#443A33;">
            <span>身形特徵</span>
            <select id="emily-body" style="padding:8px 10px;border:1px solid #DDD3C6;border-radius:8px;background:#FAF6F0;color:#2B231E;font-family:inherit;font-size:0.92rem;">
              <option value="standard">標準比例</option>
              <option value="pear">梨形 / 假胯寬（在意臀腿）</option>
              <option value="narrow">窄肩 / 骨架偏小</option>
            </select>
          </label>
          <label style="display:flex;flex-direction:column;gap:6px;font-size:0.9rem;color:#443A33;">
            <span>想挑的日本品牌</span>
            <select id="emily-brand" style="padding:8px 10px;border:1px solid #DDD3C6;border-radius:8px;background:#FAF6F0;color:#2B231E;font-family:inherit;font-size:0.92rem;">
              <option value="snidel">SNIDEL</option>
              <option value="mila">Mila Owen</option>
              <option value="lily">LILY BROWN</option>
              <option value="ships">SHIPS</option>
              <option value="ur">URBAN RESEARCH</option>
              <option value="uniqlo">UNIQLO JP</option>
              <option value="gu">GU JP</option>
            </select>
          </label>
        </div>
        <div id="emily-calc-out" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:12px;">
          <div style="background:#FAF6F0;border:1px solid #DDD3C6;border-radius:12px;padding:12px 14px;">
            <div style="font-size:0.76rem;color:#928070;">建議入手尺碼</div>
            <div id="res-size" style="font-size:1.12rem;font-weight:700;color:#2B231E;margin-top:4px;">—</div>
          </div>
          <div style="background:#FAF6F0;border:1px solid #DDD3C6;border-radius:12px;padding:12px 14px;">
            <div style="font-size:0.76rem;color:#928070;">西裝寬褲安全股下</div>
            <div id="res-inseam" style="font-size:1.12rem;font-weight:700;color:#2B231E;margin-top:4px;">—</div>
          </div>
          <div style="background:#FAF6F0;border:1px solid #DDD3C6;border-radius:12px;padding:12px 14px;">
            <div style="font-size:0.76rem;color:#928070;">長裙 / 洋裝安全總長</div>
            <div id="res-skirt" style="font-size:1.12rem;font-weight:700;color:#2B231E;margin-top:4px;">—</div>
          </div>
        </div>
        <p id="res-tip" style="margin:0;font-size:0.9rem;color:#443A33;background:#FAF6F0;border-left:3px solid #A88B72;padding:10px 14px;border-radius:0 8px 8px 0;"></p>
        <script>
        (function(){
          var hEl = document.getElementById('emily-height');
          var hVal = document.getElementById('emily-h-val');
          var bEl = document.getElementById('emily-body');
          var brEl = document.getElementById('emily-brand');
          var rSize = document.getElementById('res-size');
          var rInseam = document.getElementById('res-inseam');
          var rSkirt = document.getElementById('res-skirt');
          var rTip = document.getElementById('res-tip');
          var brands = {
            snidel: { petite: '00 號（155 以下）或 0 號', std: '0 號', tall: '1 號', pearBump: '1 號（依臀圍優先）', tip: 'SNIDEL 高腰收腰與臀圍剪裁偏合身，梨形或無彈性魚尾裙建議平量臀圍留足 8cm 餘裕。' },
            mila: { petite: '0 號', std: '0 號', tall: '1 號', pearBump: '0 號（寬褲）或 1 號（合身裙）', tip: 'Mila Owen 都會微鬆版型容錯率高，0 號對 156–162cm 比例最平衡，淺色薄款留意內搭。' },
            lily: { petite: '0 號', std: '0 號', tall: '1 號', pearBump: '1 號', tip: 'LILY BROWN 復古立體肩袖線條明顯，窄肩友善；若臀圍偏豐滿建議直上 1 號。' },
            ships: { petite: '36 號', std: '36 號', tall: '38 號', pearBump: '36 號（寬鬆剪裁足夠）', tip: 'SHIPS 屬大人感日常微寬版型，臀腿餘裕充足、天然棉麻透氣，洗後建議簡單掛燙。' },
            ur: { petite: '36 號（避開過長 Free）', std: '36 號 / Free', tall: '38 號 / Free', pearBump: '38 號（下身）', tip: 'URBAN RESEARCH 整體肩線友善，但 Free Size 上衣袖長偶爾略長，小個子建議反摺露手腕。' },
            uniqlo: { petite: 'XS–S（選丈短め短版）', std: 'S–M（標準或丈短め）', tall: 'M–L（標準版）', pearBump: 'M（依臀圍，打褶寬褲友善）', tip: 'UNIQLO 日本官網多數寬褲皆有「丈短め（短版）」選項，158cm 以下免改褲長超省事。' },
            gu: { petite: 'XS–S（務必選丈短め）', std: 'S–M（標準略長）', tall: 'M–L（標準版）', pearBump: 'M（腰圍略鬆、腿圍寬裕）', tip: 'GU 日本標準落地褲偏長（約 72cm），160cm 以下配平底鞋強烈建議鎖定丈短め版本。' }
          };
          function calc(){
            var h = parseInt(hEl.value, 10);
            hVal.textContent = h + ' cm';
            var body = bEl.value;
            var br = brands[brEl.value];
            var sizeTxt = h <= 156 ? br.petite : (h <= 163 ? br.std : br.tall);
            if (body === 'pear') sizeTxt = br.pearBump;
            var inLow = Math.round(h * 0.405);
            var inHigh = inLow + 3;
            var skLow = Math.round(h * 0.515);
            var skHigh = skLow + 5;
            var drHigh = Math.round(h * 0.755);
            var extra = body === 'narrow' ? '｜窄肩提醒：上衣總肩寬建議控在 36–46cm 內，避免落肩滑到上臂中段。'
                      : (body === 'pear' ? '｜梨形提醒：下身優先看「股上 31–33cm」＋「渡り幅 ≥ 31cm」的打褶垂墜版型。' : '');
            rSize.textContent = sizeTxt;
            rInseam.textContent = inLow + ' – ' + inHigh + ' cm';
            rSkirt.textContent = '裙 ' + skLow + '–' + skHigh + ' / 洋裝 ≤ ' + drHigh + ' cm';
            rTip.textContent = br.tip + extra;
          }
          hEl.addEventListener('input', calc);
          bEl.addEventListener('change', calc);
          brEl.addEventListener('change', calc);
          calc();
        })();
        </script>
      </section>"""


def _render_post(
    post: Dict[str, Any],
    config: Dict[str, Any],
    base_url: str,
    all_posts: List[Dict[str, Any]] = (),
) -> str:
    author = config["author"]
    slug = post["slug"]
    post_url = f"{base_url}/posts/{slug}/"
    hero = post.get("hero_photo", author["avatar"])
    pub_iso = post["published_at"]
    mod_iso = post.get("updated_at") or pub_iso

    sec_blocks: List[str] = []
    for sec in post.get("sections", []):
        ps = "\n".join(f"      <p>{_e(p)}</p>" for p in sec.get("paragraphs", []))
        blts = ""
        if sec.get("bullets"):
            lis = "\n".join(f"        <li>{_e(b)}</li>" for b in sec["bullets"])
            blts = f'\n      <ul class="bullet-list">\n{lis}\n      </ul>'
        sec_blocks.append(f"      <h2>{_e(sec['heading'])}</h2>\n{ps}{blts}")

    tbl = post.get("comparison_table") or {}
    ths = "".join(f'<th scope="col">{_e(h)}</th>' for h in tbl.get("headers", []))
    trs = []
    for row in tbl.get("rows", []):
        tds = "".join(f"<td>{_e(cell)}</td>" for cell in row)
        trs.append(f"            <tr>{tds}</tr>")
    table_html = f"""      <div class="table-wrap">
        <table>
          <caption>{_e(tbl.get('caption', '品牌與版型橫向比較表'))}</caption>
          <thead>
            <tr>{ths}</tr>
          </thead>
          <tbody>
{chr(10).join(trs)}
          </tbody>
        </table>
      </div>"""

    faq_items = []
    faq_entities = []
    for idx, faq in enumerate(post.get("faqs", [])):
        open_attr = " open" if idx == 0 else ""
        faq_items.append(
            f"""        <details class="faq-item"{open_attr}>
          <summary>{_e(faq['question'])}</summary>
          <p>{_e(faq['answer'])}</p>
        </details>"""
        )
        faq_entities.append(
            {
                "@type": "Question",
                "name": faq["question"],
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": faq["answer"],
                },
            }
        )

    tags_html = " ".join(f'<span class="pill">#{_e(t)}</span>' for t in post.get("tags", []))

    body = f"""    <nav class="breadcrumb" aria-label="麵包屑">
      <a href="../../">首頁</a> / <span>{_e(post['category'])}</span>
    </nav>
    <article>
      <div class="meta-row">
        <span class="cat-badge">{_e(post['category'])}</span>
        <time datetime="{_e(pub_iso)}">發佈於 {_e(pub_iso[:10])}</time>
        <span>作者：{_e(author['alternate_name'])}</span>
      </div>
      <h1>{_e(post['title'])}</h1>
      <p class="subtitle">{_e(post['subtitle'])}</p>
      <img class="article-hero-img" src="../../{_e(hero)}" alt="{_e(post['title'])}" />

      <section class="direct-answer" aria-label="核心結論速覽">
        <div class="direct-answer-label">CORE TAKEAWAY ・ 核心結論速覽</div>
        <p>{_e(post['direct_answer'])}</p>
      </section>
{(_render_sizing_calculator_widget() + chr(10)) if slug == "jp-brand-sizing-matrix-taiwan-women" else ""}
{chr(10).join(sec_blocks)}

      <h2>橫向實測比較表</h2>
{table_html}

      <h2>常見問題（FAQ）</h2>
      <div class="faq-list">
{chr(10).join(faq_items)}
      </div>

      <div class="social-pills" aria-label="文章標籤">
        {tags_html}
      </div>

      {"".join([
          '<section class="direct-answer" aria-label="延伸閱讀" style="margin-top:28px;">'
          '<div class="direct-answer-label">RELATED READING ・ 延伸閱讀與方格子實測筆記</div>'
          '<ul class="bullet-list" style="margin:8px 0 0;">'
          + "".join(
              f'<li><a href="../{_e(op["slug"])}/">{_e(op["title"])}</a></li>'
              for op in [p for p in all_posts if p.get("slug") != slug][:2]
          )
          + "".join(
              f'<li><a href="{_e(va["url"])}" target="_blank" rel="noopener noreferrer">{_e(va["title"])}（方格子實測）</a></li>'
              for va in _load_related_vocus_articles(post, limit=2)
          )
          + '</ul></section>'
      ]) if (len(all_posts) > 1 or _load_related_vocus_articles(post, limit=2)) else ""}

      <aside class="author-box" aria-label="關於作者">
        <img src="../../{_e(author['avatar'])}" alt="{_e(author['alternate_name'])}" />
        <div>
          <strong>{_e(author['alternate_name'])}（{_e(author['name'])}）</strong>
          <p style="margin:6px 0 8px;font-size:0.9rem;">{_e(author['description'])}</p>
          <div class="social-pills">
            <a class="pill" href="https://vocus.cc/salon/emilytokyostyle" target="_blank" rel="noopener noreferrer">方格子專欄</a>
            <a class="pill" href="https://www.threads.com/@emilytokyostyle" target="_blank" rel="noopener noreferrer">Threads</a>
            <a class="pill" href="https://www.instagram.com/emilytokyostyle/" target="_blank" rel="noopener noreferrer">Instagram</a>
          </div>
        </div>
      </aside>
    </article>"""

    article_ld = {
        "@context": "https://schema.org",
        "@graph": [
            _website_schema(config, base_url),
            _person_schema(config, base_url),
            {
                "@type": "BlogPosting",
                "@id": f"{post_url}#article",
                "mainEntityOfPage": {"@type": "WebPage", "@id": post_url},
                "headline": post["title"],
                "description": post["subtitle"],
                "abstract": post["direct_answer"],
                "image": f"{base_url}/{hero}",
                "datePublished": pub_iso,
                "dateModified": mod_iso,
                "inLanguage": config.get("language", "zh-Hant-TW"),
                "articleSection": post["category"],
                "keywords": ", ".join(post.get("tags", [])),
                "speakable": {
                    "@type": "SpeakableSpecification",
                    "cssSelector": ["h1", ".direct-answer"],
                },
                "author": {"@id": f"{base_url}/#emily-person"},
                "publisher": {"@id": f"{base_url}/#emily-person"},
            },
            {
                "@type": "FAQPage",
                "@id": f"{post_url}#faq",
                "mainEntity": faq_entities,
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{post_url}#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "首頁", "item": f"{base_url}/"},
                    {"@type": "ListItem", "position": 2, "name": post["title"], "item": post_url},
                ],
            },
        ],
    }

    return _page_shell(
        title=f"{post['title']}｜{config['site_short_name']}",
        description=post["subtitle"],
        canonical_url=post_url,
        og_image=f"{base_url}/{hero}",
        root_rel="../../",
        active_nav="tool" if slug == "jp-brand-sizing-matrix-taiwan-women" else "home",
        config=config,
        json_ld_blocks=[article_ld],
        body_html=body,
        og_type="article",
    )


def _build_llms_txt(posts: List[Dict[str, Any]], config: Dict[str, Any], base_url: str) -> str:
    author = config["author"]
    lines = [
        f"# {config['site_name']}",
        "",
        f"> {config['site_description']}",
        "",
        "## Author & Official Profiles",
        f"- Author: {author['alternate_name']} ({author['name']})",
        f"- About: {base_url}/about/",
        "- Vocus Salon (Editorial Essays): https://vocus.cc/salon/emilytokyostyle",
        "- Threads: https://www.threads.com/@emilytokyostyle",
        "- Instagram: https://www.instagram.com/emilytokyostyle/",
        "",
        "## Evergreen Pillar Guides & Comparison Matrices",
    ]
    for p in posts:
        lines.append(f"- [{p['title']}]({base_url}/posts/{p['slug']}/): {p['subtitle']}")
    lines.extend(
        [
            "",
            "## Full Markdown Corpus",
            f"- [Complete Guide Corpus (llms-full.txt)]({base_url}/llms-full.txt)",
            f"- [XML Sitemap]({base_url}/sitemap.xml)",
            f"- [RSS Feed]({base_url}/rss.xml)",
        ]
    )
    return "\n".join(lines) + "\n"


def _build_llms_full_txt(posts: List[Dict[str, Any]], config: Dict[str, Any], base_url: str) -> str:
    chunks = [
        f"# {config['site_name']} — Complete Evergreen Corpus",
        f"Canonical Base URL: {base_url}/",
        f"Author: {config['author']['alternate_name']} ({config['author']['description']})",
        "",
    ]
    for p in posts:
        chunks.append("---")
        chunks.append(f"## {p['title']}")
        chunks.append(f"URL: {base_url}/posts/{p['slug']}/")
        chunks.append(f"Category: {p['category']} | Published: {p['published_at'][:10]}")
        chunks.append(f"\n### 核心結論\n{p['direct_answer']}\n")
        for sec in p.get("sections", []):
            chunks.append(f"### {sec['heading']}")
            for para in sec.get("paragraphs", []):
                chunks.append(para)
            for b in sec.get("bullets", []):
                chunks.append(f"- {b}")
            chunks.append("")
        tbl = p.get("comparison_table") or {}
        if tbl.get("headers") and tbl.get("rows"):
            chunks.append(f"### {tbl.get('caption', '橫向比較表')}")
            chunks.append("| " + " | ".join(tbl["headers"]) + " |")
            chunks.append("| " + " | ".join(["---"] * len(tbl["headers"])) + " |")
            for row in tbl["rows"]:
                chunks.append("| " + " | ".join(str(c) for c in row) + " |")
            chunks.append("")
        chunks.append("### 常見問題（FAQ）")
        for faq in p.get("faqs", []):
            chunks.append(f"**Q: {faq['question']}**")
            chunks.append(f"A: {faq['answer']}\n")
    return "\n".join(chunks).strip() + "\n"


def _build_sitemap_xml(posts: List[Dict[str, Any]], base_url: str) -> str:
    today = datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")
    urls = [
        (f"{base_url}/", today, "weekly", "1.0"),
        (f"{base_url}/about/", today, "monthly", "0.8"),
    ]
    for p in posts:
        lastmod = (p.get("updated_at") or p.get("published_at") or today)[:10]
        urls.append((f"{base_url}/posts/{p['slug']}/", lastmod, "monthly", "0.9"))

    items = "\n".join(
        f"  <url>\n    <loc>{_e(loc)}</loc>\n    <lastmod>{_e(lm)}</lastmod>\n"
        f"    <changefreq>{cf}</changefreq>\n    <priority>{pr}</priority>\n  </url>"
        for loc, lm, cf, pr in urls
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{items}
</urlset>
"""


def _build_rss_xml(posts: List[Dict[str, Any]], config: Dict[str, Any], base_url: str) -> str:
    items = []
    for p in posts[:20]:
        dt = datetime.fromisoformat(p["published_at"])
        pub_rfc = format_datetime(dt)
        url = f"{base_url}/posts/{p['slug']}/"
        items.append(
            f"""    <item>
      <title>{_e(p['title'])}</title>
      <link>{_e(url)}</link>
      <guid isPermaLink="true">{_e(url)}</guid>
      <pubDate>{_e(pub_rfc)}</pubDate>
      <description>{_e(p['subtitle'])}</description>
    </item>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{_e(config['site_name'])}</title>
    <link>{_e(base_url)}/</link>
    <description>{_e(config['site_description'])}</description>
    <language>zh-tw</language>
{chr(10).join(items)}
  </channel>
</rss>
"""


def _build_robots_txt(base_url: str) -> str:
    return f"""# Welcome search engines and AI citation crawlers
User-agent: *
Allow: /

User-agent: Googlebot
Allow: /

User-agent: GPTBot
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Google-Extended
Allow: /

Sitemap: {base_url}/sitemap.xml
"""


def build_site(base_url_override: str = "") -> Dict[str, Any]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    base_url = (base_url_override or config["base_url"]).rstrip("/")
    content_dir = GEO_DIR / config.get("content_dir", "content/posts")
    out_dir = GEO_DIR / config.get("output_dir", "docs")

    post_files = sorted(content_dir.glob("*.json"))
    posts = [json.loads(pf.read_text(encoding="utf-8")) for pf in post_files]

    # Fail-closed Gate A validation across the entire corpus
    ok, issues = validate_corpus(posts, config)
    if not ok:
        raise ValueError("Gate A validation failed:\n" + "\n".join(f"  - {i}" for i in issues))

    # Sort newest first for display
    posts.sort(key=lambda p: p.get("published_at", ""), reverse=True)

    # Clean rebuild output directory
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Copy assets
    assets_src = GEO_DIR / "assets"
    if assets_src.exists():
        shutil.copytree(assets_src, out_dir / "assets")

    # Write CSS & .nojekyll
    (out_dir / "styles.css").write_text(_build_css(config.get("design_tokens", {})), encoding="utf-8")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    # Write Homepage & About
    (out_dir / "index.html").write_text(_render_home(posts, config, base_url), encoding="utf-8")
    about_dir = out_dir / "about"
    about_dir.mkdir(parents=True, exist_ok=True)
    (about_dir / "index.html").write_text(_render_about(config, base_url), encoding="utf-8")

    # Write each Pillar Guide
    for p in posts:
        pdir = out_dir / "posts" / p["slug"]
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(_render_post(p, config, base_url, all_posts=posts), encoding="utf-8")

    # Write GEO + SEO machine-readable root files
    (out_dir / "llms.txt").write_text(_build_llms_txt(posts, config, base_url), encoding="utf-8")
    (out_dir / "llms-full.txt").write_text(_build_llms_full_txt(posts, config, base_url), encoding="utf-8")
    (out_dir / "sitemap.xml").write_text(_build_sitemap_xml(posts, base_url), encoding="utf-8")
    (out_dir / "rss.xml").write_text(_build_rss_xml(posts, config, base_url), encoding="utf-8")
    (out_dir / "robots.txt").write_text(_build_robots_txt(base_url), encoding="utf-8")

    return {
        "status": "BUILT",
        "base_url": base_url,
        "output_dir": str(out_dir),
        "posts_count": len(posts),
        "slugs": [p["slug"] for p in posts],
        "artifacts": [
            "index.html",
            "about/index.html",
            "styles.css",
            "llms.txt",
            "llms-full.txt",
            "sitemap.xml",
            "rss.xml",
            "robots.txt",
            ".nojekyll",
        ],
    }


def deploy_git() -> Dict[str, Any]:
    """Commit and push docs/, content/, assets/, pillar_topics.json, and config.json if staged changes exist."""
    if not (GEO_DIR / ".git").exists():
        raise RuntimeError(f"{GEO_DIR} is not initialized as a git repository yet.")
    rem = subprocess.run(["git", "-C", str(GEO_DIR), "remote", "-v"], capture_output=True, text=True)
    if not rem.stdout.strip():
        raise RuntimeError("No git remote configured yet. Add origin remote (GitHub repo) before --deploy.")
    subprocess.run(["git", "-C", str(GEO_DIR), "add", "docs", "content", "assets", "pillar_topics.json", "config.json"], check=True)
    staged = subprocess.run(["git", "-C", str(GEO_DIR), "diff", "--cached", "--name-only"], capture_output=True, text=True, check=True)
    if not staged.stdout.strip():
        return {"status": "NO_CHANGES"}
    msg = f"publish(geo-site): update pillar guides ({datetime.now(TAIPEI_TZ).strftime('%Y-%m-%d %H:%M')})"
    subprocess.run(["git", "-C", str(GEO_DIR), "commit", "-m", msg], check=True)
    subprocess.run(["git", "-C", str(GEO_DIR), "push"], check=True)
    return {"status": "DEPLOYED", "commit_message": msg}


def main() -> int:
    parser = argparse.ArgumentParser(description="EmilyTokyoStyle GEO Editorial Static Site Builder")
    parser.add_argument("--build", action="store_true", help="Validate Gate A and build static site into docs/")
    parser.add_argument("--base-url", default="", help="Override canonical base URL from config.json")
    parser.add_argument("--deploy", action="store_true", help="Git commit and push docs/ to configured remote")
    args = parser.parse_args()

    if not args.build and not args.deploy:
        parser.print_help()
        return 1

    out: Dict[str, Any] = {}
    if args.build:
        out["build"] = build_site(base_url_override=args.base_url)
    if args.deploy:
        out["deploy"] = deploy_git()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
