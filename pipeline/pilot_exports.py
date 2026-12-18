"""Build display coordinates and auditable pilot summaries; never infer generating capacity."""
from __future__ import annotations

import math
from typing import Any


def quarter_index(value: str) -> int:
    year, quarter = value.split(" Q")
    return (int(year) - 2017) * 4 + int(quarter) - 1


def _geometry_coords(geometry: dict[str, Any]) -> list[list[float]]:
    geom_type = geometry["type"]
    if geom_type == "Point":
        return [geometry["coordinates"]]
    if geom_type == "Polygon":
        return [point for ring in geometry["coordinates"] for point in ring]
    if geom_type == "MultiPolygon":
        return [
            point
            for polygon in geometry["coordinates"]
            for ring in polygon
            for point in ring
        ]
    raise ValueError(f"Unsupported pilot geometry: {geom_type}")


def _spatial_note(check: dict[str, Any]) -> str:
    if "distanceM" in check and check["distanceM"] is not None:
        return f'{check["distanceM"]} m to mapped turbine {check.get("turbineRef", "")}'.strip()
    if "boundaryOverlapFraction" in check and check["boundaryOverlapFraction"] is not None:
        return f'{check["boundaryOverlapFraction"] * 100:.2f}% within mapped commercial boundary'
    return ""


def _spatial_summary(approved_checks: list[dict[str, Any]]) -> str:
    distances = [
        float(check["distanceM"])
        for check in approved_checks
        if isinstance(check.get("distanceM"), int | float)
    ]
    if distances:
        return f"{min(distances):.1f}\u2013{max(distances):.1f} m offsets; distinct references"

    overlaps = [
        float(check["boundaryOverlapFraction"]) * 100
        for check in approved_checks
        if isinstance(check.get("boundaryOverlapFraction"), int | float)
    ]
    if overlaps:
        return f"{min(overlaps):.3f}\u2013{max(overlaps):.3f}% within the approximate commercial boundary"

    return ""


def build_pilots(
    studies: list[dict[str, Any]],
    reference: dict[str, Any],
    assets: list[dict[str, Any]],
    matches: list[dict[str, Any]],
    reviews: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    asset_by_id = {asset["siteId"]: asset for asset in assets}
    refs = {feature["id"]: feature for feature in reference["features"]}
    review_by_id = {(review["projectId"], review["siteId"]): review for review in reviews}
    result: list[dict[str, Any]] = []

    for study in studies:
        pid = study["projectId"]
        approved = [match["siteId"] for match in matches if match["projectId"] == pid]
        ids = approved + list(study.get("contextAssetSiteIds", []))
        rf = [refs[key] for key in study["referenceFeatureIds"]]

        all_coords = [
            point for feature in rf for point in _geometry_coords(feature["geometry"])
        ] + [
            point for key in ids for point in _geometry_coords(asset_by_id[key]["geometry"])
        ]
        if not all_coords:
            raise ValueError(f"Pilot study {pid} has no coordinates")

        cos = math.cos(math.radians(sum(point[1] for point in all_coords) / len(all_coords)))
        xs = [point[0] * cos for point in all_coords]
        ys = [point[1] for point in all_coords]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        xspan = max(xmax - xmin, 1e-9)
        yspan = max(ymax - ymin, 1e-9)
        scale = min(580 / xspan, 350 / yspan)
        xoffset = (700 - (xmax - xmin) * scale) / 2
        yoffset = (440 - (ymax - ymin) * scale) / 2

        def xy(point: list[float]) -> list[float]:
            return [
                round((point[0] * cos - xmin) * scale + xoffset, 2),
                round((ymax - point[1]) * scale + yoffset, 2),
            ]

        def display(geometry: dict[str, Any]) -> dict[str, Any]:
            if geometry["type"] == "Point":
                px, py = xy(geometry["coordinates"])
                return {"geometry": geometry, "kind": "point", "x": px, "y": py, "path": None}
            rings = (
                geometry["coordinates"]
                if geometry["type"] == "Polygon"
                else [ring for polygon in geometry["coordinates"] for ring in polygon]
            )
            path = " ".join(
                "M " + " L ".join(",".join(map(str, xy(point))) for point in ring) + " Z"
                for ring in rings
            )
            return {"geometry": geometry, "kind": "polygon", "x": None, "y": None, "path": path}

        drawn: list[dict[str, Any]] = []
        for key in ids:
            asset = asset_by_id[key]
            review = review_by_id[(pid, key)]
            check = review.get("spatialCheck") or {}
            drawn.append(
                {
                    "siteId": key,
                    "label": f'GRW {asset["sourceFeatureIndex"]}',
                    "firstSeenQuarter": asset["observedFirstSeenQuarter"],
                    "firstSeenIndex": quarter_index(asset["observedFirstSeenQuarter"]),
                    "status": review["status"],
                    "areaHa": asset["observedAreaHectares"],
                    "reviewReason": review["reason"],
                    "spatialNote": _spatial_note(check),
                    **display(asset["geometry"]),
                }
            )

        reference_shapes = [
            {
                "id": feature["id"],
                "label": feature["properties"].get("turbineRef", "Commercial site"),
                "url": feature["properties"]["sourceUrl"],
                **display(feature["geometry"]),
            }
            for feature in rf
        ]

        study_reviews = [review for review in reviews if review["projectId"] == pid]
        approved_reviews = [review for review in study_reviews if review["status"] == "approved"]
        review_pool = approved_reviews or study_reviews
        reviewed_at = max(
            (str(review["reviewedAt"]) for review in review_pool if review.get("reviewedAt")),
            default=str(study.get("reviewedAt") or ""),
        )
        reviewers = sorted(
            {str(review["reviewer"]) for review in review_pool if review.get("reviewer")}
        )
        reviewer = "; ".join(reviewers) if reviewers else str(study.get("reviewer") or "")

        approved_checks = [
            review["spatialCheck"]
            for review in approved_reviews
            if isinstance(review.get("spatialCheck"), dict)
        ]
        approved_areas = [
            float(asset_by_id[key]["observedAreaHectares"])
            for key in approved
            if asset_by_id[key].get("observedAreaHectares") is not None
        ]
        total_area_ha = round(sum(approved_areas), 4) if approved_areas else None

        result.append(
            {
                **study,
                "assets": drawn,
                "referenceShapes": reference_shapes,
                "approvedAssetCount": len(approved),
                "referenceCount": len(rf),
                "reviewedAt": reviewed_at,
                "reviewer": reviewer,
                "attribution": reference["attribution"],
                "referenceLicense": reference["license"],
                "spatialSummary": _spatial_summary(approved_checks),
                "totalAreaHa": total_area_ha,
            }
        )
    return result
