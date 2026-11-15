import numpy as np
import pandas as pd

from evaluate import evaluate_by_source, threshold_for_fpr


def test_threshold_blocks_at_most_max_fpr_of_benign():
    y = np.array([0] * 100 + [1] * 20)
    scores = np.concatenate([np.linspace(0, 0.99, 100), np.ones(20)])

    threshold = threshold_for_fpr(y, scores, max_fpr=0.02)

    assert (scores[y == 0] > threshold).sum() == 2


def test_threshold_is_the_lowest_that_keeps_the_limit():
    y = np.zeros(100, dtype=int)
    scores = np.linspace(0, 0.99, 100)

    threshold = threshold_for_fpr(y, scores, max_fpr=0.02)

    # Én benign til over terskelen ville gitt 3 % falske positive.
    assert (scores >= threshold).sum() == 3


def test_threshold_ignores_attack_scores():
    y = np.array([0, 0, 0, 0, 1, 1])
    low_attacks = threshold_for_fpr(y, np.array([0.1, 0.2, 0.3, 0.4, 0.0, 0.0]), max_fpr=0.25)
    high_attacks = threshold_for_fpr(y, np.array([0.1, 0.2, 0.3, 0.4, 1.0, 1.0]), max_fpr=0.25)

    assert low_attacks == high_attacks == 0.3


def test_threshold_blocks_no_benign_when_limit_rounds_to_zero():
    y = np.zeros(10, dtype=int)
    scores = np.linspace(0.1, 1.0, 10)

    threshold = threshold_for_fpr(y, scores, max_fpr=0.05)

    assert (scores > threshold).sum() == 0


def test_evaluate_reports_recall_and_fpr_per_source():
    df = pd.DataFrame({
        "source": ["a"] * 4 + ["b"] * 4,
        "label": [1, 1, 0, 0, 1, 1, 0, 0],
    })
    scores = [0.9, 0.1, 0.9, 0.1, 0.9, 0.9, 0.1, 0.1]

    result = evaluate_by_source(df, scores, threshold=0.5)

    assert result.loc["a", "recall"] == 0.5
    assert result.loc["a", "fpr"] == 0.5
    assert result.loc["b", "recall"] == 1.0
    assert result.loc["b", "fpr"] == 0.0
    assert result.loc["b", "roc_auc"] == 1.0


def test_evaluate_gives_nan_for_measures_a_one_class_source_cannot_have():
    df = pd.DataFrame({"source": ["bare_angrep"] * 2 + ["bare_vanlige"] * 2, "label": [1, 1, 0, 0]})

    result = evaluate_by_source(df, [0.9, 0.1, 0.9, 0.1], threshold=0.5)

    assert result.loc["bare_angrep", "recall"] == 0.5
    assert np.isnan(result.loc["bare_angrep", "fpr"])
    assert np.isnan(result.loc["bare_angrep", "roc_auc"])
    assert result.loc["bare_vanlige", "fpr"] == 0.5
    assert np.isnan(result.loc["bare_vanlige", "recall"])
    assert np.isnan(result.loc["bare_vanlige", "precision"])
