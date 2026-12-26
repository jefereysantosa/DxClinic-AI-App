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
    )
