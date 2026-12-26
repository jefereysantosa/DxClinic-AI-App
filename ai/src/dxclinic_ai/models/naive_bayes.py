import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy import sparse
from sklearn.naive_bayes import MultinomialNB

from dxclinic_ai.data.source import file_digest


def create_naive_bayes(parameters: dict[str, Any]) -> MultinomialNB:
    return MultinomialNB(
        alpha=parameters["alpha"],
        fit_prior=parameters["fit_prior"],
    )


def validate_training_inputs(features: sparse.csr_matrix, labels: np.ndarray) -> None:
    if not sparse.issparse(features) or features.shape[0] != len(labels):
        raise ValueError("Features and labels have incompatible shapes")
    if features.shape[0] == 0 or features.shape[1] == 0:
        raise ValueError("Training data cannot be empty")
    if not np.isfinite(features.data).all() or (features.data < 0).any():
        raise ValueError("MultinomialNB requires finite nonnegative features")
    if labels.ndim != 1 or not np.issubdtype(labels.dtype, np.integer):
        raise ValueError("Labels must be a 1D integer array")


def fit_naive_bayes(
    features: sparse.csr_matrix,
    labels: np.ndarray,
    parameters: dict[str, Any],
) -> MultinomialNB:
    validate_training_inputs(features, labels)
    model = create_naive_bayes(parameters)
    model.fit(features, labels)
    return model


def make_model_bundle(
    model: MultinomialNB,
    schema: dict[str, Any],
    training_config_sha256: str,
    training_role: str,
) -> dict[str, Any]:
    return {
        "artifact_type": "dxclinic.multinomial_naive_bayes",
        "artifact_version": 1,
        "training_role": training_role,
        "training_config_sha256": training_config_sha256,
        "model": model,
        "feature_names": schema["feature_names"],
        "labels": schema["labels"],
        "feature_schema_sha256": schema["sha256"],
        "age_scale": schema["age_scale"],
        "sex_categories": schema["sex_categories"],
    }


def save_model_bundle(path: Path, bundle: dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(bundle, temporary)
    os.replace(temporary, path)
    return file_digest(path)


def load_model_bundle(path: Path) -> dict[str, Any]:
    bundle = joblib.load(path)
    if bundle.get("artifact_type") != "dxclinic.multinomial_naive_bayes":
        raise ValueError(f"Unexpected model artifact: {path}")
    return bundle
