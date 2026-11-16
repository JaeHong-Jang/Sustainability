"""Agreement index and paired tests used in the manuscript."""
from __future__ import annotations

import numpy as np
from scipy.stats import binomtest, wilcoxon

# Differences smaller than this are counted as "same length" when reporting how
# many pairs are longer or shorter. The test itself ranks the raw differences.
TIE_TOLERANCE = 1e-9


def jaccard(a: set, b: set) -> float:
    """Share of the links flagged by at least one source that both sources flag."""
    union = a | b
    return len(a & b) / len(union) if union else float("nan")


def paired_detour_test(reference: np.ndarray, alternative: np.ndarray) -> dict:
    """Wilcoxon signed-rank test on detour ratios of the same O-D pairs.

    Pairs whose two detour ratios are identical (zero difference) are kept in
    the ranking (Pratt's method) instead of being dropped. The p-values in the
    manuscript were obtained with this setting.
    """
    difference = np.asarray(alternative, dtype=float) - np.asarray(reference, dtype=float)
    return {
        "n_pairs": int(len(difference)),
        "n_alternative_longer": int((difference > TIE_TOLERANCE).sum()),
        "n_alternative_shorter": int((difference < -TIE_TOLERANCE).sum()),
        "median_difference": float(np.median(difference)),
        "p_value": float(wilcoxon(difference, zero_method="pratt").pvalue),
    }


def exact_mcnemar(only_reference: int, only_alternative: int) -> float:
    """Exact McNemar test: two-sided binomial test on the discordant pairs."""
    return float(binomtest(only_alternative, only_reference + only_alternative).pvalue)
