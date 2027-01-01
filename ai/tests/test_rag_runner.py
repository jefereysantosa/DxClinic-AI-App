from pathlib import Path

import pytest

from dxclinic_ai.data.config import write_json
from dxclinic_ai.evaluation.rag import FailureRecord
from dxclinic_ai.evaluation.rag_runner import main, run_rag_evaluation

PROTOCOL_PATH = Path(__file__).resolve().parents[2] / "ai/configs/evaluation/protocol.yaml"


def write_inputs(tmp_path):
    vignettes = tmp_path / "vignettes.json"
    outputs = tmp_path / "outputs.json"
    reviews = tmp_path / "reviews.json"
    failures = tmp_path / "failures.json"
    write_json(
        vignettes,
        {
            "vignettes": [
                {
                    "case_id": "case-1",
                    "split": "train",
                    "content": "Kasus nonklinis sintetis.",
                    "confirmed_finding_codes": ["E_201"],
                }
            ]
        },
    )
    source = {
        "source_id": "source-1",
        "title": "Panduan sintetis",
        "publisher": "Penerbit resmi",
        "url": "https://example.org/guide",
        "version": "v1",
        "checksum_sha256": "a" * 64,
        "license_or_permission": "Synthetic test fixture",
        "published_at": None,
        "accessed_at": None,
        "language": "id",
        "reviewer": "Reviewer Tim",
        "review_status": "approved",
    }
    write_json(
        outputs,
        {
            "outputs": [
                {
                    "system": "direct_llm",
                    "case_id": "case-1",
                    "model_version": "qwen-test",
                    "prompt_version": "direct-v1",
                    "corpus_version": None,
                    "calibration_version": "calibration-v1",
                    "sections": [
                        {
                            "kind": "case_summary",
                            "content": "Report direct sintetis.",
                            "citations": [],
                        }
                    ],
                    "extracted_finding_codes": ["E_201", "E_999"],
                    "retrieved_evidence": [],
                },
                {
                    "system": "rag",
                    "case_id": "case-1",
                    "model_version": "qwen-test",
                    "prompt_version": "rag-v1",
                    "corpus_version": "corpus-v1",
                    "calibration_version": "calibration-v1",
                    "sections": [
                        {
                            "kind": "evidence_explanation",
                            "content": "Report RAG sintetis.",
                            "citations": [
                                {
                                    "source_id": "source-1",
                                    "chunk_id": "chunk-1",
                                    "excerpt": "Excerpt aktual.",
                                }
                            ],
                        }
                    ],
                    "extracted_finding_codes": ["E_201"],
                    "retrieved_evidence": [
                        {
                            "source": source,
                            "chunk_id": "chunk-1",
                            "excerpt": "Excerpt aktual.",
                            "retrieval_score": 0.9,
                        }
                    ],
                },
            ]
        },
    )
    write_json(
        reviews,
        {
            "reviews": [
                {
                    "system": "direct_llm",
                    "case_id": "case-1",
                    "section_index": 0,
                    "claim_count": 2,
                    "supported_claim_count": 1,
                    "reviewer": "Reviewer A",
                },
                {
                    "system": "rag",
                    "case_id": "case-1",
                    "section_index": 0,
                    "claim_count": 2,
                    "supported_claim_count": 2,
                    "reviewer": "Reviewer A",
                },
            ]
        },
    )
    write_json(
        failures,
        {
            "failures": [
                {
                    "system": "direct_llm",
                    "case_id": "case-1",
                    "category": "extraction_error",
                    "reviewer": "Reviewer A",
                },
                {
                    "system": "rag",
                    "case_id": "case-1",
                    "category": "retrieval_error",
                    "reviewer": "Reviewer A",
                },
            ]
        },
    )
    return vignettes, outputs, reviews, failures


def test_runner_loads_inputs_and_writes_reproducible_evaluation_manifest(tmp_path):
    vignettes, outputs, reviews, failures = write_inputs(tmp_path)
    first_path = tmp_path / "result-first.json"
    second_path = tmp_path / "result-second.json"

    first = run_rag_evaluation(
        vignettes_path=vignettes,
        outputs_path=outputs,
        reviews_path=reviews,
        failures_path=failures,
        protocol_path=PROTOCOL_PATH,
        output_path=first_path,
    )
    second = run_rag_evaluation(
        vignettes_path=vignettes,
        outputs_path=outputs,
        reviews_path=reviews,
        failures_path=failures,
        protocol_path=PROTOCOL_PATH,
        output_path=second_path,
    )

    assert first_path.is_file()
    assert first == second
    assert first["evaluation_scope"] == "development"
    assert first["systems"]["rag"]["citation_accuracy"] == 1.0
    assert first["systems"]["direct_llm"]["unsupported_finding_rate"] == 0.5
    assert first["systems"]["rag"]["evidence_faithfulness"] == 1.0
    taxonomy = first["failure_taxonomy"]
    assert taxonomy["review_status"] == "recorded"
    assert taxonomy["record_count"] == 2
    assert taxonomy["by_system"]["direct_llm"]["extraction_error"] == 1
    assert taxonomy["by_system"]["rag"]["retrieval_error"] == 1
    for artifact in first["input_artifacts"].values():
        assert len(artifact["sha256"]) == 64


def test_cli_executes_real_file_based_evaluation(tmp_path, capsys):
    vignettes, outputs, reviews, failures = write_inputs(tmp_path)
    output = tmp_path / "cli-result.json"

    result = main(
        [
            "--vignettes",
            str(vignettes),
            "--outputs",
            str(outputs),
            "--reviews",
            str(reviews),
            "--failures",
            str(failures),
            "--protocol",
            str(PROTOCOL_PATH),
            "--output",
            str(output),
        ]
    )

    assert result == 0
    assert output.is_file()
    assert "Paired cases: 1" in capsys.readouterr().out


def test_runner_fails_when_required_assets_are_missing(tmp_path):
    output = tmp_path / "result.json"

    with pytest.raises(FileNotFoundError):
        run_rag_evaluation(
            vignettes_path=tmp_path / "missing-vignettes.json",
            outputs_path=tmp_path / "missing-outputs.json",
            reviews_path=tmp_path / "missing-reviews.json",
            protocol_path=PROTOCOL_PATH,
            output_path=output,
        )

    assert not output.exists()


def test_failure_record_rejects_unknown_category():
    with pytest.raises(ValueError, match="Kategori failure"):
        FailureRecord(
            system="rag",
            case_id="case-1",
            category="unknown",
            reviewer="Reviewer A",
        )


def test_failure_record_must_reference_existing_case(tmp_path):
    vignettes, outputs, reviews, _ = write_inputs(tmp_path)
    failures = tmp_path / "invalid-failures.json"
    write_json(
        failures,
        {
            "failures": [
                {
                    "system": "rag",
                    "case_id": "unknown-case",
                    "category": "retrieval_error",
                    "reviewer": "Reviewer A",
                }
            ]
        },
    )

    with pytest.raises(ValueError, match="tidak tersedia"):
        run_rag_evaluation(
            vignettes_path=vignettes,
            outputs_path=outputs,
            reviews_path=reviews,
            failures_path=failures,
            protocol_path=PROTOCOL_PATH,
            output_path=tmp_path / "result.json",
        )
