import numpy as np


def validate_probability_matrix(probabilities: np.ndarray) -> None:
    if probabilities.ndim != 2 or probabilities.shape[0] == 0:
        raise ValueError("Expected a nonempty 2D probability matrix")
    if probabilities.shape[1] == 0:
        raise ValueError("Probability matrix must contain at least one class")
    if not np.isfinite(probabilities).all() or (probabilities < 0).any():
        raise ValueError("Probabilities must be finite and nonnegative")
    row_sums = probabilities.sum(axis=1)
    if not np.allclose(row_sums, 1.0, atol=1e-6):
        raise ValueError("Each probability row must sum to one")


def validate_probability_inputs(y_true: np.ndarray, probabilities: np.ndarray) -> None:
    validate_probability_matrix(probabilities)
    if y_true.ndim != 1:
        raise ValueError("Expected 1D labels and a 2D probability matrix")
    if len(y_true) != len(probabilities):
        raise ValueError("Labels and probabilities must have the same row count")
    if not np.issubdtype(y_true.dtype, np.integer):
        raise ValueError("Labels must be integer class indices")
    if y_true.min() < 0 or y_true.max() >= probabilities.shape[1]:
        raise ValueError("Label index exceeds the probability matrix")
