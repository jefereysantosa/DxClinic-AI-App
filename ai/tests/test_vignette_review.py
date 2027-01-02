import pytest

from dxclinic_ai.data.config import load_yaml, write_yaml
from dxclinic_ai.data.vignette_review import apply_vignette_reviews, create_review_pack


def make_draft(tmp_path):
    draft = {
        "schema_version": "1.0",
        "origin": "derived_synthetic",
        "review_status": "pending",
        "reviewer": None,
        "source": {"dataset": "DDXPlus", "partition": "train"},
        "selection": {"seed": 2026, "sample_count": 2},
        "vignettes": [
            {
                "case_id": f"train:{index:08d}",
                "split": "train",
                "origin": "derived_synthetic",
                "review_status": "pending",
                "reviewer": None,
                "content": f"Derived synthetic case {index}.",
                "confirmed_finding_codes": ["E_201", "E_162"],
                "source": {"row_index": index, "partition": "train"},
                "structured_case": {"age": 40, "sex": "M"},
                "evidence_mapping": [
                    {"code": "E_201", "source_label": "Do you have a cough?"},
                    {"code": "E_162", "source_label": "Have you lost weight?"},
                ],
                "not_provided_not_inferred": ["duration"],
            }
            for index in range(2)
        ],
    }
    path = tmp_path / "draft.yaml"
    write_yaml(path, draft)
    return path


def completed_pack(tmp_path):
    draft = make_draft(tmp_path)
    pack_path = tmp_path / "review.yaml"
    pack = create_review_pack(draft, pack_path)
    pack["reviews"][0].update(
        {
            "decision": "approved",
            "reviewer": "Reviewer A",
            "reviewed_at": "2027-01-02",
            "reviewed_content": "Reviewed synthetic case with clearer wording.",
            "confirmed_finding_codes": ["E_201"],
            "notes": "Narasi disetujui setelah koreksi redaksi.",
        }
    )
    pack["reviews"][1].update(
        {
            "decision": "rejected",
            "reviewer": "Reviewer A",
            "reviewed_at": "2027-01-02",
            "notes": "Case tidak dipakai.",
        }
    )
    write_yaml(pack_path, pack)
    return draft, pack_path


def test_review_pack_contains_source_lineage_and_pending_decisions(tmp_path):
    draft = make_draft(tmp_path)
    output = tmp_path / "review.yaml"

    pack = create_review_pack(draft, output)

    assert output.is_file()
    assert len(pack["source_draft_sha256"]) == 64
    assert pack["review_status"] == "pending"
    assert len(pack["reviews"]) == 2
    for review in pack["reviews"]:
        assert review["decision"] == "pending"
        assert review["reviewer"] is None
        assert review["source_content"].startswith("Derived synthetic")
        assert review["source_confirmed_finding_codes"] == ["E_201", "E_162"]


def test_apply_review_writes_only_approved_cases_with_full_audit(tmp_path):
    draft, reviews = completed_pack(tmp_path)
    output = tmp_path / "reviewed.yaml"

    manifest = apply_vignette_reviews(
        draft_path=draft,
        reviews_path=reviews,
        output_path=output,
        vignette_version="development-v1",
    )

    assert output.is_file()
    assert manifest["vignette_version"] == "development-v1"
    assert manifest["review_status"] == "approved"
    assert manifest["reviewers"] == ["Reviewer A"]
    assert manifest["frozen_for_evaluation"] is True
    assert len(manifest["vignettes"]) == 1
    item = manifest["vignettes"][0]
    assert item["reviewer"] == "Reviewer A"
    assert item["reviewed_at"] == "2027-01-02"
    assert item["content"] == "Reviewed synthetic case with clearer wording."
    assert item["confirmed_finding_codes"] == ["E_201"]
    assert item["content_revised"] is True
    assert item["confirmed_codes_revised"] is True
    assert len(item["original_content_sha256"]) == 64
    assert len(item["reviewed_content_sha256"]) == 64
    assert manifest["review"]["rejected_case_ids"] == ["train:00000001"]
    assert manifest["review"]["approved_case_count"] == 1


def test_apply_review_rejects_pending_or_missing_reviewer(tmp_path):
    draft = make_draft(tmp_path)
    reviews = tmp_path / "review.yaml"
    pack = create_review_pack(draft, reviews)
    with pytest.raises(ValueError, match="keputusan review final"):
        apply_vignette_reviews(
            draft_path=draft,
            reviews_path=reviews,
            output_path=tmp_path / "out.yaml",
            vignette_version="v1",
        )

    pack["reviews"][0]["decision"] = "approved"
    pack["reviews"][1]["decision"] = "rejected"
    write_yaml(reviews, pack)
    with pytest.raises(ValueError, match="Reviewer wajib"):
        apply_vignette_reviews(
            draft_path=draft,
            reviews_path=reviews,
            output_path=tmp_path / "out.yaml",
            vignette_version="v1",
        )


def test_reviewer_cannot_add_codes_outside_source_case(tmp_path):
    draft, reviews = completed_pack(tmp_path)
    pack = load_yaml(reviews)
    pack["reviews"][0]["confirmed_finding_codes"] = ["E_201", "E_999"]
    write_yaml(reviews, pack)

    with pytest.raises(ValueError, match="menambah kode di luar sumber"):
        apply_vignette_reviews(
            draft_path=draft,
            reviews_path=reviews,
            output_path=tmp_path / "out.yaml",
            vignette_version="v1",
        )


def test_review_pack_checksum_must_match_current_draft(tmp_path):
    draft, reviews = completed_pack(tmp_path)
    content = load_yaml(draft)
    content["selection"]["seed"] = 999
    write_yaml(draft, content)

    with pytest.raises(ValueError, match="checksum draft"):
        apply_vignette_reviews(
            draft_path=draft,
            reviews_path=reviews,
            output_path=tmp_path / "out.yaml",
            vignette_version="v1",
        )


def test_apply_review_requires_at_least_one_approved_case(tmp_path):
    draft = make_draft(tmp_path)
    reviews = tmp_path / "review.yaml"
    pack = create_review_pack(draft, reviews)
    for item in pack["reviews"]:
        item.update(
            {
                "decision": "rejected",
                "reviewer": "Reviewer A",
                "reviewed_at": "2027-01-02",
            }
        )
    write_yaml(reviews, pack)

    with pytest.raises(ValueError, match="Minimal satu vignette"):
        apply_vignette_reviews(
            draft_path=draft,
            reviews_path=reviews,
            output_path=tmp_path / "out.yaml",
            vignette_version="v1",
        )
