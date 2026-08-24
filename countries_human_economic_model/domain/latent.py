"""Lightweight optional latent-variable and state-space estimators."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PcaResult:
    loadings: tuple[float, ...]
    scores: tuple[float, ...]
    explained_variance_ratio: float
    iterations: int
    converged: bool


def _standardize_columns(*, matrix: Sequence[Sequence[float]]) -> list[list[float]]:
    if not matrix or not matrix[0]:
        raise ValueError("PCA matrix cannot be empty")
    width = len(matrix[0])
    if any(len(row) != width for row in matrix):
        raise ValueError("PCA matrix must be rectangular")
    columns = [[float(row[index]) for row in matrix] for index in range(width)]
    means = [sum(column) / len(column) for column in columns]
    deviations = [
        math.sqrt(sum((value - mean) ** 2 for value in column) / max(1, len(column) - 1))
        for column, mean in zip(columns, means, strict=True)
    ]
    return [
        [
            0.0 if deviations[index] == 0.0 else (float(value) - means[index]) / deviations[index]
            for index, value in enumerate(row)
        ]
        for row in matrix
    ]


def fit_first_principal_component(
    *, matrix: Sequence[Sequence[float]], maximum_iterations: int = 500, tolerance: float = 1e-10
) -> PcaResult:
    standardized = _standardize_columns(matrix=matrix)
    rows, columns = len(standardized), len(standardized[0])
    covariance = [
        [sum(row[i] * row[j] for row in standardized) / max(1, rows - 1) for j in range(columns)]
        for i in range(columns)
    ]
    vector = [1.0 / math.sqrt(columns)] * columns
    converged = False
    iterations = 0
    for iteration in range(1, maximum_iterations + 1):
        iterations = iteration
        multiplied = [
            sum(covariance[i][j] * vector[j] for j in range(columns)) for i in range(columns)
        ]
        norm = math.sqrt(sum(value * value for value in multiplied))
        if norm == 0.0:
            break
        candidate = [value / norm for value in multiplied]
        if math.sqrt(sum((a - b) ** 2 for a, b in zip(candidate, vector, strict=True))) < tolerance:
            vector = candidate
            converged = True
            break
        vector = candidate
    eigenvalue = sum(
        vector[i] * sum(covariance[i][j] * vector[j] for j in range(columns))
        for i in range(columns)
    )
    total_variance = sum(covariance[index][index] for index in range(columns))
    scores = tuple(
        sum(row[index] * vector[index] for index in range(columns)) for row in standardized
    )
    return PcaResult(
        loadings=tuple(vector),
        scores=scores,
        explained_variance_ratio=0.0 if total_variance == 0.0 else eigenvalue / total_variance,
        iterations=iterations,
        converged=converged,
    )


@dataclass(frozen=True, slots=True)
class LocalLevelResult:
    filtered_state: tuple[float, ...]
    state_variance: tuple[float, ...]
    innovations: tuple[float, ...]
    log_likelihood: float


def local_level_filter(
    *, observations: Sequence[float | None], process_variance: float, observation_variance: float
) -> LocalLevelResult:
    if process_variance <= 0.0 or observation_variance <= 0.0:
        raise ValueError("State-space variances must be positive")
    available = [float(item) for item in observations if item is not None]
    if not available:
        raise ValueError("At least one state-space observation is required")
    state = available[0]
    variance = observation_variance * 10.0
    states: list[float] = []
    variances: list[float] = []
    innovations: list[float] = []
    log_likelihood = 0.0
    for raw in observations:
        predicted_variance = variance + process_variance
        if raw is not None:
            innovation = float(raw) - state
            innovation_variance = predicted_variance + observation_variance
            gain = predicted_variance / innovation_variance
            state += gain * innovation
            variance = (1.0 - gain) * predicted_variance
            innovations.append(innovation)
            log_likelihood += -0.5 * (
                math.log(2.0 * math.pi * innovation_variance)
                + innovation * innovation / innovation_variance
            )
        else:
            variance = predicted_variance
            innovations.append(float("nan"))
        states.append(state)
        variances.append(variance)
    return LocalLevelResult(
        filtered_state=tuple(states),
        state_variance=tuple(variances),
        innovations=tuple(innovations),
        log_likelihood=log_likelihood,
    )
