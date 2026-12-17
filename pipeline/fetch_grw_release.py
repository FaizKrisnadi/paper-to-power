from __future__ import annotations

import hashlib
import os
import urllib.request
from pathlib import Path

from .geospatial_runtime import ensure_modules

ROOT = Path(__file__).resolve().parent.parent
RAW_GRW_DIR = ROOT / "data" / "raw" / "grw"
CACHE_DIR = RAW_GRW_DIR / "cache"

TARGET_COUNTRIES = {
    "Brunei",
    "Cambodia",
    "East Timor",
    "Indonesia",
    "Laos",
    "Malaysia",
    "Myanmar",
    "Philippines",
    "Singapore",
    "Thailand",
    "Timor-Leste",
    "Vietnam",
}
ASSETS = {
    "solar": "https://github.com/microsoft/global-renewables-watch/releases/download/v1.0/solar_all_2024q2_v1.gpkg",
    "wind": "https://github.com/microsoft/global-renewables-watch/releases/download/v1.0/wind_all_2024q2_v1.gpkg",
}
EXPECTED_SHA256: dict[str, str] = {}
DOWNLOAD_TIMEOUT_SECONDS = 120.0
DOWNLOAD_CHUNK_SIZE = 1024 * 1024
USER_AGENT = "paper-to-power/0.2 (+https://github.com/FaizKrisnadi/paper-to-power)"


def file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(DOWNLOAD_CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def _display_path(path: Path) -> Path:
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def _write_text_atomic(path: Path, text: str) -> None:
    part_path = path.with_name(f"{path.name}.part")
    try:
        part_path.write_text(text, encoding="utf-8")
        os.replace(part_path, path)
    except Exception:
        part_path.unlink(missing_ok=True)
        raise


def download(
    url: str,
    target: Path,
    *,
    expected_sha256: str | None = None,
    timeout: float = DOWNLOAD_TIMEOUT_SECONDS,
) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    checksum_path = target.with_name(f"{target.name}.sha256")

    if target.exists():
        if target.stat().st_size > 0:
            cached_digest = file_sha256(target)
            recorded_digest = (
                checksum_path.read_text(encoding="utf-8").strip().lower()
                if checksum_path.exists()
                else None
            )
            reference_digest = expected_sha256.lower() if expected_sha256 else recorded_digest
            if reference_digest is None or cached_digest == reference_digest:
                if not checksum_path.exists():
                    _write_text_atomic(checksum_path, f"{cached_digest}\n")
                print(f"Using cached {_display_path(target)}")
                return cached_digest
            print(f"Cached {_display_path(target)} failed SHA-256 verification; re-downloading")
        target.unlink(missing_ok=True)

    part_path = target.with_name(f"{target.name}.part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    hasher = hashlib.sha256()
    bytes_written = 0

    print(f"Downloading {url}")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            headers = getattr(response, "headers", None)
            content_length_raw = headers.get("Content-Length") if headers is not None else None
            expected_length = (
                int(content_length_raw)
                if isinstance(content_length_raw, str) and content_length_raw.strip().isdigit()
                else None
            )
            with part_path.open("wb") as handle:
                while True:
                    chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    handle.write(chunk)
                    hasher.update(chunk)
                    bytes_written += len(chunk)

        if bytes_written == 0:
            raise ValueError(f"Downloaded empty response from {url}")
        if expected_length is not None and bytes_written != expected_length:
            raise ValueError(
                f"Incomplete download for {target.name}: expected {expected_length} bytes, got {bytes_written}"
            )

        digest = hasher.hexdigest()
        if expected_sha256 and digest != expected_sha256.lower():
            raise ValueError(
                f"SHA-256 mismatch for {target.name}: expected {expected_sha256.lower()}, got {digest}"
            )

        os.replace(part_path, target)
        _write_text_atomic(checksum_path, f"{digest}\n")
        print(f"Saved {_display_path(target)} (sha256={digest[:12]}...)")
        return digest
    except Exception:
        part_path.unlink(missing_ok=True)
        raise


def filter_to_geojson(source: Path, technology: str) -> Path:
    import pyogrio

    output = RAW_GRW_DIR / f"{technology}_sea_2024q2_v1.geojson"
    print(f"Reading {_display_path(source)}")
    frame = pyogrio.read_dataframe(source)
    filtered = frame[frame["COUNTRY"].isin(TARGET_COUNTRIES)].copy()
    if filtered.crs is not None and str(filtered.crs) != "EPSG:4326":
        filtered = filtered.to_crs(4326)
    pyogrio.write_dataframe(filtered, output, driver="GeoJSON")
    print(f"Wrote {_display_path(output)} with {len(filtered)} features")
    return output


def main() -> None:
    ensure_modules(["pyogrio"], module_name="pipeline.fetch_grw_release")
    for technology, url in ASSETS.items():
        filename = url.rsplit("/", 1)[-1]
        cached = CACHE_DIR / filename
        download(url, cached, expected_sha256=EXPECTED_SHA256.get(technology))
        filter_to_geojson(cached, technology)


if __name__ == "__main__":
    main()
