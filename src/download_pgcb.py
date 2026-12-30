"""Download the PGCB Hourly Generation Dataset (UCI ID 1175) into data/raw/.

Note: UCI ID 1175 has `data_url: null` in the ucimlrepo import API, so it is
downloaded directly from the official UCI static archive URL alongside the
UCI REST metadata JSON. Raw files are immutable once saved.
"""

from __future__ import annotations

import hashlib
import json
import ssl
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import certifi

UCI_DATASET_ID = 1175
UCI_API_URL = f"https://archive.ics.uci.edu/api/dataset?id={UCI_DATASET_ID}"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def ssl_context() -> ssl.SSLContext:
    """Create a verified SSL context using certifi CA bundle."""
    return ssl.create_default_context(cafile=certifi.where())


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    metadata_json = RAW_DIR / "pgcb_uci_metadata.json"
    archive_zip = RAW_DIR / "pgcb_uci_1175.zip"
    extract_dir = RAW_DIR / "pgcb_uci_1175"
    manifest_json = RAW_DIR / "pgcb_download_manifest.json"

    if archive_zip.exists():
        raise FileExistsError(
            f"Raw archive already exists and is immutable: {archive_zip}. "
            "Do not overwrite raw data."
        )

    ctx = ssl_context()

    print(f"Fetching UCI metadata from {UCI_API_URL}...")
    with urllib.request.urlopen(UCI_API_URL, context=ctx) as resp:
        api_payload = json.loads(resp.read().decode("utf-8"))

    meta = api_payload.get("data", {})
    with metadata_json.open("w", encoding="utf-8") as handle:
        json.dump(api_payload, handle, indent=2)

    repo_url = meta.get("repository_url", "")
    slug = repo_url.rstrip("/").split("/")[-1]
    zip_url = f"https://archive.ics.uci.edu/static/public/{UCI_DATASET_ID}/{slug}.zip"

    print(f"Downloading official UCI archive from {zip_url}...")
    req = urllib.request.Request(zip_url, headers={"User-Agent": "GridForge-Audit/0.1"})
    with urllib.request.urlopen(req, context=ctx) as resp, archive_zip.open("wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)

    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_zip, "r") as zf:
        zf.extractall(extract_dir)
        extracted_names = zf.namelist()

    files_record: dict[str, dict[str, object]] = {
        metadata_json.name: {
            "bytes": metadata_json.stat().st_size,
            "sha256": sha256_file(metadata_json),
        },
        archive_zip.name: {
            "bytes": archive_zip.stat().st_size,
            "sha256": sha256_file(archive_zip),
            "source_url": zip_url,
        },
    }

    for rel_name in extracted_names:
        extracted_path = extract_dir / rel_name
        if extracted_path.is_file():
            files_record[f"{extract_dir.name}/{rel_name}"] = {
                "bytes": extracted_path.stat().st_size,
                "sha256": sha256_file(extracted_path),
            }

    manifest = {
        "uci_id": UCI_DATASET_ID,
        "uci_api_url": UCI_API_URL,
        "repository_url": repo_url,
        "archive_url": zip_url,
        "dataset_doi": meta.get("dataset_doi"),
        "last_updated": meta.get("last_updated"),
        "download_utc": datetime.now(timezone.utc).isoformat(),
        "files": files_record,
    }
    with manifest_json.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)

    print("Download complete. Saved immutable raw artifacts:")
    for fname, info in files_record.items():
        print(f"  - {fname}: {info['bytes']} bytes, sha256={info['sha256']}")


if __name__ == "__main__":
    main()
