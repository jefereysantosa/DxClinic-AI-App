import numpy as np
import pytest
from scipy import sparse

from dxclinic_ai.uncertainty.ood import fit_ood_detector, load_ood, save_ood


def make_detector():
    rng = np.random.default_rng(42)
    train = sparse.csr_matrix(rng.normal(0, 0.03, (200, 12)) + 1)
    calibration = sparse.csr_matrix(rng.normal(0, 0.03, (100, 12)) + 1)
    return fit_ood_detector(
        train,
        calibration,
        "model-v1",
        "calibration-v1",
        latent_components=2,
        warning_quantile=0.9,
        seed=2026,
    )


def test_threshold_uses_the_calibration_quantile():
    rng = np.random.default_rng(42)
    train = sparse.csr_matrix(rng.normal(0, 0.03, (200, 12)) + 1)
    calibration = sparse.csr_matrix(rng.normal(0, 0.03, (100, 12)) + 1)
    detector = fit_ood_detector(train, calibration, "model-v1", "calibration-v1", 2, 0.9, 2026)

    scores = detector.score_samples(calibration)
    expected = np.quantile(scores, 0.9, method="higher")

    assert detector.threshold == pytest.approx(expected)
    assert detector.metadata()["latent_components"] == 2
    assert detector.metadata()["model_version"] == "model-v1"


def test_extreme_case_is_flagged_as_out_of_distribution():
    detector = make_detector()

    assessment = detector.assess(np.full((1, 12), 10000.0))[0]

    assert assessment.is_out_of_distribution is True
    assert assessment.score >= assessment.threshold
    assert assessment.to_dict()["status"] == "out_of_distribution"


def test_evaluation_reports_warning_rate_and_score_statistics():
    rng = np.random.default_rng(42)
    train = sparse.csr_matrix(rng.normal(0, 0.03, (200, 12)) + 1)
    calibration = sparse.csr_matrix(rng.normal(0, 0.03, (100, 12)) + 1)
    detector = fit_ood_detector(train, calibration, "model-v1", "calibration-v1", 2, 0.9, 2026)

    metrics = detector.evaluate(calibration)
    scores = detector.score_samples(calibration)

    assert metrics["case_count"] == 100
    assert metrics["warning_rate"] == np.mean(scores >= detector.threshold)
    assert metrics["mean_score"] == np.mean(scores)
    assert metrics["max_score"] == np.max(scores)


def test_serialization_roundtrip_preserves_scores_and_metadata(tmp_path):
    detector = make_detector()
    path = tmp_path / "ood.joblib"

    save_ood(path, detector)
    loaded = load_ood(path)
    features = np.ones((3, 12))

    assert loaded.threshold == detector.threshold
    assert loaded.metadata() == detector.metadata()
    assert np.allclose(loaded.score_samples(features), detector.score_samples(features))


def test_invalid_shape_and_quantile_are_rejected():
    one_row = sparse.csr_matrix(np.ones((1, 4)))
    calibration = sparse.csr_matrix(np.ones((2, 4)))
    with pytest.raises(ValueError, match="Not enough"):
        fit_ood_detector(one_row, calibration, "model", "calibration", 2, 0.9, 2026)
    with pytest.raises(ValueError, match="between 0 and 1"):
        fit_ood_detector(calibration, calibration, "model", "calibration", 2, 1.1, 2026)


def test_age_outside_training_range_is_flagged():
    train = np.column_stack([np.linspace(0, 1, 50), np.ones((50, 3))])
    calibration = np.column_stack([np.linspace(0.1, 0.9, 20), np.ones((20, 3))])
    detector = fit_ood_detector(
        train,
        calibration,
        "model-v1",
        "calibration-v1",
        latent_components=2,
        warning_quantile=0.9,
        seed=2026,
        age_index=0,
    )

    assessment = detector.assess(np.array([[1.2, 1.0, 1.0, 1.0]]))[0]

    assert assessment.is_out_of_distribution is True
    assert assessment.score >= assessment.threshold
    assert detector.metadata()["age_range_guard"]["max"] == 1.0
