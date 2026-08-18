"""
topsis.py — TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution).

Implements the TOPSIS cross-check for validation of the MCDM weighted-sum results.

Steps:
  1. Vector normalization: r_ij = x_ij / sqrt(Σ_k x_kj²)
  2. Weighted normalized matrix: v_ij = w_j × r_ij
  3. Positive Ideal Solution (PIS, A+): best value per criterion
  4. Negative Ideal Solution (NIS, A-): worst value per criterion
  5. Separation measures: S_i+ and S_i- (Euclidean distance)
  6. Relative closeness: C_i = S_i- / (S_i+ + S_i-)
  Higher C_i → route is closer to ideal, further from worst.

Reference: Hwang, C.L.; Yoon, K. (1981). Multiple Attribute Decision Making. Springer.
"""

import numpy as np
from typing import Dict, List, Any


def compute_topsis(
    raw_values: Dict[str, Dict[str, float]],
    weights: Dict[str, float],
    criterion_types: Dict[str, str]
) -> Dict[str, Any]:
    """
    Compute TOPSIS rankings.

    Args:
        raw_values: {criterion_id: {route_name: raw_value}}
        weights: {criterion_id: weight}
        criterion_types: {criterion_id: 'cost' or 'benefit'}

    Returns:
        dict with:
            - scores (dict): {route_name: C_i (relative closeness)}
            - ranking (list): routes ranked by C_i descending
            - winner (str): top route
            - separation_positive (dict): S_i+ per route
            - separation_negative (dict): S_i- per route
            - pis (dict): Positive Ideal Solution per criterion
            - nis (dict): Negative Ideal Solution per criterion
    """
    criteria = list(weights.keys())
    # Filter to criteria that exist in raw_values
    criteria = [c for c in criteria if c in raw_values]

    routes = list(list(raw_values.values())[0].keys())
    n_criteria = len(criteria)
    n_routes = len(routes)

    # Build raw decision matrix X (n_routes × n_criteria)
    X = np.zeros((n_routes, n_criteria))
    for j, cid in enumerate(criteria):
        for i, route in enumerate(routes):
            X[i, j] = raw_values[cid][route]

    # --- Step 1: Vector normalization ---
    col_norms = np.sqrt((X ** 2).sum(axis=0))
    col_norms[col_norms == 0] = 1e-10  # avoid division by zero
    R = X / col_norms  # r_ij

    # --- Step 2: Weighted normalized matrix ---
    w_vector = np.array([weights[cid] for cid in criteria])
    V = R * w_vector  # v_ij = w_j * r_ij

    # --- Step 3 & 4: PIS (A+) and NIS (A-) ---
    pis = {}
    nis = {}
    A_plus = np.zeros(n_criteria)
    A_minus = np.zeros(n_criteria)

    for j, cid in enumerate(criteria):
        ctype = criterion_types.get(cid, "benefit")
        col = V[:, j]
        if ctype == "benefit":
            A_plus[j] = col.max()   # best = highest
            A_minus[j] = col.min()  # worst = lowest
        else:  # cost
            A_plus[j] = col.min()   # best = lowest
            A_minus[j] = col.max()  # worst = highest
        pis[cid] = float(A_plus[j])
        nis[cid] = float(A_minus[j])

    # --- Step 5: Separation measures ---
    S_plus = np.sqrt(((V - A_plus) ** 2).sum(axis=1))
    S_minus = np.sqrt(((V - A_minus) ** 2).sum(axis=1))

    # --- Step 6: Relative closeness ---
    denom = S_plus + S_minus
    denom[denom == 0] = 1e-10
    C = S_minus / denom

    # Assemble results
    scores = {route: round(float(C[i]), 6) for i, route in enumerate(routes)}
    sep_pos = {route: round(float(S_plus[i]), 6) for i, route in enumerate(routes)}
    sep_neg = {route: round(float(S_minus[i]), 6) for i, route in enumerate(routes)}

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    ranking = [
        {"rank": i + 1, "route": route, "closeness_score": score}
        for i, (route, score) in enumerate(ranked)
    ]
    winner = ranked[0][0]

    return {
        "scores": scores,
        "ranking": ranking,
        "winner": winner,
        "separation_positive": sep_pos,
        "separation_negative": sep_neg,
        "pis": pis,
        "nis": nis
    }
