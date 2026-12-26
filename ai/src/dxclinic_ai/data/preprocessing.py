import ast
import hashlib
import json
import os
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse

from dxclinic_ai.data.config import DataConfig, write_json
from dxclinic_ai.data.source import (
    file_digest,
    inspect_patient_archive,
    update_split_counts,
    verify_raw_files,
)


class DataValidationError(ValueError):
    pass


def _load_metadata(config: DataConfig) -> tuple[dict[str, Any], dict[str, Any]]:
    evidences = json.loads((config.raw_dir / "release_evidences.json").read_text(encoding="utf-8"))
    conditions = json.loads(
        (config.raw_dir / "release_conditions.json").read_text(encoding="utf-8")
    )
    return evidences, conditions


def build_feature_schema(config: DataConfig) -> dict[str, Any]:
    evidences, conditions = _load_metadata(config)
    evidence_tokens = []
    for name in sorted(evidences):
        definition = evidences[name]
        if definition["data_type"] == "B":
            evidence_tokens.append(name)
            continue
        values = definition["possible-values"]
        if not values:
            raise DataValidationError(f"Evidence {name} has no possible values")
        evidence_tokens.extend(f"{name}_@_{value}" for value in values)

    feature_config = config.data["preprocessing"]["features"]
    feature_names = list(evidence_tokens)
    if feature_config["include_age"]:
        feature_names.append("AGE")
    if feature_config["include_sex"]:
        feature_names.extend(f"SEX={value}" for value in feature_config["sex_categories"])
    return {
        "pipeline_version": config.data["preprocessing"]["pipeline_version"],
        "evidence_tokens": evidence_tokens,
        "feature_names": feature_names,
        "feature_count": len(feature_names),
        "labels": sorted(conditions),
        "label_count": len(conditions),
        "age_scale": feature_config["age_scale"],
        "sex_categories": feature_config["sex_categories"],
    }


def _parse_literal(value: str, partition: str, row_index: int, column: str) -> Any:
    try:
        return ast.literal_eval(value)
    except (SyntaxError, ValueError) as error:
        raise DataValidationError(
            f"Invalid {column} at {partition}:{row_index}: {error}"
        ) from error


def _parse_evidences(
    value: str,
    partition: str,
    row_index: int,
    vocabulary: set[str],
) -> set[str]:
    parsed = _parse_literal(value, partition, row_index, "EVIDENCES")
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise DataValidationError(f"EVIDENCES must be a list of strings at {partition}:{row_index}")
    unknown = sorted(set(parsed) - vocabulary)
    if unknown:
        preview = ", ".join(unknown[:5])
        raise DataValidationError(f"Unknown evidence tokens at {partition}:{row_index}: {preview}")
    return set(parsed)


def _validate_differential(value: str, partition: str, row_index: int, labels: set[str]) -> None:
    parsed = _parse_literal(value, partition, row_index, "DIFFERENTIAL_DIAGNOSIS")
    if not isinstance(parsed, list):
        raise DataValidationError(f"Differential must be a list at {partition}:{row_index}")
    for item in parsed:
        if not isinstance(item, list) or len(item) != 2:
            raise DataValidationError(f"Invalid differential pair at {partition}:{row_index}")
        label, score = item
        if label not in labels or not isinstance(score, int | float):
            raise DataValidationError(f"Invalid differential entry at {partition}:{row_index}")
        if not np.isfinite(score) or not 0 <= score <= 1:
            raise DataValidationError(f"Invalid differential score at {partition}:{row_index}")


def _atomic_save_sparse(path: Path, matrix: sparse.csr_matrix) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        sparse.save_npz(handle, matrix)
    os.replace(temporary, path)


