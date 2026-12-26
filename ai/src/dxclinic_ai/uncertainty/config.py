from dataclasses import dataclass
from pathlib import Path

from dxclinic_ai.data.config import load_yaml
from dxclinic_ai.evaluation.protocol import validate_development_protocol


@dataclass(frozen=True)
class UncertaintySettings:
    model_name: str
    training_pipeline_version: int
    seed: int
    dataset_config: str
    baseline_model_manifest: str
    dual_pass_active_manifest: str
    alpha: float
    target_coverage: float
    nonconformity: str
    quantile_method: str
    calibration_partition: str
    allow_empty_prediction_set: bool
    abstain_on_empty_prediction_set: bool
    ood_enabled: bool
    ood_method: str | None
    abstain_on_ood: bool
    quantile_overflow: str
    development_audit_fraction: float
    artifact_dir: str
    manifest_path: str
    ood_model_name: str
    latent_components: int
    warning_quantile: float
    fit_case_limit: int
    stress_fixture_count: int
    ood_artifact_dir: str
    ood_manifest_path: str
    scale_floor: float
    gate_artifact_dir: str
    gate_manifest_path: str
    gate_model_name: str
    evaluation_model_name: str
    bootstrap_repetitions: int
    bootstrap_seed: int
    evaluation_artifact_dir: str
    evaluation_manifest_path: str


def load_uncertainty_settings(
    config_path: Path,
    protocol_path: Path,
) -> UncertaintySettings:
    config = load_yaml(config_path)
    protocol = load_yaml(protocol_path)
    validate_development_protocol(protocol)
    conformal = config["conformal"]
    if conformal["method"] != "split":
        raise ValueError("Only split conformal is supported")
    if conformal["nonconformity"] != "one_minus_true_probability":
        raise ValueError("Unsupported nonconformity score")
    if conformal["quantile_method"] != "higher":
        raise ValueError("Split conformal requires the higher quantile method")
    if conformal["calibration_partition"] != "calibration":
        raise ValueError("Calibration must use the official calibration partition")
    if not isinstance(conformal["allow_empty_prediction_set"], bool):
        raise ValueError("allow_empty_prediction_set must be boolean")
    for name in ("on_empty_prediction_set", "on_ood"):
        if not isinstance(config["abstention"][name], bool):
            raise ValueError(f"abstention.{name} must be boolean")
    if not isinstance(config["ood"]["enabled"], bool):
        raise ValueError("ood.enabled must be boolean")
    if config["ood"]["enabled"] and config["abstention"]["on_ood"] is False:
        raise ValueError("OOD abstention cannot be disabled while OOD detection is enabled")
    if conformal["quantile_overflow"] != "error":
        raise ValueError("Insufficient calibration ranks must raise an error")
    fraction = config["evaluation"]["development_audit_fraction"]
    if isinstance(fraction, bool) or not isinstance(fraction, int | float):
        raise ValueError("development_audit_fraction must be numeric")
    if not 0 < fraction < 1:
        raise ValueError("development_audit_fraction must be between 0 and 1")
    if config["ood"]["enabled"] and config["ood"]["method"] != "hybrid_diagonal_mahalanobis":
        raise ValueError("Unsupported OOD method")
    latent_components = config["ood"]["latent_components"]
    if isinstance(latent_components, bool) or not isinstance(latent_components, int):
        raise ValueError("ood.latent_components must be an integer")
    if latent_components < 1:
        raise ValueError("ood.latent_components must be positive")
    warning_quantile = config["ood"]["warning_quantile"]
    if not 0 < warning_quantile < 1:
        raise ValueError("ood.warning_quantile must be between 0 and 1")
    fit_case_limit = config["ood"]["fit_case_limit"]
    if isinstance(fit_case_limit, bool) or not isinstance(fit_case_limit, int):
        raise ValueError("ood.fit_case_limit must be an integer")
    if fit_case_limit < 1:
        raise ValueError("ood.fit_case_limit must be positive")
    scale_floor = config["ood"]["scale_floor"]
    if not 0 < scale_floor <= 1:
        raise ValueError("ood.scale_floor must be between 0 and 1")
    stress_fixture_count = config["evaluation"]["stress_fixture_count"]
    if isinstance(stress_fixture_count, bool) or not isinstance(stress_fixture_count, int):
        raise ValueError("evaluation.stress_fixture_count must be an integer")
    if stress_fixture_count < 1:
        raise ValueError("evaluation.stress_fixture_count must be positive")
    repetitions = config["evaluation"]["bootstrap_repetitions"]
    if isinstance(repetitions, bool) or not isinstance(repetitions, int):
        raise ValueError("evaluation.bootstrap_repetitions must be an integer")
    if repetitions < 1:
        raise ValueError("evaluation.bootstrap_repetitions must be positive")
    bootstrap_seed = config["evaluation"]["bootstrap_seed"]
    if isinstance(bootstrap_seed, bool) or not isinstance(bootstrap_seed, int):
        raise ValueError("evaluation.bootstrap_seed must be an integer")
    return UncertaintySettings(
        model_name=config["model_name"],
        training_pipeline_version=config["training_pipeline_version"],
        seed=config["seed"],
        dataset_config=config["dataset_config"],
        baseline_model_manifest=config["baseline_model_manifest"],
        dual_pass_active_manifest=config["dual_pass_active_manifest"],
        alpha=protocol["conformal"]["alpha"],
        target_coverage=protocol["conformal"]["target_coverage"],
        nonconformity=conformal["nonconformity"],
        quantile_method=conformal["quantile_method"],
        calibration_partition=conformal["calibration_partition"],
        allow_empty_prediction_set=conformal["allow_empty_prediction_set"],
        abstain_on_empty_prediction_set=config["abstention"]["on_empty_prediction_set"],
        ood_enabled=config["ood"]["enabled"],
        ood_method=config["ood"]["method"],
        abstain_on_ood=config["abstention"]["on_ood"],
        quantile_overflow=conformal["quantile_overflow"],
        development_audit_fraction=fraction,
        artifact_dir=config["training"]["artifact_dir"],
        manifest_path=config["training"]["manifest_path"],
        ood_model_name=config["ood"]["model_name"],
        latent_components=latent_components,
        warning_quantile=warning_quantile,
        fit_case_limit=fit_case_limit,
        stress_fixture_count=stress_fixture_count,
        ood_artifact_dir=config["training"]["ood_artifact_dir"],
        ood_manifest_path=config["training"]["ood_manifest_path"],
        scale_floor=scale_floor,
        gate_artifact_dir=config["training"]["gate_artifact_dir"],
        gate_manifest_path=config["training"]["gate_manifest_path"],
        gate_model_name=config["gate_model_name"],
        evaluation_model_name=config["evaluation_model_name"],
        bootstrap_repetitions=repetitions,
        bootstrap_seed=bootstrap_seed,
        evaluation_artifact_dir=config["training"]["evaluation_artifact_dir"],
        evaluation_manifest_path=config["training"]["evaluation_manifest_path"],
    )
