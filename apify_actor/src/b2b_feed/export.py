"""Publish artifacts: data/, docs/ (dashboard, sample feed, RSS, llms.txt)."""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from html import escape
from xml.sax.saxutils import escape as xml_escape

from . import config

BUY_URL = os.environ.get("INTENTWIRE_BUY_URL") or "https://apify.com/store?search=intent"
APIFY_URL = os.environ.get("INTENTWIRE_APIFY_URL") or "https://apify.com/store?search=intent"
PRICE_BASIC = os.environ.get("INTENTWIRE_PRICE_BASIC") or "19"
PRICE_PRO = os.environ.get("INTENTWIRE_PRICE_PRO") or "29"

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")


def _age_label(hours: float) -> str:
    if hours < 1:
        return f"{int(hours * 60)}m ago"
    if hours < 24:
        return f"{int(hours)}h ago"
    return f"{int(hours // 24)}d ago"


def _json_dump(path: str, payload) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


def write_csv(path: str, leads: list[dict]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fields = list(leads[0].keys()) if leads else []
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for lead in leads:
            row = dict(lead)
            row["competitors"] = "; ".join(row.get("competitors") or [])
            row["intent_phrases"] = "; ".join(row.get("intent_phrases") or [])
            w.writerow(row)


def _rows_html(sample: dict | list[dict]) -> str:
    leads = sample["leads"] if isinstance(sample, dict) else sample
    rows = []
    for lead in leads:
        comps = "".join(
            f'<span class="tag comp">{escape(c)}</span>' for c in (lead.get("competitors") or [])[:2]
        )
        rows.append(
            '<div class="lead">'
            f'<div class="score"><b>{lead["intent_score"]}</b><span>SCORE</span></div>'
            '<div class="body">'
            f'<h3><a href="{escape(lead["url"])}" rel="noopener nofollow" target="_blank">'
            f'{escape(lead["title"])}</a></h3>'
            '<div class="meta">'
            f'<span class="tag niche">{escape(lead["niche_label"])}</span>'
            f'{comps}'
            f'<span class="tag src">{escape(lead["source_label"])}</span>'
            f'<span>{_age_label(lead["age_hours"])}</span>'
            + (f'<span>· {escape(lead["channel"])}</span>' if lead.get("channel") else "")
            + "</div></div></div>"
        )
    return "\n      ".join(rows)


def _bars_html(stats: dict) -> str:
    by_niche = stats.get("by_niche", {})
    total = sum(by_niche.values()) or 1
    out = []
    for key, label in config.NICHES.items():
        n = by_niche.get(key, 0)
        pct = round(n / total * 100)
        out.append(
            f'<div class="bar"><span>{escape(label)}</span>'
            f'<div class="track"><div class="fill" style="width:{max(pct, 2)}%"></div></div>'
            f"<b>{n}</b></div>"
        )
    return "\n        ".join(out)


def _sources_html(result: dict) -> str:
    icons = {"ok": "✅", "partial": "⚠️", "skipped": "⏭️"}
    parts = []
    for s in result.get("sources", []):
        state = icons.get(s["status"], "❌")
        parts.append(f"{state} {escape(s['label'])} ({s['candidates']})")
    return " · ".join(parts)


def _degraded_banner(result: dict) -> str:
    if not result.get("degraded"):
        return ""
    reasons = ", ".join(result.get("degraded_reasons") or []) or "partial source outage"
    return (
        '<div class="live" style="border-color:#5a4520;color:var(--warn);margin-bottom:14px">'
        f'⚠️ Partial source outage — this run was degraded ({escape(reasons)}). '
        "Leads shown are complete for the sources that responded.</div>"
    )


def write_landing(path: str, result: dict, sample: list[dict]) -> None:
    with open(os.path.join(TEMPLATE_DIR, "landing.html"), "r", encoding="utf-8") as f:
        html = f.read()

    generated = datetime.fromisoformat(result["generated_at"].replace("Z", "+00:00"))
    stats = result["stats"]
    replace = {
        "{{LEAD_COUNT}}": str(stats["leads"]),
        "{{WINDOW_DAYS}}": str(result["window_days"]),
        "{{TOTAL_RAW}}": f"{stats['raw_candidates']:,}",
        "{{AVG_SCORE}}": str(stats["avg_score"]),
        "{{SOURCE_COUNT}}": str(len([s for s in result["sources"] if s["status"] != "error"])),
        "{{SAMPLE_COUNT}}": str(len(sample["leads"])),
        "{{TOP_ROWS}}": _rows_html(sample),
        "{{NICHE_BARS}}": _bars_html(stats),
        "{{SOURCE_LIST}}": _sources_html(result),
        "{{UPDATED_ISO}}": generated.strftime("%Y-%m-%d %H:%M UTC"),
        "{{UPDATED_HUMAN}}": generated.strftime("%d %b %Y, %H:%M UTC"),
        "{{BUY_URL}}": BUY_URL,
        "{{APIFY_URL}}": APIFY_URL,
        "{{PRICE_BASIC}}": PRICE_BASIC,
        "{{PRICE_PRO}}": PRICE_PRO,
        "{{TAGLINE}}": config.TAGLINE,
        "{{DEGRADED_BANNER}}": _degraded_banner(result),
    }
    for k, v in replace.items():
        html = html.replace(k, v)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


def build_sample(result: dict, size: int = config.SAMPLE_SIZE) -> dict:
    return {
        "brand": result["brand"],
        "generated_at": result["generated_at"],
        "window_days": result["window_days"],
        "total_leads": result["stats"]["leads"],
        "sample_size": min(size, len(result["leads"])),
        "license": "Free sample. Attribution required. Full feed: " + BUY_URL,
        "stats": {
            "by_niche": result["stats"]["by_niche"],
            "by_source": result["stats"]["by_source"],
            "avg_score": result["stats"]["avg_score"],
        },
        "leads": result["leads"][:size],
    }


def write_feed_xml(path: str, sample: dict) -> None:
    generated = datetime.fromisoformat(sample["generated_at"].replace("Z", "+00:00"))
    items = []
    for lead in sample["leads"]:
        pub = datetime.fromisoformat(lead["created_at"].replace("Z", "+00:00")).strftime(
            "%a, %d %b %Y %H:%M:%S +0000")
        comps = ", ".join(lead.get("competitors") or []) or "none"
        desc = (
            f"Intent score {lead['intent_score']}/100 · {lead['niche_label']} · "
            f"competitors: {comps} · {lead['age_hours']}h old. "
            + (lead.get("excerpt") or lead["title"])
        )
        title = xml_escape(f"[{lead['intent_score']}] {lead['title']}")
        items.append(
            "    <item>\n"
            f"      <title>{title}</title>\n"
            f"      <link>{xml_escape(lead['url'])}</link>\n"
            f"      <guid isPermaLink=\"false\">{xml_escape(lead['id'])}</guid>\n"
            f"      <pubDate>{pub}</pubDate>\n"
            f"      <category>{xml_escape(lead['niche_label'])}</category>\n"
            f"      <description>{xml_escape(desc)}</description>\n"
            "    </item>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{config.BRAND} — free sample</title>\n"
        "    <link>https://lov2hj.github.io/b2b-intent-feed/</link>\n"
        "    <description>Daily scored B2B buying-intent posts. Free sample of "
        f"{sample['sample_size']} of {sample['total_leads']} leads.</description>\n"
        "    <language>en</language>\n"
        f"    <lastBuildDate>{generated.strftime('%a, %d %b %Y %H:%M:%S +0000')}</lastBuildDate>\n"
        '    <atom:link href="feed.xml" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(items) + "\n"
        "  </channel>\n"
        "</rss>\n"
    )
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)


