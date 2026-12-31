"""Keep the figures quoted in the README tied to the committed release outputs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(relative_path):
    return json.loads((ROOT / relative_path).read_text())


def readme():
    return (ROOT / "README.md").read_text()


def snapshot_block(text):
    start = text.index("## 📊 Release snapshot")
    end = text.index("See [the current stage", start)
    return text[start:end]


def test_release_snapshot_table_matches_the_committed_outputs():
    dataset = load("data/processed/frontend_dataset.json")
    meta = dataset["releaseMetadata"]
    projects = dataset["registryMapProjects"]
    refresh = load("data/processed/registry_refresh_report.json")
    registry = load("data/processed/project_registry.json")
    assets = load("data/processed/observed_assets.json")
    matches = load("data/processed/project_asset_matches.json")

    records = len(projects)
    assert records == meta["projectCount"] == refresh["activeRecordCount"] == registry["summary"]["recordCount"]
    countries = {project["countryCode"] for project in projects}
    assert len(countries) == meta["countryCount"] == len(refresh["countries"]) == len(registry["summary"]["countries"])
    assert refresh["providerRows"] == len((ROOT / "data/raw/gem/gipt-sea-map-2026-09.csv").read_text().splitlines()) - 1
    unique_projects = refresh["linkedLegacyRecords"] + refresh["supplementalResearchRecords"]
    assert unique_projects == registry["summary"]["sourceRecordCount"] - registry["summary"]["duplicateAliasCount"]
    assert assets["summary"]["recordCount"] == len(assets["records"]) == matches["summary"]["assetCount"]
    assert len(assets["summary"]["countries"]) == 5
    assert matches["summary"]["matchCount"] == len(matches["matches"]) == 30
    assert len({match["projectId"] for match in matches["matches"]}) == meta["approvedFootprintCount"]
    assert meta["eligibleProjectCount"] == 0
    assert meta["observationCutoff"] == "2024-06-30"

    block = snapshot_block(readme())
    for figure in (
        f"{records:,}",
        f"{meta['countryCount']}",
        f"{refresh['providerRows']:,}",
        f"{unique_projects}",
        f"{assets['summary']['recordCount']:,}",
        "2024 Q2",
        f"{len(matches['matches'])}",
        f"{meta['eligibleProjectCount']}",
    ):
        assert figure in block, figure


def test_readme_badge_and_project_note_quote_the_same_counts():
    dataset = load("data/processed/frontend_dataset.json")
    meta = dataset["releaseMetadata"]
    registry = load("data/processed/project_registry.json")
    text = readme()
    badge = f"records-{meta['projectCount']:,}_across_{meta['countryCount']}_countries"
    assert badge in text
    unique_projects = registry["summary"]["sourceRecordCount"] - registry["summary"]["duplicateAliasCount"]
    assert f"**{unique_projects} unique projects**, including {meta['documentaryReviewedCount']} documentary reviews" in text


def test_pending_review_figures_match_the_release_metadata():
    meta = load("data/processed/frontend_dataset.json")["releaseMetadata"]
    pending = meta["projectCount"] - meta["documentaryReviewedCount"]
    text = readme()
    assert pending == 5122
    assert f"**{pending:,} records** whose claim review is still pending" in text
    assert f"{meta['documentaryReviewedCount']} of {meta['projectCount']:,} records are reviewed" in text


def test_candidate_queue_figures_match_the_matching_outputs():
    candidates = load("data/processed/match_candidates.json")
    meta = load("data/processed/frontend_dataset.json")["releaseMetadata"]
    matches = load("data/processed/project_asset_matches.json")
    reviews = load("public/downloads/pilot-attribution-reviews.json")["reviews"]
    unreviewed = len(candidates["candidates"]) - len(candidates["reviews"])
    exclusions = len(candidates["reviews"]) - len(matches["matches"])
    assert len(candidates["reviews"]) == len(matches["matches"]) + exclusions == len(reviews) == 35
    assert exclusions == 5
    text = readme()
    assert f"**{unreviewed:,} spatial candidates** still unreviewed" in text
    assert f"after the {len(matches['matches'])} approved attributions and {exclusions} exclusions" in text
    assert "all 35 decisions" in text
