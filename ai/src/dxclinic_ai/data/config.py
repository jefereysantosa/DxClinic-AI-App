import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


class DataConfig:
    def __init__(self, config_path: Path, root: Path) -> None:
        self.config_path = config_path.resolve()
        self.root = root.resolve()
        with self.config_path.open(encoding="utf-8") as handle:
            self.data: dict[str, Any] = yaml.safe_load(handle)
        if not isinstance(self.data, dict):
            raise ValueError(f"Invalid dataset config: {self.config_path}")

    def resolve(self, relative_path: str) -> Path:
        path = Path(relative_path)
        resolved = path.resolve() if path.is_absolute() else (self.root / path).resolve()
        if not resolved.is_relative_to(self.root):
            raise ValueError(f"Path escapes project root: {relative_path}")
        return resolved

    @property
    def raw_dir(self) -> Path:
        return self.resolve(self.data["storage"]["raw_dir"])

    @property
    def processed_dir(self) -> Path:
        return self.resolve(self.data["storage"]["processed_dir"])

    @property
    def inventory_path(self) -> Path:
        return self.resolve(self.data["storage"]["inventory_manifest"])

    @property
    def split_manifest_path(self) -> Path:
        return self.resolve(self.data["storage"]["split_manifest"])

    @property
    def protocol_path(self) -> Path:
        return self.resolve(self.data["evaluation_protocol"])

    @property
    def files(self) -> list[dict[str, Any]]:
        return self.data["files"]

    def raw_file(self, name: str) -> Path:
        return self.raw_dir / name

    def source_fingerprint(self) -> str:
        relevant = {
            "dataset": self.data["dataset"],
            "language": self.data["language"],
            "source": self.data["source"],
            "preprocessing": self.data["preprocessing"],
        }
        serialized = json.dumps(relevant, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def validate(self) -> None:
        if self.data["dataset"] != "DDXPlus":
            raise ValueError("Dataset config must describe DDXPlus")
        if self.data["pathology_count"] != 49 or self.data["evidence_count"] != 223:
            raise ValueError("Unexpected DDXPlus scope")
        if len(self.files) != 5 or len({item["name"] for item in self.files}) != 5:
            raise ValueError("Expected five unique source files")
        partitions = self.data["split"]["partitions"]
        if set(partitions) != {"train", "calibration", "test"}:
            raise ValueError("Expected train, calibration, and test partitions")
        rules = self.data["rules"]
        if rules["calibration_for_model_selection"] or rules["test_for_training_or_tuning"]:
            raise ValueError("Calibration/test isolation rules must remain disabled")


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = yaml.safe_load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a YAML object: {path}")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    temporary.replace(path)


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.safe_dump(value, handle, sort_keys=False, allow_unicode=True)
    temporary.replace(path)
