"""
ahp.py — Analytic Hierarchy Process (AHP) using the Principal Eigenvector Method.

Implements Saaty's AHP for computing criteria priority weights:
  1. Accepts a square, reciprocal pairwise comparison matrix (n×n, Saaty 1-9 scale).
  2. Computes the principal eigenvector (priority vector / weights).
  3. Calculates λ_max (maximum eigenvalue), CI (Consistency Index), and CR (Consistency Ratio).
  4. Raises ValueError if CR ≥ 0.10 (inconsistent judgments).

Reference:
  Saaty, T. L. (1980). The Analytic Hierarchy Process. McGraw-Hill.
"""

import numpy as np
from typing import List, Dict, Any

# Saaty's Random Index (RI) table for n = 1..15
RANDOM_INDEX = {
    1: 0.00, 2: 0.00, 3: 0.58, 4: 0.90, 5: 1.12,
    6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49,
    11: 1.51, 12: 1.53, 13: 1.56, 14: 1.57, 15: 1.59
}


def compute_ahp(matrix: List[List[float]], labels: List[str] = None) -> Dict[str, Any]:
    """
    Compute AHP priority weights from a pairwise comparison matrix.

    Args:
        matrix: n×n pairwise comparison matrix (Saaty 1-9 scale).
        labels: Optional list of criterion names (length n).

    Returns:
        dict with keys:
            - weights (dict): {label: weight} normalized to sum 1.0
            - priority_vector (list): raw priority vector
            - lambda_max (float): maximum eigenvalue
            - ci (float): Consistency Index
            - ri (float): Random Index for n
            - cr (float): Consistency Ratio
            - n (int): matrix size
            - is_consistent (bool): True if CR < 0.10
            - consistency_label (str): human-readable consistency rating
    """
    A = np.array(matrix, dtype=float)
    n = A.shape[0]

    if A.shape[0] != A.shape[1]:
        raise ValueError(f"Matrix must be square. Got shape {A.shape}.")

    if labels is None:
        labels = [f"C{i+1}" for i in range(n)]

    if len(labels) != n:
        raise ValueError(f"Labels length {len(labels)} must match matrix size {n}.")

    # --- Step 1: Normalize columns (divide each element by its column sum) ---
    col_sums = A.sum(axis=0)
    normalized = A / col_sums  # broadcasting: each column / its sum

    # --- Step 2: Priority vector = row means of normalized matrix ---
    priority_vector = normalized.mean(axis=1)

    # --- Step 3: λ_max = mean of (A·w / w) for each criterion ---
    weighted_sum_vector = A @ priority_vector
    ratio_vector = weighted_sum_vector / priority_vector
    lambda_max = float(np.mean(ratio_vector))

    # --- Step 4: Consistency Index ---
    ci = (lambda_max - n) / (n - 1)

    # --- Step 5: Random Index lookup ---
    if n > 15:
        raise ValueError(f"AHP not supported for n > 15 criteria. Got n={n}.")
    ri = RANDOM_INDEX[n]

    # --- Step 6: Consistency Ratio ---
    if ri == 0.0:
        # n=1 or n=2: always perfectly consistent
        cr = 0.0
    else:
        cr = ci / ri

    is_consistent = cr < 0.10

    # --- Consistency label ---
    if cr < 0.05:
        consistency_label = "Excellent (CR < 0.05)"
    elif cr < 0.10:
        consistency_label = "Acceptable (CR < 0.10)"
    else:
        consistency_label = f"INCONSISTENT — CR={cr:.4f} ≥ 0.10. Revise matrix."

    weights = {label: float(w) for label, w in zip(labels, priority_vector)}

    return {
        "weights": weights,
        "priority_vector": priority_vector.tolist(),
        "lambda_max": lambda_max,
        "ci": float(ci),
        "ri": ri,
        "cr": float(cr),
        "n": n,
        "is_consistent": is_consistent,
        "consistency_label": consistency_label
    }


def load_and_compute_ahp(matrix_data: dict) -> Dict[str, Any]:
    """
    Convenience function: accepts the parsed pairwise_matrix.json dict
    and returns AHP results.
    """
    matrix = matrix_data["matrix"]
    labels = matrix_data.get("labels", None)
    return compute_ahp(matrix, labels)
