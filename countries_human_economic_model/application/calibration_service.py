"""Backtest metrics for risk concepts with defensible binary labels."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def _auc(*, labels: Sequence[int], scores: Sequence[float]) -> float | None:
    positives = [score for label, score in zip(labels, scores, strict=True) if label == 1]
    negatives = [score for label, score in zip(labels, scores, strict=True) if label == 0]
    if not positives or not negatives:
        return None
    wins = sum(
        1.0 if positive > negative else 0.5 if positive == negative else 0.0
        for positive in positives
        for negative in negatives
    )
    return wins / (len(positives) * len(negatives))


def classification_metrics(
    *, labels: Sequence[int], scores: Sequence[float], threshold: float
) -> dict[str, Any]:
    if len(labels) != len(scores) or not labels:
        raise ValueError("Labels and scores must be non-empty and equal length")
    if any(label not in {0, 1} for label in labels):
        raise ValueError("Backtest labels must be binary")
    probabilities = [min(1.0, max(0.0, score)) for score in scores]
    predictions = [int(score >= threshold) for score in probabilities]
    true_positive = sum(
        label == 1 and prediction == 1
        for label, prediction in zip(labels, predictions, strict=True)
    )
    false_positive = sum(
        label == 0 and prediction == 1
        for label, prediction in zip(labels, predictions, strict=True)
    )
    false_negative = sum(
        label == 1 and prediction == 0
        for label, prediction in zip(labels, predictions, strict=True)
    )
    true_negative = sum(
        label == 0 and prediction == 0
        for label, prediction in zip(labels, predictions, strict=True)
    )
    precision = (
        true_positive / (true_positive + false_positive) if true_positive + false_positive else None
    )
    recall = (
        true_positive / (true_positive + false_negative) if true_positive + false_negative else None
    )
    return {
        "precision": precision,
        "recall": recall,
        "roc_auc": _auc(labels=labels, scores=probabilities),
        "brier_score": sum(
            (score - label) ** 2 for score, label in zip(probabilities, labels, strict=True)
        )
        / len(labels),
        "false_positive_rate": false_positive / (false_positive + true_negative)
        if false_positive + true_negative
        else None,
        "calibration_status": "UNCALIBRATED_DIAGNOSTIC",
    }
