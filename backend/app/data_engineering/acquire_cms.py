"""Reproducible CMS DE-SynPUF Sample 1 Inpatient Claims acquisition utility."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any
import urllib.request
import zipfile

CMS_INPATIENT_SAMPLE_1_URL = (
    "https://www.cms.gov/research-statistics-data-and-systems/"
    "downloadable-public-use-files/synpufs/downloads/"
    "de1_0_2008_to_2010_inpatient_claims_sample_1.zip"
)
CMS_ZIP_FILENAME = "de1_0_2008_to_2010_inpatient_claims_sample_1.zip"
CMS_CSV_FILENAME = "DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv"


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file in chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def acquire_cms_inpatient_sample(
    raw_dir: Path,
    *,
    force_download: bool = False,
) -> dict[str, Any]:
    """
    Download (if absent or forced), verify, and extract the official CMS
    DE-SynPUF Sample 1 Inpatient Claims archive into raw_dir.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / CMS_ZIP_FILENAME
    csv_path = raw_dir / CMS_CSV_FILENAME

    if force_download or not zip_path.exists():
        urllib.request.urlretrieve(CMS_INPATIENT_SAMPLE_1_URL, zip_path)

    zip_sha256 = compute_sha256(zip_path)

    if force_download or not csv_path.exists():
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(raw_dir)

    csv_sha256 = compute_sha256(csv_path)

    manifest = {
        "source_name": "CMS 2008-2010 DE-SynPUF Sample 1 Inpatient Claims",
        "source_url": CMS_INPATIENT_SAMPLE_1_URL,
        "accessed_at_utc": datetime.now(timezone.utc).isoformat(),
        "zip_filename": CMS_ZIP_FILENAME,
        "zip_size_bytes": zip_path.stat().st_size,
        "zip_sha256": zip_sha256,
        "csv_filename": CMS_CSV_FILENAME,
        "csv_size_bytes": csv_path.stat().st_size,
        "csv_sha256": csv_sha256,
        "is_synthetic_public_use_file": True,
        "contains_fraud_labels": False,
    }
    manifest_path = raw_dir / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
