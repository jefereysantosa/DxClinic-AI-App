from pathlib import Path

import pytest
import yaml

from dxclinic_ai.uncertainty.config import load_uncertainty_settings

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "ai/configs/models/uncertainty.yaml"
PROTOCOL_PATH = ROOT / "ai/configs/evaluation/protocol.yaml"


def test_current_uncertainty_config_uses_the_approved_protocol():
    settings = load_uncertainty_settings(CONFIG_PATH, PROTOCOL_PATH)

    assert settings.model_name == "uncertainty-v1"
    assert settings.alpha == 0.1
    assert settings.target_coverage == 0.9
    assert settings.nonconformity == "one_minus_true_probability"
    assert settings.quantile_method == "higher"
    assert settings.quantile_overflow == "error"
    assert settings.development_audit_fraction == 0.5
    assert settings.artifact_dir == "artifacts/models/uncertainty-v1"
    assert settings.manifest_path == "data/manifests/model-versions/uncertainty-v1.json"
    assert settings.calibration_partition == "calibration"
    assert settings.ood_enabled is True
    assert settings.ood_method == "hybrid_diagonal_mahalanobis"
    assert settings.ood_model_name == "ood-v1"
    assert settings.latent_components == 32
    assert settings.warning_quantile == 0.95
    assert settings.fit_case_limit == 200000
    assert settings.scale_floor == 0.001
    assert settings.stress_fixture_count == 100
    assert settings.ood_artifact_dir == "artifacts/models/ood-v1"
    assert settings.ood_manifest_path == "data/manifests/model-versions/ood-v1.json"
    assert settings.gate_artifact_dir == "artifacts/models/uncertainty-gate-v1"
    assert settings.gate_manifest_path == "data/manifests/model-versions/uncertainty-gate-v1.json"
    assert settings.evaluation_model_name == "uncertainty-evaluation-v1"
    assert settings.bootstrap_repetitions == 500
    assert settings.bootstrap_seed == 2026
    assert settings.evaluation_artifact_dir == "artifacts/models/uncertainty-evaluation-v1"
    assert (
        settings.evaluation_manifest_path
        == "data/manifests/model-versions/uncertainty-evaluation-v1.json"
    )
    assert settings.abstain_on_ood is True


def test_quantile_method_cannot_be_changed_from_higher(tmp_path):
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    config["conformal"]["quantile_method"] = "lower"
    path = tmp_path / "uncertainty.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    with pytest.raises(ValueError, match="higher"):
        load_uncertainty_settings(path, PROTOCOL_PATH)


def test_ood_abstention_cannot_be_disabled_when_ood_is_enabled(tmp_path):
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    config["abstention"]["on_ood"] = False
    path = tmp_path / "uncertainty.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    with pytest.raises(ValueError, match="cannot be disabled"):
        load_uncertainty_settings(path, PROTOCOL_PATH)
