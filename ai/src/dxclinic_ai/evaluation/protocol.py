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


def pending_test_requirements(protocol: dict[str, Any]) -> list[str]:
    pending = [
        path
        for path in protocol["test_evaluation"]["required_before_unlock"]
        if _nested_value(protocol, path) is None
    ]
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
