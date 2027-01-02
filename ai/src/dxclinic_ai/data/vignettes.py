import ast
import csv
import json
import math
import random
import zipfile
from io import TextIOWrapper
from pathlib import Path
from typing import Any

from dxclinic_ai.data.config import DataConfig, load_yaml, write_yaml
from dxclinic_ai.data.source import file_digest, inspect_patient_archive

_NOT_PROVIDED_FIELDS = (
    "duration",
    "medical_history",
    "medications",
    "exam_results",
    "initial_diagnosis",
)


class VignetteSourceError(ValueError):
    pass


def select_train_rows(case_count: int, sample_count: int, seed: int) -> list[int]:
    if case_count <= 0:
        raise ValueError("case_count harus positif.")
    if sample_count <= 0 or sample_count > case_count:
        raise ValueError("sample_count harus positif dan tidak melebihi case_count.")
    return sorted(random.Random(seed).sample(range(case_count), sample_count))


def _literal(value: str, field: str, case_id: str) -> Any:
    try:
        return ast.literal_eval(value)
    except (SyntaxError, ValueError) as error:
        raise VignetteSourceError(f"Field {field} tidak valid pada {case_id}.") from error


def _validate_source_case(
    row: dict[str, str],
    *,
    case_id: str,
    evidences: dict[str, Any],
    conditions: dict[str, Any],
) -> dict[str, Any]:
    try:
        age = int(row["AGE"])
    except (KeyError, ValueError) as error:
        raise VignetteSourceError(f"AGE tidak valid pada {case_id}.") from error
    sex = row.get("SEX")
    if not 0 <= age <= 120 or sex not in {"F", "M"}:
        raise VignetteSourceError(f"AGE/SEX tidak valid pada {case_id}.")
    tokens = _literal(row.get("EVIDENCES", ""), "EVIDENCES", case_id)
    if (
        not isinstance(tokens, list)
        or not tokens
        or any(not isinstance(item, str) for item in tokens)
        or len(set(tokens)) != len(tokens)
    ):
        raise VignetteSourceError(f"EVIDENCES tidak valid pada {case_id}.")
    vocabulary = set(evidences)
    for code, definition in evidences.items():
        vocabulary.update(f"{code}_@_{value}" for value in definition.get("possible-values", []))
    unknown = set(tokens) - vocabulary
    if unknown:
        raise VignetteSourceError(f"Evidence tidak dikenal pada {case_id}: {sorted(unknown)}")
    initial = row.get("INITIAL_EVIDENCE")
    if initial not in vocabulary:
        raise VignetteSourceError(f"INITIAL_EVIDENCE tidak valid pada {case_id}.")
    pathology = row.get("PATHOLOGY")
    if pathology not in conditions:
        raise VignetteSourceError(f"PATHOLOGY tidak valid pada {case_id}.")
    differential = _literal(
        row.get("DIFFERENTIAL_DIAGNOSIS", ""),
        "DIFFERENTIAL_DIAGNOSIS",
        case_id,
    )
    if not isinstance(differential, list) or not differential:
        raise VignetteSourceError(f"DIFFERENTIAL_DIAGNOSIS tidak valid pada {case_id}.")
    for item in differential:
        if (
            not isinstance(item, list)
            or len(item) != 2
            or item[0] not in conditions
            or not isinstance(item[1], int | float)
            or not math.isfinite(item[1])
            or not 0 <= item[1] <= 1
        ):
            raise VignetteSourceError(f"Entry diferensial tidak valid pada {case_id}.")
    if not any(item[0] == pathology for item in differential):
        raise VignetteSourceError(f"Ground truth tidak ada dalam diferensial pada {case_id}.")
    return {
        "age": age,
        "sex": sex,
        "evidences": tokens,
        "initial_evidence": initial,
        "pathology": pathology,
        "differentials": differential,
    }


def _evidence_label(token: str, evidences: dict[str, Any]) -> str:
    base, separator, value = token.partition("_@_")
    definition = evidences.get(base)
    if definition is None:
        raise VignetteSourceError(f"Evidence {token} tidak memiliki metadata.")
    label = str(definition.get("question_en") or base)
    return f"{label} [source value: {value}]" if separator else label


def _narrative(case_id: str, case: dict[str, Any], evidences: dict[str, Any]) -> str:
    sex = "female" if case["sex"] == "F" else "male"
    evidence_text = "; ".join(
        f"{code}: {_evidence_label(code, evidences)}" for code in case["evidences"]
    )
    initial = case["initial_evidence"]
    initial_label = _evidence_label(initial, evidences)
    return (
        f"Derived synthetic vignette from DDXPlus source case {case_id}. "
        f"A {case['age']}-year-old {sex} synthetic patient. "
        f"Evidence recorded in the structured source: {evidence_text}. "
        f"Initial evidence recorded in the source: {initial}: {initial_label}. "
        "Duration, medical history, medications, examination results, and initial diagnosis "
        "are not provided by DDXPlus and were not inferred."
    )