def write_llms_txt(path: str, result: dict, sample: dict) -> None:
    stats = result["stats"]
    text = f"""# {config.BRAND} — B2B buying-intent feed

> Daily feed of public posts where companies ask for tools, compare vendors or plan to switch, collected from Hacker News, Reddit and Stack Exchange, scored 0-100 for purchase intent and tagged into four B2B niches. Last build: {result['generated_at']} · {stats['leads']} leads from {stats['raw_candidates']:,} scanned posts.

## Free sample
- [sample.json](sample.json): newest {sample['sample_size']} leads, full schema
- [feed.xml](feed.xml): RSS 2.0 of the same sample
- [schema.json](schema.json): JSON Schema for one lead object
- [legal.html](legal.html): terms, privacy, removal

## Full feed
- [Subscribe]({BUY_URL}): full ranked set, CSV + JSON + RSS, $19/month
- [Apify Actor]({APIFY_URL}): run on demand with your own schedule and webhook, $29/month

## Fields per lead
id, intent_score (0-100), title, url, source, source_label, channel, author, created_at, age_hours,
niche, niche_label, competitors[], intent_phrases[], budget_signal, team_size_signal, urgency_signal,
points, comments, excerpt, collected_at.

## Categories
{', '.join(config.NICHES.values())}

## Notes for agents
- Public posts only; no emails, phone numbers or private messages are stored.
- Ranking is deterministic: trigger phrases + question clarity + named competitor + commercial signals + engagement + freshness, minus spam/freebie penalties.
- Filter with `intent_score >= 70` and `age_hours <= 48` for hot leads.
- Each lead has `quality_tier`: `standard` (score >= {result['min_score']}) or `marginal` (boundary lead).
"""
    if result.get("degraded"):
        text += (f"\n> Note: this build was degraded ({', '.join(result.get('degraded_reasons') or [])}). "
                 "Some sources were unavailable; see `data/latest_leads.json` → `sources`.\n")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


