"""The Apify Actor must ship an identical copy of the collector core."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_vendored_core_is_in_sync():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_actor.py"), "--check"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_actor_package_files_exist():
    base = ROOT / "apify_actor"
    for rel in [".actor/actor.json", ".actor/input_schema.json", "src/main.py",
                "Dockerfile", "requirements.txt", "README.md"]:
        assert (base / rel).exists(), rel


def test_actor_input_schema_is_valid_json():
    import json
    schema = json.loads((ROOT / "apify_actor" / ".actor" / "input_schema.json").read_text())
    props = schema["properties"]
    for key in ["days", "minScore", "niches", "sources", "maxItems"]:
        assert key in props
    assert props["niches"]["items"]["enum"] == ["ai-automation", "devtools-infra",
                                                "sales-marketing-crm", "saas-ops"]


def test_actor_metadata_is_valid_json():
    import json
    actor = json.loads((ROOT / "apify_actor" / ".actor" / "actor.json").read_text())
    assert actor["name"] == "intentwire-b2b-intent-feed"
    assert actor["actorSpecification"] == 1
    assert "dataset" in actor["storages"]