def generate_derived_vignettes(
    *,
    archive_path: Path,
    evidences_path: Path,
    conditions_path: Path,
    output_path: Path,
    total_case_count: int,
    expected_source_sha256: str,
    sample_count: int,
    seed: int,
    partition: str = "train",
) -> dict[str, Any]:
    if partition != "train":
        raise ValueError("Generator vignette development hanya boleh memakai partition=train.")
    actual_sha256 = file_digest(archive_path)
    if actual_sha256 != expected_source_sha256:
        raise VignetteSourceError("Checksum arsip train tidak cocok dengan inventory.")
    evidences = json.loads(evidences_path.read_text(encoding="utf-8"))
    conditions = json.loads(conditions_path.read_text(encoding="utf-8"))
    archive = inspect_patient_archive(archive_path)
    selected_rows = select_train_rows(total_case_count, sample_count, seed)
    selected_set = set(selected_rows)
    cases = []
    with zipfile.ZipFile(archive_path) as source_archive:
        with (
            source_archive.open(archive["member"]) as raw_handle,
            TextIOWrapper(raw_handle, encoding="utf-8-sig", newline="") as text_handle,
        ):
            reader = csv.DictReader(text_handle)
            for row_index, row in enumerate(reader):
                if row_index not in selected_set:
                    continue
                case_id = f"train:{row_index:08d}"
                case = _validate_source_case(
                    row,
                    case_id=case_id,
                    evidences=evidences,
                    conditions=conditions,
                )
                cases.append(
                    {
                        "case_id": case_id,
                        "split": "train",
                        "origin": "derived_synthetic",
                        "review_status": "pending",
                        "reviewer": None,
                        "content": _narrative(case_id, case, evidences),
                        "confirmed_finding_codes": case["evidences"],
                        "source": {
                            "dataset": "DDXPlus",
                            "partition": "train",
                            "source_file": archive_path.name,
                            "row_index": row_index,
                            "source_sha256": actual_sha256,
                        },
                        "structured_case": case,
                        "evidence_mapping": [
                            {"code": code, "source_label": _evidence_label(code, evidences)}
                            for code in case["evidences"]
                        ],
                        "not_provided_not_inferred": list(_NOT_PROVIDED_FIELDS),
                    }
                )
                if len(cases) == sample_count:
                    break
    if len(cases) != sample_count:
        raise VignetteSourceError("Jumlah kasus arsip lebih kecil dari total_case_count.")
    manifest = {
        "schema_version": "1.0",
        "origin": "derived_synthetic",
        "review_status": "pending",
        "reviewer": None,
        "language": "en",
        "source": {
            "dataset": "DDXPlus",
            "partition": "train",
            "source_file": archive_path.name,
            "source_sha256": actual_sha256,
            "evidences_sha256": file_digest(evidences_path),
            "conditions_sha256": file_digest(conditions_path),
        },
        "selection": {
            "seed": seed,
            "sample_count": sample_count,
            "selected_rows": selected_rows,
            "case_id_rule": "train:{row_index:08d}",
        },
        "derivation": {
            "narrative_source": "structured_ddxplus_fields_and_release_evidence_labels",
            "ground_truth_in_narrative": False,
            "differentials_in_narrative": False,
            "not_provided_not_inferred": list(_NOT_PROVIDED_FIELDS),
        },
        "vignettes": cases,
    }
    write_yaml(output_path, manifest)
    return manifest


def generate_ddxplus_vignettes(
    config: DataConfig,
    *,
    output_path: Path,
    sample_count: int,
    seed: int,
) -> dict[str, Any]:
    inventory = json.loads(config.inventory_path.read_text(encoding="utf-8"))
    records = {item["name"]: item for item in inventory["files"]}
    source_name = config.data["split"]["partitions"]["train"]["source_file"]
    archive_path = config.raw_file(source_name)
    for name in ("release_evidences.json", "release_conditions.json"):
        if file_digest(config.raw_file(name)) != records[name]["sha256"]:
            raise VignetteSourceError(f"Checksum metadata {name} tidak cocok dengan inventory.")
    split_manifest = load_yaml(config.split_manifest_path)
    total_case_count = split_manifest["partitions"]["train"]["case_count"]
    resolved_output = output_path if output_path.is_absolute() else config.root / output_path
    return generate_derived_vignettes(
        archive_path=archive_path,
        evidences_path=config.raw_file("release_evidences.json"),
        conditions_path=config.raw_file("release_conditions.json"),
        output_path=resolved_output,
        total_case_count=total_case_count,
        expected_source_sha256=records[source_name]["sha256"],
        sample_count=sample_count,
        seed=seed,
    )
