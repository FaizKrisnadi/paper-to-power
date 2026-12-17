"""Regression tests for fetch hardening, Timor-Leste ingestion, pilot summaries, indexing, and CSV safety."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any
import pytest

from pipeline import (
    build_frontend_exports,
    build_site_context,
    fetch_grw_release,
    fetch_osm_context,
    ingest_grw,
    match_projects,
    models,
    pilot_exports,
)


class _FakeHttpResponse:
    def __init__(self, body: bytes, headers: dict[str, str] | None = None, status: int = 200):
        self._stream = io.BytesIO(body)
        self.headers = headers or {}
        self.status = status

    def read(self, size: int = -1) -> bytes:
        return self._stream.read(size)

    def __enter__(self) -> "_FakeHttpResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_models_include_tls_and_exclude_deprecated_v1_labels():
    assert "TLS" in models.COUNTRY_CODES
    assert len(models.COUNTRY_CODES) == 11
    for outlawed in (
        "claimed_not_observed",
        "observed_on_schedule",
        "observed_delayed",
        "observed_smaller_than_claimed",
        "built_but_low_deliverability",
        "built_and_corridor_ready",
    ):
        assert outlawed not in models.PAPER_TO_POWER_LABELS
    assert not hasattr(models, "FrontendDataset")


def test_timor_leste_grw_features_are_ingested_and_targeted():
    assert "Timor-Leste" in fetch_grw_release.TARGET_COUNTRIES
    country_map = ingest_grw.load_country_map()
    assert country_map["Timor-Leste"] == "TLS"
    assert country_map["East Timor"] == "TLS"

    feature = {
        "type": "Feature",
        "properties": {
            "COUNTRY": "Timor-Leste",
            "area": 25000.0,
            "construction_year": 2023,
            "construction_quarter": 2,
            "landcover_in_2018": "grassland",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[125.56, -8.56], [125.57, -8.56], [125.57, -8.55], [125.56, -8.56]]],
        },
    }
    record = ingest_grw.normalize_feature(
        feature=feature,
        source_file="solar_sea_2024q2_v1.geojson",
        feature_index=0,
        technology="solar",
        country_name_to_code=country_map,
    )
    assert record is not None
    assert record.countryCode == "TLS"
    assert record.observedAreaHectares == 2.5


def test_grw_download_atomic_write_checksum_and_corrupt_cache_recovery(monkeypatch, tmp_path: Path):
    payload = b"fake-geopackage-bytes"
    expected_sha = hashlib.sha256(payload).hexdigest()
    calls: list[float] = []

    def fake_urlopen(request: Any, timeout: float = 0.0) -> _FakeHttpResponse:
        calls.append(timeout)
        return _FakeHttpResponse(payload, headers={"Content-Length": str(len(payload))})

    monkeypatch.setattr(fetch_grw_release.urllib.request, "urlopen", fake_urlopen)
    target = tmp_path / "solar.gpkg"

    digest = fetch_grw_release.download(
        "https://example.org/solar.gpkg",
        target,
        expected_sha256=expected_sha,
        timeout=30.0,
    )
    assert digest == expected_sha
    assert target.read_bytes() == payload
    assert calls == [30.0]
    assert not (tmp_path / "solar.gpkg.part").exists()
    assert (tmp_path / "solar.gpkg.sha256").read_text().strip() == expected_sha

    # Cached valid file skips network download.
    assert fetch_grw_release.download(
        "https://example.org/solar.gpkg",
        target,
        expected_sha256=expected_sha,
    ) == expected_sha
    assert len(calls) == 1

    # Corrupted cached file fails checksum check and triggers fresh re-download.
    target.write_bytes(b"corrupted")
    assert fetch_grw_release.download(
        "https://example.org/solar.gpkg",
        target,
        expected_sha256=expected_sha,
    ) == expected_sha
    assert len(calls) == 2
    assert target.read_bytes() == payload


def test_grw_download_rejects_truncated_and_mismatched_streams_without_leaving_part(
    monkeypatch, tmp_path: Path
):
    target = tmp_path / "wind.gpkg"

    monkeypatch.setattr(
        fetch_grw_release.urllib.request,
        "urlopen",
        lambda req, timeout=0: _FakeHttpResponse(b"short", headers={"Content-Length": "100"}),
    )
    with pytest.raises(ValueError, match="Incomplete download"):
        fetch_grw_release.download("https://example.org/wind.gpkg", target)
    assert not target.exists()
    assert not (tmp_path / "wind.gpkg.part").exists()

    monkeypatch.setattr(
        fetch_grw_release.urllib.request,
        "urlopen",
        lambda req, timeout=0: _FakeHttpResponse(b"valid-length", headers={"Content-Length": "12"}),
    )
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        fetch_grw_release.download(
            "https://example.org/wind.gpkg",
            target,
            expected_sha256="0" * 64,
        )
    assert not target.exists()
    assert not (tmp_path / "wind.gpkg.part").exists()


def test_fetch_osm_context_uses_stdlib_urllib_and_recovers_from_corrupt_cache(
    monkeypatch, tmp_path: Path
):
    monkeypatch.setattr(fetch_osm_context, "RAW_CONTEXT_DIR", tmp_path)
    monkeypatch.setattr(fetch_osm_context.time, "sleep", lambda _s: None)
    sample = {"elements": [{"type": "node", "id": 1, "lat": 1.35, "lon": 103.64, "tags": {"place": "town"}}]}

    (tmp_path / "P-1.json").write_text("{corrupt json", encoding="utf-8")
    monkeypatch.setattr(
        fetch_osm_context.urllib.request,
        "urlopen",
        lambda req, timeout=0: _FakeHttpResponse(json.dumps(sample).encode("utf-8")),
    )

    result = fetch_osm_context.fetch_project_context(
        {"projectId": "P-1", "latitude": 1.35, "longitude": 103.64}
    )
    assert result == sample
    assert json.loads((tmp_path / "P-1.json").read_text(encoding="utf-8")) == sample


def test_pilot_exports_handles_zero_span_and_derives_metadata_dynamically():
    studies = [
        {
            "projectId": "CUSTOM-SOLAR-1",
            "shortName": "Custom Solar",
            "eyebrow": "Custom · solar",
            "title": "Custom Site",
            "finding": "One matched site.",
            "takeaway": "Takeaway.",
            "limitations": "Limits.",
            "referenceFeatureIds": ["ref-1"],
            "contextAssetSiteIds": [],
            "milestones": [],
            "sourceLinks": [],
        }
    ]
    reference = {
        "attribution": "Test attribution",
        "license": "ODbL 1.0",
        "features": [
            {
                "id": "ref-1",
                "geometry": {"type": "Point", "coordinates": [103.64, 1.35]},
                "properties": {"sourceUrl": "https://example.org/ref", "turbineRef": "T1"},
            }
        ],
    }
    assets = [
        {
            "siteId": "asset-1",
            "sourceFeatureIndex": 42,
            "observedFirstSeenQuarter": "2022 Q1",
            "observedAreaHectares": 4.25,
            "geometry": {"type": "Point", "coordinates": [103.64, 1.35]},
        }
    ]
    matches = [{"projectId": "CUSTOM-SOLAR-1", "siteId": "asset-1"}]
    reviews = [
        {
            "projectId": "CUSTOM-SOLAR-1",
            "siteId": "asset-1",
            "status": "approved",
            "reviewedAt": "2026-11-01",
            "reviewer": "Independent analyst",
            "reason": "Exact coordinate match",
            "spatialCheck": {"boundaryOverlapFraction": 0.955},
        }
    ]

    pilots = pilot_exports.build_pilots(studies, reference, assets, matches, reviews)
    assert len(pilots) == 1
    pilot = pilots[0]
    assert pilot["reviewedAt"] == "2026-11-01"
    assert pilot["reviewer"] == "Independent analyst"
    assert pilot["spatialSummary"] == "95.500–95.500% within the approximate commercial boundary"
    assert pilot["totalAreaHa"] == 4.25
    assert pilot["assets"][0]["x"] == 350.0
    assert pilot["assets"][0]["y"] == 220.0


def test_indexed_matching_and_site_context_preserve_exact_results():
    projects = [
        {
            "projectId": "P-SOLAR",
            "projectName": "Solar 1",
            "countryCode": "IDN",
            "technology": "solar",
            "latitude": -6.7,
            "longitude": 107.3,
            "installationType": "onshore",
            "coordinateAccuracy": "site",
            "expectedOperatingDate": "2020-06",
            "claimReviewStatus": "reviewed",
            "observationReviewComplete": True,
        },
        {
            "projectId": "P-HYDRO",
            "projectName": "Hydro 1",
            "countryCode": "IDN",
            "technology": "hydro",
            "latitude": -6.7,
            "longitude": 107.3,
            "installationType": "onshore",
            "coordinateAccuracy": "site",
            "expectedOperatingDate": "2020-06",
            "claimReviewStatus": "pending",
            "observationReviewComplete": False,
        },
    ]
    assets = [
        {
            "siteId": "A-SOLAR",
            "countryCode": "IDN",
            "technology": "solar",
            "centroidLatitude": -6.7,
            "centroidLongitude": 107.3,
            "observedFirstSeenQuarter": "2020 Q1",
            "observedLatestQuarter": "2024 Q2",
            "geometry": {"type": "Point", "coordinates": [107.3, -6.7]},
        },
        {
            "siteId": "A-WIND",
            "countryCode": "VNM",
            "technology": "wind",
            "centroidLatitude": 10.0,
            "centroidLongitude": 106.0,
            "observedFirstSeenQuarter": "2020 Q1",
            "observedLatestQuarter": "2024 Q2",
            "geometry": {"type": "Point", "coordinates": [106.0, 10.0]},
        },
    ]
    candidates = match_projects.generate_candidates(projects, assets)
    assert [(c["projectId"], c["siteId"]) for c in candidates] == [("P-SOLAR", "A-SOLAR")]

    labels = match_projects.build_labels(
        projects,
        assets,
        matches=[{"projectId": "P-SOLAR", "siteId": "A-SOLAR"}],
        candidates=candidates,
    )
    by_site = {row["siteId"]: row["paperToPowerLabel"] for row in labels["assetLabels"]}
    assert by_site == {"A-SOLAR": "observed_footprint", "A-WIND": "observed_unmatched"}

    layers = [
        {
            "features": [
                {
                    "properties": {"projectId": "P-SOLAR"},
                    "geometry": {"type": "Point", "coordinates": [107.3, -6.7]},
                }
            ]
        }
    ]
    context_rows = build_site_context.build_context(projects, layers)
    by_pid = {row["projectId"]: row for row in context_rows}
    assert by_pid["P-SOLAR"]["gridEvidenceClass"] == "infrastructure_nearby"
    assert by_pid["P-SOLAR"]["nearestSiteSideGridDistanceKm"] == 0.0
    assert by_pid["P-HYDRO"]["gridEvidenceClass"] == "not_assessed"
    assert by_pid["P-HYDRO"]["contextFeatureCount"] == 0


def test_compact_frontend_handles_empty_rows_and_csv_escapes_tab_cr_and_whitespace_formulas():
    compacted = build_frontend_exports.compact_frontend({"registryMapProjects": [], "meta": 1})
    assert compacted == {"registryMapProjects": [], "registryDefaults": {}, "meta": 1}

    csv_output = build_frontend_exports.csv_text(
        [
            {"projectId": "1", "projectName": "\tcmd"},
            {"projectId": "2", "projectName": "\rcmd"},
            {"projectId": "3", "projectName": "  =SUM(A1:A2)"},
            {"projectId": "4", "projectName": " +1+1"},
            {"projectId": "5", "projectName": " -1+1"},
            {"projectId": "6", "projectName": " @SUM(1,2)"},
            {"projectId": "7", "projectName": "  normal text"},
        ]
    )
    assert "'\tcmd" in csv_output
    assert "'\rcmd" in csv_output
    assert "'  =SUM(A1:A2)" in csv_output
    assert "' +1+1" in csv_output
    assert "' -1+1" in csv_output
    assert "' @SUM(1,2)" in csv_output
    assert ",  normal text," in csv_output
