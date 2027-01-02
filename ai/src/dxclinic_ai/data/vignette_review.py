import hashlib
from pathlib import Path
from typing import Any

from dxclinic_ai.data.config import load_yaml, write_yaml


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _content_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _load_pending_draft(path: Path) -> dict[str, Any]:
    draft = load_yaml(path)
    if (
        draft.get("origin") != "derived_synthetic"
        or draft.get("review_status") != "pending"
        or draft.get("reviewer") is not None
        or not isinstance(draft.get("vignettes"), list)
        or not draft["vignettes"]
    ):
        raise ValueError("Draft harus berupa derived_synthetic pending dengan vignette.")
    for item in draft["vignettes"]:
        if item.get("review_status") != "pending" or item.get("reviewer") is not None:
            raise ValueError("Setiap vignette draft harus pending dengan reviewer=null.")
    return draft


def create_review_pack(draft_path: Path, output_path: Path) -> dict[str, Any]:
    draft = _load_pending_draft(draft_path)
    reviews = [
        {
            "case_id": item["case_id"],
            "source_content": item["content"],
            "source_confirmed_finding_codes": item["confirmed_finding_codes"],
            "evidence_mapping": item["evidence_mapping"],
            "decision": "pending",
            "reviewer": None,
            "reviewed_at": None,
            "reviewed_content": None,
            "confirmed_finding_codes": None,
            "notes": None,
        }
        for item in draft["vignettes"]
    ]
    pack = {
        "schema_version": "1.0",
        "source_draft_path": str(draft_path),
        "source_draft_sha256": _digest(draft_path),
        "review_status": "pending",
        "reviews": reviews,
    }
    write_yaml(output_path, pack)
    return pack


def apply_vignette_reviews(
    *,
    draft_path: Path,
    reviews_path: Path,
    output_path: Path,
    vignette_version: str,
) -> dict[str, Any]:
    if not vignette_version.strip():
        raise ValueError("vignette_version wajib diisi.")
    draft = _load_pending_draft(draft_path)
    review_pack = load_yaml(reviews_path)
    if review_pack.get("source_draft_sha256") != _digest(draft_path):
        raise ValueError("Review pack tidak cocok dengan checksum draft.")
    reviews = review_pack.get("reviews")
    if not isinstance(reviews, list):
        raise ValueError("Review pack harus memiliki daftar reviews.")
    review_map = {item.get("case_id"): item for item in reviews}
    if len(review_map) != len(reviews):
        raise ValueError("case_id review harus unik.")
    draft_map = {item["case_id"]: item for item in draft["vignettes"]}
    if set(review_map) != set(draft_map):
        raise ValueError("Review harus mencakup seluruh case draft tanpa case tambahan.")

    approved = []
    rejected = []
    reviewers = set()
    for case_id, source_item in draft_map.items():
        review = review_map[case_id]
        decision = review.get("decision")
        if decision not in {"approved", "rejected"}:
            raise ValueError(f"Case {case_id} belum memiliki keputusan review final.")
        reviewer = review.get("reviewer")
        reviewed_at = review.get("reviewed_at")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError(f"Reviewer wajib diisi untuk case {case_id}.")
        if not isinstance(reviewed_at, str) or not reviewed_at.strip():
            raise ValueError(f"reviewed_at wajib diisi untuk case {case_id}.")
        reviewers.add(reviewer.strip())
        if decision == "rejected":
            rejected.append(case_id)
            continue
        content = review.get("reviewed_content") or source_item["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"Konten reviewed kosong untuk case {case_id}.")
        reviewed_codes = review.get("confirmed_finding_codes")
        if reviewed_codes is None:
            reviewed_codes = source_item["confirmed_finding_codes"]
        if (
            not isinstance(reviewed_codes, list)
            or not reviewed_codes
            or any(not isinstance(code, str) or not code.strip() for code in reviewed_codes)
            or len(set(reviewed_codes)) != len(reviewed_codes)
        ):
            raise ValueError(f"Confirmed findings tidak valid untuk case {case_id}.")
        if not set(reviewed_codes) <= set(source_item["confirmed_finding_codes"]):
            raise ValueError(f"Reviewer tidak boleh menambah kode di luar sumber untuk {case_id}.")
        approved.append(
            {
                **source_item,
                "content": content.strip(),
                "confirmed_finding_codes": reviewed_codes,
                "review_status": "approved",
                "reviewer": reviewer.strip(),
                "reviewed_at": reviewed_at.strip(),
                "review_notes": review.get("notes"),
                "original_content_sha256": _content_digest(source_item["content"]),
                "reviewed_content_sha256": _content_digest(content.strip()),
                "content_revised": content.strip() != source_item["content"],
                "confirmed_codes_revised": reviewed_codes != source_item["confirmed_finding_codes"],
            }
        )
    if not approved:
        raise ValueError("Minimal satu vignette harus disetujui.")
    manifest = {
        **{key: value for key, value in draft.items() if key not in {"review_status", "reviewer"}},
        "vignette_version": vignette_version,
        "review_status": "approved",
        "reviewers": sorted(reviewers),
        "frozen_for_evaluation": True,
        "review": {
            "source_draft_sha256": _digest(draft_path),
            "review_pack_sha256": _digest(reviews_path),
            "approved_case_ids": [item["case_id"] for item in approved],
            "rejected_case_ids": rejected,
            "approved_case_count": len(approved),
        },
        "vignettes": approved,
    }
    write_yaml(output_path, manifest)
    return manifest
