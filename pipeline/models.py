"""Canonical v2 domain vocabulary shared across pipeline ingestion and export steps."""
from __future__ import annotations

from typing import Literal


CountryCode = Literal[
    "BRN",
    "KHM",
    "IDN",
    "LAO",
    "MYS",
    "MMR",
    "PHL",
    "SGP",
    "THA",
    "TLS",
    "VNM",
]
Technology = Literal[
    "solar",
    "wind",
    "mixed",
    "hydro",
    "geothermal",
    "bioenergy",
    "pumped_storage",
]
PaperToPowerLabel = Literal[
    "observed_footprint",
    "not_detected_by_cutoff",
    "coverage_unavailable",
    "method_not_applicable",
    "not_yet_due_at_cutoff",
    "review_pending",
]
GridEvidenceClass = Literal[
    "not_assessed",
    "infrastructure_nearby",
    "proximity_not_found",
]

COUNTRY_CODES: set[str] = {
    "BRN",
    "KHM",
    "IDN",
    "LAO",
    "MYS",
    "MMR",
    "PHL",
    "SGP",
    "THA",
    "TLS",
    "VNM",
}
TECHNOLOGIES: set[str] = {
    "solar",
    "wind",
    "mixed",
    "hydro",
    "geothermal",
    "bioenergy",
    "pumped_storage",
}
PAPER_TO_POWER_LABELS: set[str] = {
    "observed_footprint",
    "not_detected_by_cutoff",
    "coverage_unavailable",
    "method_not_applicable",
    "not_yet_due_at_cutoff",
    "review_pending",
}
GRID_EVIDENCE_CLASSES: set[str] = {
    "not_assessed",
    "infrastructure_nearby",
    "proximity_not_found",
}
