import re
from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class ArtifactVersion:
    kind: Literal["model", "prompt", "corpus", "calibration"]
    name: str
    version: str
    sha256: str

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.version.strip():
            raise ValueError("Nama dan versi artefak wajib diisi.")
        if re.fullmatch(r"[0-9a-f]{64}", self.sha256) is None:
            raise ValueError("sha256 harus berisi 64 karakter hex lowercase.")

    def to_dict(self) -> dict[str, str]:
        return {
            "kind": self.kind,
            "name": self.name,
            "version": self.version,
            "sha256": self.sha256,
        }


@dataclass(frozen=True)
class ExperimentProvenance:
    model: ArtifactVersion
    prompt: ArtifactVersion
    corpus: ArtifactVersion
    calibration: ArtifactVersion | None = None

    def __post_init__(self) -> None:
        if self.model.kind != "model":
            raise ValueError("model harus memiliki kind=model.")
        if self.prompt.kind != "prompt":
            raise ValueError("prompt harus memiliki kind=prompt.")
        if self.corpus.kind != "corpus":
            raise ValueError("corpus harus memiliki kind=corpus.")
        if self.calibration is not None and self.calibration.kind != "calibration":
            raise ValueError("calibration harus memiliki kind=calibration.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model.to_dict(),
            "prompt": self.prompt.to_dict(),
            "corpus": self.corpus.to_dict(),
            "calibration": self.calibration.to_dict() if self.calibration else None,
        }
