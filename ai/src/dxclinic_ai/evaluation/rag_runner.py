import argparse
import hashlib
from pathlib import Path
from typing import Any

import yaml

from dxclinic_ai.data.config import write_json
from dxclinic_ai.evaluation.rag import (
    EvaluationVignette,
    FailureRecord,
    FaithfulnessReview,
    ReportCitation,
    ReportOutput,
    ReportSection,
    evaluate_rag_experiment,
)
from dxclinic_ai.retrieval.types import RetrievedEvidence, SourceReference


def _records(path: Path, key: str) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        document = yaml.safe_load(handle)
    records = document.get(key) if isinstance(document, dict) else document
    if not isinstance(records, list):
        raise ValueError(f"Input {path} harus berupa list atau objek dengan field {key}.")
    if any(not isinstance(item, dict) for item in records):
        raise ValueError(f"Setiap record pada {path} harus berupa objek.")
    return records


def load_vignettes(path: Path) -> tuple[EvaluationVignette, ...]:
    return tuple(
        EvaluationVignette(
            **{
                **item,
                "confirmed_finding_codes": tuple(item.get("confirmed_finding_codes", ())),
            }
        )
        for item in _records(path, "vignettes")
    )


def load_outputs(path: Path) -> tuple[ReportOutput, ...]:
    outputs = []
    for item in _records(path, "outputs"):
        sections = tuple(
            ReportSection(
                **{
                    **section,
                    "citations": tuple(
                        ReportCitation(**citation) for citation in section.get("citations", ())
                    ),
                }
            )
            for section in item.get("sections", ())
        )
        retrieved = tuple(
            RetrievedEvidence(
                source=SourceReference(**evidence["source"]),
                chunk_id=evidence["chunk_id"],
                excerpt=evidence["excerpt"],
                retrieval_score=evidence["retrieval_score"],
            )
            for evidence in item.get("retrieved_evidence", ())
        )
        outputs.append(
            ReportOutput(
                **{
                    **item,
                    "sections": sections,
                    "extracted_finding_codes": tuple(item.get("extracted_finding_codes", ())),
                    "retrieved_evidence": retrieved,
                }
            )
        )
    return tuple(outputs)


def load_reviews(path: Path) -> tuple[FaithfulnessReview, ...]:
    return tuple(FaithfulnessReview(**item) for item in _records(path, "reviews"))


def load_failures(path: Path | None) -> tuple[FailureRecord, ...]:
    if path is None:
        return ()
    return tuple(FailureRecord(**item) for item in _records(path, "failures"))


def _input_version(path: Path) -> dict[str, str]:
    return {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def run_rag_evaluation(
    *,
    vignettes_path: Path,
    outputs_path: Path,
    reviews_path: Path,
    protocol_path: Path,
    output_path: Path,
    failures_path: Path | None = None,
) -> dict[str, Any]:
    vignettes = load_vignettes(vignettes_path)
    outputs = load_outputs(outputs_path)
    reviews = load_reviews(reviews_path)
    failures = load_failures(failures_path)
    result = evaluate_rag_experiment(
        vignettes,
        outputs,
        reviews,
        protocol_path,
        failures=failures,
    )
    result["evaluation_scope"] = (
        "final_test" if any(item.split == "test" for item in vignettes) else "development"
    )
    result["input_artifacts"] = {
        "vignettes": _input_version(vignettes_path),
        "outputs": _input_version(outputs_path),
        "reviews": _input_version(reviews_path),
        "protocol": _input_version(protocol_path),
        "failures": _input_version(failures_path) if failures_path else None,
    }
    write_json(output_path, result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluasi direct LLM versus RAG dari manifest lokal"
    )
    parser.add_argument("--vignettes", type=Path, required=True)
    parser.add_argument("--outputs", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--failures", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_rag_evaluation(
        vignettes_path=args.vignettes,
        outputs_path=args.outputs,
        reviews_path=args.reviews,
        failures_path=args.failures,
        protocol_path=args.protocol,
        output_path=args.output,
    )
    print(f"RAG evaluation manifest: {args.output}")
    print(f"Paired cases: {len(result['paired_case_ids'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
