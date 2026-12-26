import hashlib
import json
import os
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dxclinic_ai.data.config import DataConfig, load_yaml, write_json, write_yaml


def file_digest(path: Path, algorithm: str = "sha256", chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_file(path: Path, source: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing raw file: {path}")
    actual_size = path.stat().st_size
    if actual_size != source["size_bytes"]:
        raise ValueError(
            f"Size mismatch for {path.name}: expected {source['size_bytes']}, got {actual_size}"
        )
    actual_md5 = file_digest(path, "md5")
    if actual_md5 != source["md5"]:
        raise ValueError(
            f"MD5 mismatch for {path.name}: expected {source['md5']}, got {actual_md5}"
        )
    return {
        "name": path.name,
        "file_id": source["file_id"],
        "download_url": source["url"],
        "size_bytes": actual_size,
        "md5_expected": source["md5"],
        "md5_actual": actual_md5,
        "sha256": file_digest(path),
    }


def verify_raw_files(config: DataConfig) -> list[dict[str, Any]]:
    return [_verify_file(config.raw_file(source["name"]), source) for source in config.files]


def _download_one(config: DataConfig, source: dict[str, Any], force: bool) -> dict[str, Any]:
    destination = config.raw_file(source["name"])
    if destination.exists() and not force:
        return _verify_file(destination, source)

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(
        source["url"],
        headers={"User-Agent": "DxClinic/0.1 DDXPlus reproducibility pipeline"},
    )
    timeout = config.data["download"]["timeout_seconds"]
    chunk_size = config.data["download"]["chunk_size_bytes"]
    with (
        urllib.request.urlopen(request, timeout=timeout) as response,
        temporary.open("wb") as handle,
    ):
        while chunk := response.read(chunk_size):
            handle.write(chunk)
    record = _verify_file(temporary, source)
    os.replace(temporary, destination)
    record["name"] = destination.name
    return record


def download_dataset(
    config: DataConfig, selected_names: set[str] | None = None, force: bool = False
) -> list[dict[str, Any]]:
    known_names = {source["name"] for source in config.files}
    unknown = (selected_names or set()) - known_names
    if unknown:
        raise ValueError(f"Unknown source files: {', '.join(sorted(unknown))}")
    records = []
    for source in config.files:
        if selected_names and source["name"] not in selected_names:
            continue
        record = _download_one(config, source, force)
        records.append(record)
        print(f"Verified {record['name']} ({record['size_bytes']} bytes)")
    return records


def inspect_patient_archive(path: Path) -> dict[str, Any]:
    if not zipfile.is_zipfile(path):
        raise ValueError(f"Invalid patient archive: {path}")
    with zipfile.ZipFile(path) as archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        if len(members) != 1:
            raise ValueError(f"Expected one CSV member in {path}, found {len(members)}")
        member = members[0]
        with archive.open(member) as handle:
            header = handle.readline().decode("utf-8-sig").strip()
        return {
            "member": member.filename,
            "compressed_size_bytes": member.compress_size,
            "uncompressed_size_bytes": member.file_size,
            "header": header.split(","),
        }


def _metadata_counts(config: DataConfig) -> dict[str, int]:
    evidences = json.loads((config.raw_dir / "release_evidences.json").read_text(encoding="utf-8"))
    conditions = json.loads(
        (config.raw_dir / "release_conditions.json").read_text(encoding="utf-8")
    )
    if len(evidences) != config.data["evidence_count"]:
        raise ValueError(f"Expected 223 evidences, found {len(evidences)}")
    if len(conditions) != config.data["pathology_count"]:
        raise ValueError(f"Expected 49 conditions, found {len(conditions)}")
    return {"evidence_count": len(evidences), "condition_count": len(conditions)}


def _split_manifest(
    config: DataConfig, records: list[dict[str, Any]], created_at: str
) -> dict[str, Any]:
    by_name = {record["name"]: record for record in records}
    partitions = {}
    for name, partition in config.data["split"]["partitions"].items():
        source_name = partition["source_file"]
        record = by_name[source_name]
        partitions[name] = {
            "source_file": source_name,
            "source_partition": partition["source_partition"],
            "role": partition["role"],
            "source_md5": record["md5_actual"],
            "source_sha256": record["sha256"],
            "archive_member": record["archive"]["member"],
            "case_count": None,
        }
    return {
        "dataset": config.data["dataset"],
        "language": config.data["language"],
        "source_version": config.data["source"]["version"],
        "source_doi": config.data["source"]["doi"],
        "strategy": config.data["split"]["strategy"],
        "unit": config.data["split"]["unit"],
        "seed": config.data["split"]["seed"],
        "created_at": created_at,
        "counts_pending_preprocessing": True,
        "total_case_count": None,
        "case_id": config.data["split"]["case_id"],
        "rules": config.data["rules"],
        "partitions": partitions,
    }


def build_inventory(config: DataConfig) -> dict[str, Any]:
    records = verify_raw_files(config)
    created_at = datetime.now(UTC).isoformat()
    for record in records:
        if record["name"].endswith(".zip"):
            record["archive"] = inspect_patient_archive(config.raw_file(record["name"]))
    inventory = {
        "dataset": config.data["dataset"],
        "status": "verified",
        "created_at": created_at,
        "source": config.data["source"],
        "counts": _metadata_counts(config),
        "files": records,
    }
    write_json(config.inventory_path, inventory)
    write_yaml(config.split_manifest_path, _split_manifest(config, records, created_at))
    return inventory


def update_split_counts(config: DataConfig, counts: dict[str, int]) -> None:
    manifest = load_yaml(config.split_manifest_path)
    for partition, count in counts.items():
        manifest["partitions"][partition]["case_count"] = count
    manifest["total_case_count"] = sum(counts.values())
    manifest["counts_pending_preprocessing"] = False
    write_yaml(config.split_manifest_path, manifest)
    if config.inventory_path.is_file():
        inventory = json.loads(config.inventory_path.read_text(encoding="utf-8"))
        inventory["counts"]["case_count"] = sum(counts.values())
        inventory["counts"]["partition_case_counts"] = counts
        write_json(config.inventory_path, inventory)
