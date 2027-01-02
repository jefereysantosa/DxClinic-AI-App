import ast
import csv
import zipfile

import pytest
import yaml

from dxclinic_ai.data.source import file_digest
from dxclinic_ai.data.vignettes import (
    VignetteSourceError,
    generate_derived_vignettes,
    select_train_rows,
)


def source_rows():
    return [
        {
            "AGE": str(30 + index),
            "SEX": "F" if index % 2 else "M",
            "PATHOLOGY": "Bronchitis",
            "INITIAL_EVIDENCE": "E_201",
            "EVIDENCES": str(["E_201", "E_162"][: 1 + index % 2]),
            "DIFFERENTIAL_DIAGNOSIS": str([["Bronchitis", 0.8], ["URTI", 0.2]]),
        }
        for index in range(5)
    ]


def write_source(tmp_path, rows=None):
    rows = rows or source_rows()
    evidences_path = tmp_path / "release_evidences.json"
    conditions_path = tmp_path / "release_conditions.json"
    evidences_path.write_text(
        json_dumps(
            {
                "E_201": {"question_en": "Do you have a cough?", "possible-values": []},
                "E_162": {"question_en": "Have you lost weight?", "possible-values": []},
            }
        ),
        encoding="utf-8",
    )
    conditions_path.write_text(
        json_dumps({"Bronchitis": {}, "URTI": {}}),
        encoding="utf-8",
    )
    archive_path = tmp_path / "release_train_patients.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        with archive.open("release_train_patients", "w") as handle:
            import io

            text = io.TextIOWrapper(handle, encoding="utf-8", newline="")
            writer = csv.DictWriter(text, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
            text.flush()
    return archive_path, evidences_path, conditions_path, rows


def json_dumps(value):
    import json

    return json.dumps(value)


def generate(tmp_path, partition="train", rows=None, expected_sha256=None):
    archive, evidences, conditions, rows = write_source(tmp_path, rows)
    output = tmp_path / "draft.yaml"
    manifest = generate_derived_vignettes(
        archive_path=archive,
        evidences_path=evidences,
        conditions_path=conditions,
        output_path=output,
        total_case_count=len(rows),
        expected_source_sha256=expected_sha256 or file_digest(archive),
        sample_count=2,
        seed=2026,
        partition=partition,
    )
    return manifest, output, rows


def test_train_row_selection_is_reproducible_and_bounded():
    first = select_train_rows(1000, 8, 2026)
    second = select_train_rows(1000, 8, 2026)

    assert first == second
    assert len(first) == len(set(first)) == 8
    assert all(0 <= row < 1000 for row in first)
    assert first != select_train_rows(1000, 8, 2027)
    with pytest.raises(ValueError, match="sample_count"):
        select_train_rows(4, 5, 2026)


def test_generator_preserves_source_case_and_marks_review_pending(tmp_path):
    manifest, output, rows = generate(tmp_path)

    assert output.is_file()
    assert manifest["origin"] == "derived_synthetic"
    assert manifest["review_status"] == "pending"
    assert manifest["reviewer"] is None
    assert manifest["selection"]["seed"] == 2026
    assert len(manifest["vignettes"]) == 2
    for item in manifest["vignettes"]:
        source = item["source"]
        original = rows[source["row_index"]]
        assert source["partition"] == "train"
        assert item["review_status"] == "pending"
        assert item["origin"] == "derived_synthetic"
        assert item["confirmed_finding_codes"] == ast.literal_eval(original["EVIDENCES"])
        assert item["structured_case"]["age"] == int(original["AGE"])
        assert item["structured_case"]["sex"] == original["SEX"]
        assert item["structured_case"]["pathology"] == original["PATHOLOGY"]
        assert item["structured_case"]["differentials"] == ast.literal_eval(
            original["DIFFERENTIAL_DIAGNOSIS"]
        )
        assert len(item["source"]["source_sha256"]) == 64
    saved = yaml.safe_load(output.read_text(encoding="utf-8"))
    assert saved["review_status"] == "pending"


def test_narrative_excludes_ground_truth_and_does_not_invent_missing_fields(tmp_path):
    manifest, _, _ = generate(tmp_path)

    assert manifest["derivation"]["ground_truth_in_narrative"] is False
    assert manifest["derivation"]["differentials_in_narrative"] is False
    for item in manifest["vignettes"]:
        content = item["content"]
        assert item["structured_case"]["pathology"] not in content
        assert "Bronchitis" not in content
        assert "URTI" not in content
        assert "not provided by DDXPlus and were not inferred" in content
        assert "two days" not in content
        assert set(item["not_provided_not_inferred"]) == {
            "duration",
            "medical_history",
            "medications",
            "exam_results",
            "initial_diagnosis",
        }


def test_generator_rejects_non_train_partition(tmp_path):
    with pytest.raises(ValueError, match="partition=train"):
        generate(tmp_path, partition="test")


def test_generator_rejects_source_checksum_mismatch(tmp_path):
    with pytest.raises(VignetteSourceError, match="Checksum arsip train"):
        generate(tmp_path, expected_sha256="0" * 64)


def test_generator_rejects_unknown_evidence(tmp_path):
    rows = source_rows()
    rows[0]["EVIDENCES"] = "['E_999']"
    with pytest.raises(VignetteSourceError, match="Evidence tidak dikenal"):
        generate(tmp_path, rows=rows)
