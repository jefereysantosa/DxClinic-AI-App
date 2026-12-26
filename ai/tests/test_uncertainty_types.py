import pytest

from dxclinic_ai.uncertainty.types import (
    AbstentionReason,
    OODAssessment,
    PredictionSet,
    UncertaintyAssessment,
)


def test_prediction_set_serializes_labels_and_size():
    result = PredictionSet(labels=("A", "B"), alpha=0.1, threshold=0.25)

    assert result.size == 2
    assert result.to_dict() == {
        "labels": ["A", "B"],
        "size": 2,
        "alpha": 0.1,
        "threshold": 0.25,
    }


def test_prediction_set_rejects_invalid_values():
    with pytest.raises(ValueError, match="unique"):
        PredictionSet(labels=("A", "A"), alpha=0.1, threshold=0.25)
    with pytest.raises(ValueError, match="alpha"):
        PredictionSet(labels=("A",), alpha=0.0, threshold=0.25)
    with pytest.raises(ValueError, match="finite"):
        PredictionSet(labels=("A",), alpha=0.1, threshold=float("nan"))


def test_ood_assessment_serializes_status_and_validates_consistency():
    result = OODAssessment(score=0.7, threshold=0.5, is_out_of_distribution=True)

    assert result.status == "out_of_distribution"
    assert result.to_dict()["status"] == "out_of_distribution"
    with pytest.raises(ValueError, match="inconsistent"):
        OODAssessment(score=0.4, threshold=0.5, is_out_of_distribution=True)


def test_uncertainty_assessment_requires_a_reason_only_when_abstained():
    prediction_set = PredictionSet(labels=(), alpha=0.1, threshold=0.0)
    assessment = UncertaintyAssessment(
        prediction_set=prediction_set,
        ood=None,
        abstained=True,
        reason=AbstentionReason.EMPTY_PREDICTION_SET,
        model_version="naive-bayes-v1",
        calibration_version="conformal-v1",
    )

    assert assessment.to_dict()["reason"] == "empty_prediction_set"
    assert assessment.to_dict()["prediction_set"]["size"] == 0
    with pytest.raises(ValueError, match="requires a reason"):
        UncertaintyAssessment(
            prediction_set=prediction_set,
            ood=None,
            abstained=True,
            reason=None,
            model_version="naive-bayes-v1",
            calibration_version="conformal-v1",
        )
    with pytest.raises(ValueError, match="only valid when abstained"):
        UncertaintyAssessment(
            prediction_set=prediction_set,
            ood=None,
            abstained=False,
            reason=AbstentionReason.OUT_OF_DISTRIBUTION,
            model_version="naive-bayes-v1",
            calibration_version="conformal-v1",
        )


def test_uncertainty_assessment_requires_version_lineage():
    with pytest.raises(ValueError, match="versions"):
        UncertaintyAssessment(
            prediction_set=None,
            ood=None,
            abstained=False,
            reason=None,
            model_version="",
            calibration_version="conformal-v1",
        )