def _atomic_save_arrays(path: Path, **arrays: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as handle:
        np.savez_compressed(handle, **arrays)
    os.replace(temporary, path)


def _relative(config: DataConfig, path: Path) -> str:
    return path.relative_to(config.root).as_posix()


def _cache_key(config: DataConfig, records: list[dict[str, Any]]) -> str:
    value = {
        "config_fingerprint": config.source_fingerprint(),
        "source_sha256": {record["name"]: record["sha256"] for record in records},
    }
    serialized = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _process_partition(
    config: DataConfig,
    partition: str,
    schema: dict[str, Any],
    source_sha256: str,
    cache_key: str,
) -> dict[str, Any]:
    partition_config = config.data["split"]["partitions"][partition]
    source_path = config.raw_file(partition_config["source_file"])
    preprocessing = config.data["preprocessing"]
    columns = preprocessing["columns"]
    expected_columns = set(columns.values())
    feature_names = schema["feature_names"]
    token_indices = {token: index for index, token in enumerate(schema["evidence_tokens"])}
    vocabulary = set(token_indices)
    label_indices = {label: index for index, label in enumerate(schema["labels"])}
    labels = set(label_indices)
    sex_categories = set(schema["sex_categories"])

    include_age = preprocessing["features"]["include_age"]
    include_sex = preprocessing["features"]["include_sex"]
    age_index = len(schema["evidence_tokens"]) if include_age else None
    sex_start = len(schema["evidence_tokens"]) + int(include_age)
    sex_indices = {value: sex_start + index for index, value in enumerate(schema["sex_categories"])}

    matrix_chunks = []
    case_ids = []
    case_labels = []
    case_label_indices = []
    initial_evidences = []
    differentials = []
    label_counts: Counter[str] = Counter()
    sex_counts: Counter[str] = Counter()
    age_sum = 0.0
    age_min = float("inf")
    age_max = float("-inf")
    row_offset = 0

    with zipfile.ZipFile(source_path) as archive:
        member_name = inspect_patient_archive(source_path)["member"]
        with archive.open(member_name) as binary_handle:
            import io

            with io.TextIOWrapper(
                binary_handle,
                encoding=preprocessing["csv"]["encoding"],
                newline="",
            ) as text_handle:
                chunks = pd.read_csv(
                    text_handle,
                    chunksize=preprocessing["csv"]["chunksize"],
                    dtype="str",
                    keep_default_na=False,
                )
                for chunk in chunks:
                    if set(chunk.columns) != expected_columns:
                        raise DataValidationError(
                            f"Unexpected columns in {source_path.name}: {list(chunk.columns)}"
                        )
                    column_indices = {name: index for index, name in enumerate(chunk.columns)}
                    matrix_rows = []
                    matrix_columns = []
                    matrix_values = []
                    for local_index, values in enumerate(chunk.itertuples(index=False, name=None)):
                        row_index = row_offset + local_index
                        evidence_value = values[column_indices[columns["evidences"]]]
                        tokens = _parse_evidences(evidence_value, partition, row_index, vocabulary)
                        indices = sorted(token_indices[token] for token in tokens)
                        matrix_rows.extend([local_index] * len(indices))
                        matrix_columns.extend(indices)
                        matrix_values.extend([1.0] * len(indices))

                        age = float(values[column_indices[columns["age"]]])
                        if not np.isfinite(age) or age < 0:
                            raise DataValidationError(f"Invalid age at {partition}:{row_index}")
                        age_sum += age
                        age_min = min(age_min, age)
                        age_max = max(age_max, age)
                        if include_age:
                            matrix_rows.append(local_index)
                            matrix_columns.append(age_index)
                            matrix_values.append(age / schema["age_scale"])

                        sex = values[column_indices[columns["sex"]]]
                        if sex not in sex_categories:
                            raise DataValidationError(f"Invalid sex at {partition}:{row_index}")
                        sex_counts[sex] += 1
                        if include_sex:
                            matrix_rows.append(local_index)
                            matrix_columns.append(sex_indices[sex])
                            matrix_values.append(1.0)

                        label = values[column_indices[columns["target"]]]
                        if label not in labels:
                            raise DataValidationError(
                                f"Unknown pathology {label!r} at {partition}:{row_index}"
                            )
                        initial = values[column_indices[columns["initial_evidence"]]]
                        if initial not in tokens:
                            raise DataValidationError(
                                "Initial evidence is absent from EVIDENCES at "
                                f"{partition}:{row_index}"
                            )
                        differential = values[column_indices[columns["differential"]]]
                        _validate_differential(differential, partition, row_index, labels)

                        case_ids.append(f"{partition}:{row_index:08d}")
                        case_labels.append(label)
                        case_label_indices.append(label_indices[label])
                        initial_evidences.append(initial)
                        differentials.append(differential)
                        label_counts[label] += 1

                    matrix_chunks.append(
                        sparse.csr_matrix(
                            (matrix_values, (matrix_rows, matrix_columns)),
                            shape=(len(chunk), len(feature_names)),
                            dtype=np.float64,
                        )
                    )
                    row_offset += len(chunk)
                    print(f"{partition}: processed {row_offset} cases", flush=True)

    if row_offset == 0:
        raise DataValidationError(f"No cases found in {source_path}")
    if partition == "train" and set(label_counts) != labels:
        missing = sorted(labels - set(label_counts))
        raise DataValidationError(f"Training partition is missing labels: {missing}")

    matrix = sparse.vstack(matrix_chunks, format="csr", dtype=np.float64)
    output_config = preprocessing["output"]
    features_path = config.processed_dir / output_config["features_file"].format(
        partition=partition
    )
    arrays_path = config.processed_dir / output_config["arrays_file"].format(partition=partition)
    metadata_path = config.processed_dir / output_config["metadata_file"].format(
        partition=partition
    )
    _atomic_save_sparse(features_path, matrix)
    _atomic_save_arrays(
        arrays_path,
        case_ids=np.asarray(case_ids),
        labels=np.asarray(case_labels),
        label_indices=np.asarray(case_label_indices, dtype=np.int64),
        initial_evidences=np.asarray(initial_evidences),
        differentials=np.asarray(differentials),
    )
    metadata = {
        "partition": partition,
        "case_count": row_offset,
        "feature_count": len(feature_names),
        "nonzero_count": int(matrix.nnz),
        "label_counts": dict(sorted(label_counts.items())),
        "sex_counts": dict(sorted(sex_counts.items())),
        "age": {
            "min": age_min,
            "max": age_max,
            "mean": age_sum / row_offset,
        },
        "source_file": source_path.name,
        "source_sha256": source_sha256,
        "cache_key": cache_key,
        "outputs": {
            "features": {
                "path": _relative(config, features_path),
                "sha256": file_digest(features_path),
            },
            "arrays": {
                "path": _relative(config, arrays_path),
                "sha256": file_digest(arrays_path),
            },
        },
    }
    write_json(metadata_path, metadata)
    return metadata


def _cached_outputs_valid(config: DataConfig, cached: dict[str, Any]) -> bool:
    for metadata in cached["partitions"].values():
        for output in metadata["outputs"].values():
            path = config.resolve(output["path"])
            if not path.is_file() or file_digest(path) != output["sha256"]:
                return False
    return True


def prepare_dataset(config: DataConfig, force: bool = False) -> dict[str, Any]:
    if not config.inventory_path.is_file() or not config.split_manifest_path.is_file():
        raise FileNotFoundError("Run 'dxclinic-data inventory' before preprocessing")
    records = verify_raw_files(config)
    cache_key = _cache_key(config, records)
    output_config = config.data["preprocessing"]["output"]
    cache_path = config.processed_dir / output_config["cache_manifest"]
    if cache_path.is_file() and not force and config.data["preprocessing"]["cache"]["enabled"]:
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        if cached.get("cache_key") == cache_key and _cached_outputs_valid(config, cached):
            counts = {
                partition: metadata["case_count"]
                for partition, metadata in cached["partitions"].items()
            }
            update_split_counts(config, counts)
            print(f"Using cached preprocessing outputs: {cache_key}")
            return cached

    schema = build_feature_schema(config)
    schema_serialized = json.dumps(schema, sort_keys=True, separators=(",", ":"))
    schema_sha256 = hashlib.sha256(schema_serialized.encode("utf-8")).hexdigest()
    schema["sha256"] = schema_sha256
    vocabulary_path = config.processed_dir / output_config["vocabulary_file"]
    write_json(vocabulary_path, schema)

    records_by_name = {record["name"]: record for record in records}
    partition_metadata = {}
    for partition in config.data["split"]["partitions"]:
        source_name = config.data["split"]["partitions"][partition]["source_file"]
        partition_metadata[partition] = _process_partition(
            config,
            partition,
            schema,
            records_by_name[source_name]["sha256"],
            cache_key,
        )
    counts = {
        partition: metadata["case_count"] for partition, metadata in partition_metadata.items()
    }
    update_split_counts(config, counts)
    manifest = {
        "dataset": config.data["dataset"],
        "status": "complete",
        "created_at": datetime.now(UTC).isoformat(),
        "cache_key": cache_key,
        "schema_sha256": schema_sha256,
        "source_sha256": {record["name"]: record["sha256"] for record in records},
        "vocabulary": {
            "path": _relative(config, vocabulary_path),
            "sha256": file_digest(vocabulary_path),
        },
        "partitions": partition_metadata,
        "total_case_count": sum(counts.values()),
    }
    write_json(cache_path, manifest)
    return manifest
