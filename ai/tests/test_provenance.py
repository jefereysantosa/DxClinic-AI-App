import pytest

from dxclinic_ai.evaluation.provenance import ArtifactVersion, ExperimentProvenance


def artifact(kind, name=None):
    return ArtifactVersion(kind=kind, name=name or kind, version="v1", sha256="b" * 64)


def test_experiment_provenance_contains_all_artifact_versions():
    provenance = ExperimentProvenance(
        model=artifact("model"),
        prompt=artifact("prompt"),
        corpus=artifact("corpus"),
        calibration=artifact("calibration"),
    )

    result = provenance.to_dict()
    assert result["model"]["version"] == "v1"
    assert result["prompt"]["name"] == "prompt"
    assert result["corpus"]["kind"] == "corpus"
    assert result["calibration"]["kind"] == "calibration"


def test_artifact_version_rejects_invalid_checksum():
    with pytest.raises(ValueError, match="sha256"):
        ArtifactVersion(kind="model", name="model", version="v1", sha256="invalid")


def test_experiment_provenance_rejects_mismatched_artifact_kind():
    with pytest.raises(ValueError, match="kind=model"):
        ExperimentProvenance(
            model=artifact("prompt"),
            prompt=artifact("prompt"),
            corpus=artifact("corpus"),
        )
    with pytest.raises(ValueError, match="kind=calibration"):
        ExperimentProvenance(
            model=artifact("model"),
            prompt=artifact("prompt"),
            corpus=artifact("corpus"),
            calibration=artifact("model"),
        )