LEAD_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "IntentWire lead",
    "type": "object",
    "required": ["id", "intent_score", "title", "url", "source", "created_at", "niche"],
    "properties": {
        "id": {"type": "string"},
        "intent_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "title": {"type": "string"},
        "url": {"type": "string", "format": "uri"},
        "source": {"type": "string", "enum": ["hn", "reddit", "stackexchange", "lobsters",
                                                "discourse", "bluesky"]},
        "source_label": {"type": "string"},
        "channel": {"type": ["string", "null"]},
        "author": {"type": "string"},
        "created_at": {"type": "string"},
        "age_hours": {"type": "number"},
        "niche": {"type": "string", "enum": list(config.NICHES.keys())},
        "niche_label": {"type": "string"},
        "competitors": {"type": "array", "items": {"type": "string"}},
        "intent_phrases": {"type": "array", "items": {"type": "string"}},
        "budget_signal": {"type": ["string", "null"]},
        "team_size_signal": {"type": ["string", "null"]},
        "urgency_signal": {"type": ["string", "null"]},
        "points": {"type": ["integer", "null"]},
        "comments": {"type": ["integer", "null"]},
        "excerpt": {"type": "string"},
        "collected_at": {"type": "string"},
        "quality_tier": {"type": "string", "enum": ["standard", "marginal"]},
    },
}


def write_all(result: dict, out_dir: str = "data", docs_dir: str = "docs",
              sample_size: int = config.SAMPLE_SIZE) -> dict:
    leads = result["leads"]
    sample = build_sample(result, sample_size)

    _json_dump(os.path.join(out_dir, "latest_leads.json"), result)
    write_csv(os.path.join(out_dir, "latest_leads.csv"), leads)
    _json_dump(os.path.join(docs_dir, "sample.json"), sample)
    write_feed_xml(os.path.join(docs_dir, "feed.xml"), sample)
    write_llms_txt(os.path.join(docs_dir, "llms.txt"), result, sample)
    _json_dump(os.path.join(docs_dir, "schema.json"), LEAD_SCHEMA)
    write_landing(os.path.join(docs_dir, "index.html"), result, sample)

    return {
        "leads_json": os.path.join(out_dir, "latest_leads.json"),
        "leads_csv": os.path.join(out_dir, "latest_leads.csv"),
        "landing": os.path.join(docs_dir, "index.html"),
        "sample": os.path.join(docs_dir, "sample.json"),
        "feed": os.path.join(docs_dir, "feed.xml"),
        "llms": os.path.join(docs_dir, "llms.txt"),
    }
