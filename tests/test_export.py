"""Publication artifacts: JSON, CSV, sample feed, RSS, llms.txt, landing page."""
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import jsonschema

from b2b_feed import config
from b2b_feed.export import LEAD_SCHEMA, build_sample, write_all

REQUIRED = ["id", "intent_score", "title", "url", "source", "source_label", "channel", "author",
            "created_at", "age_hours", "niche", "niche_label", "competitors", "intent_phrases",
            "budget_signal", "team_size_signal", "urgency_signal", "points", "comments",
            "excerpt", "collected_at", "quality_tier"]


def test_write_all_produces_every_artifact(fake_result, tmp_path):
    out, docs = tmp_path / "data", tmp_path / "docs"
    paths = write_all(fake_result, out_dir=str(out), docs_dir=str(docs), sample_size=10)
    for path in paths.values():
        assert Path(path).exists(), path


def test_leads_json_matches_schema(fake_result, tmp_path):
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"))
    payload = json.loads((tmp_path / "data" / "latest_leads.json").read_text())
    assert payload["stats"]["leads"] == 14
    for lead in payload["leads"]:
        assert list(lead.keys()) == REQUIRED
        jsonschema.validate(lead, LEAD_SCHEMA)


def test_csv_has_all_rows_and_columns(fake_result, tmp_path):
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"))
    with open(tmp_path / "data" / "latest_leads.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 14
    assert set(REQUIRED) <= set(rows[0].keys())
    assert rows[0]["competitors"] == "HubSpot"


def test_sample_is_capped_and_public(fake_result, tmp_path):
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"), sample_size=10)
    sample = json.loads((tmp_path / "docs" / "sample.json").read_text())
    assert sample["sample_size"] == 10
    assert len(sample["leads"]) == 10
    assert sample["total_leads"] == 14


def test_sample_smaller_than_ten(fake_result):
    fake_result["leads"] = fake_result["leads"][:4]
    fake_result["stats"]["leads"] = 4
    sample = build_sample(fake_result, 10)
    assert sample["sample_size"] == 4


def test_rss_is_valid_and_holds_the_sample(fake_result, tmp_path):
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"))
    tree = ET.parse(tmp_path / "docs" / "feed.xml")
    channel = tree.getroot().find("channel")
    items = channel.findall("item")
    assert len(items) == 10
    assert channel.find("title").text.startswith("IntentWire")
    assert items[0].find("link").text.startswith("https://")
    assert items[0].find("pubDate").text.endswith("+0000")


def test_landing_page_has_no_placeholders(fake_result, tmp_path):
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"))
    html = (tmp_path / "docs" / "index.html").read_text()
    assert "{{" not in html
    assert "IntentWire" in html
    assert ">14</b><span>scored leads in the last 7 days" in html
    assert "Alternative to HubSpot?" in html


def test_landing_escapes_html_in_titles(fake_result, tmp_path):
    fake_result["leads"][0]["title"] = "Alternative to <script>alert(1)</script>?"
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"),
              sample_size=1)
    html = (tmp_path / "docs" / "index.html").read_text()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_llms_txt_lists_endpoints(fake_result, tmp_path):
    write_all(fake_result, out_dir=str(tmp_path / "data"), docs_dir=str(tmp_path / "docs"))
    text = (tmp_path / "docs" / "llms.txt").read_text()
    assert text.startswith("# IntentWire")
    assert "sample.json" in text and "feed.xml" in text
    for niche in config.NICHES.values():
        assert niche in text
