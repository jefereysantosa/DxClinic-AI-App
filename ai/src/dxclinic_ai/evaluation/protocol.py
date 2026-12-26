import math
from pathlib import Path
from typing import Any

from dxclinic_ai.data.config import load_yaml


class ProtocolNotReadyError(RuntimeError):
    pass


def _nested_value(data: dict[str, Any], dotted_path: str) -> Any:
    value: Any = data
    for part in dotted_path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{name} must be numeric")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _unit_interval(value: Any, name: str) -> float:
    number = _number(value, name)
    if not 0 <= number <= 1:
        raise ValueError(f"{name} must be between 0 and 1")
    return number


def _validate_parameters(protocol: dict[str, Any]) -> None:
    conformal = protocol["conformal"]
    alpha = _unit_interval(conformal["alpha"], "conformal.alpha")
    if alpha == 0 or alpha == 1:
        raise ValueError("conformal.alpha must be strictly between 0 and 1")
    target_coverage = _unit_interval(conformal["target_coverage"], "conformal.target_coverage")
    if not math.isclose(target_coverage, 1 - alpha):
        raise ValueError("conformal.target_coverage must equal 1 - alpha")

    active = protocol["active_learning"]
    information_gain_weight = _number(
        active["information_gain_weight"], "active_learning.information_gain_weight"
    )
    if information_gain_weight <= 0:
        raise ValueError("active_learning.information_gain_weight must be positive")
    for name in ("disagreement_weight", "red_flag_weight"):
        if _number(active[name], f"active_learning.{name}") < 0:
            raise ValueError(f"active_learning.{name} cannot be negative")
    if _number(active["epsilon"], "active_learning.epsilon") <= 0:
        raise ValueError("active_learning.epsilon must be positive")
    normalization = active["normalization"]
    if normalization["method"] != "min_max_per_case":
        raise ValueError("Active-learning normalization must be min_max_per_case")
    _unit_interval(
        normalization["zero_range_value"],
        "active_learning.normalization.zero_range_value",
    )

    thresholds = protocol["safety_thresholds"]
    for name in (
        "red_flag_sensitivity_min",
        "missed_emergency_rate_max",
        "calibration_error_max",
        "selective_risk_max",
    ):
        _unit_interval(thresholds[name], f"safety_thresholds.{name}")
    if thresholds["calibration_error_metric"] != "expected_calibration_error":
        raise ValueError("Calibration error metric must be expected_calibration_error")
    if thresholds["selective_risk_metric"] != "top_1_error":
        raise ValueError("Selective risk metric must be top_1_error")
    bin_count = thresholds["calibration_bin_count"]
    if isinstance(bin_count, bool) or not isinstance(bin_count, int) or bin_count < 2:
        raise ValueError("safety_thresholds.calibration_bin_count must be an integer >= 2")

    readiness = protocol["release_readiness"]
    for name, value in readiness.items():
        if not isinstance(value, bool):
            raise ValueError(f"release_readiness.{name} must be boolean")


def validate_development_protocol(protocol: dict[str, Any]) -> None:
    if protocol.get("status") != "development_ready_test_locked":
        raise ValueError("Protocol must explicitly declare its development/test status")
    if protocol["model_selection"]["calibration_for_model_selection"]:
        raise ValueError("Calibration cannot be used for model selection")
    if protocol["model_selection"]["test_for_training_or_tuning"]:
        raise ValueError("Test cannot be used for training or tuning")
    if protocol["statistics"]["bootstrap_unit"] != "case":
        raise ValueError("Bootstrap must run at case level")
    if protocol["statistics"]["confidence_level"] != 0.95:
        raise ValueError("Confidence level must be fixed at 0.95")
    _validate_parameters(protocol)


def pending_test_requirements(protocol: dict[str, Any]) -> list[str]:
    pending = []
    for path in protocol["test_evaluation"]["required_before_unlock"]:
        value = _nested_value(protocol, path)
        if value is None or value is False:
            pending.append(path)
    if not protocol["test_evaluation"]["unlock"]:
        pending.append("test_evaluation.unlock")
    return pending


def assert_final_evaluation_ready(protocol_path: Path) -> None:
    protocol = load_yaml(protocol_path)
    validate_development_protocol(protocol)
    pending = pending_test_requirements(protocol)
    if pending:
        raise ProtocolNotReadyError(
            "Final test evaluation is locked. Complete: " + ", ".join(pending)
        )


def validate_experiment_alignment(experiment: dict[str, Any], protocol: dict[str, Any]) -> None:
    if experiment["status"] != protocol["status"]:
        raise ValueError("Experiment and protocol statuses must match")
    path_pairs = [
        ("active_learning.information_gain_weight", "active_learning.information_gain_weight"),
        ("active_learning.disagreement_weight", "active_learning.disagreement_weight"),
        ("active_learning.red_flag_weight", "active_learning.red_flag_weight"),
        ("active_learning.epsilon", "active_learning.epsilon"),
        ("active_learning.normalization.method", "active_learning.normalization.method"),
        (
            "active_learning.normalization.zero_range_value",
            "active_learning.normalization.zero_range_value",
        ),
        ("uncertainty.alpha", "conformal.alpha"),
        ("uncertainty.target_coverage", "conformal.target_coverage"),
    ]
    path_pairs.extend(
        (f"safety_thresholds.{name}", f"safety_thresholds.{name}")
        for name in (
            "red_flag_sensitivity_min",
            "missed_emergency_rate_max",
            "calibration_error_max",
            "selective_risk_max",
        )
    )
    for experiment_path, protocol_path in path_pairs:
        experiment_value = _nested_value(experiment, experiment_path)
        protocol_value = _nested_value(protocol, protocol_path)
        if experiment_value != protocol_value:
            raise ValueError(f"Experiment value {experiment_path} does not match {protocol_path}")
