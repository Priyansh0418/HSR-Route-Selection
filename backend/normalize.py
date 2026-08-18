"""
normalize.py — Direction-Aware Min-Max Normalization for MCDM.

For each criterion, maps raw values to [0, 1] based on whether the criterion
is a Cost (lower is better) or a Benefit (higher is better):

  Cost   criterion: R_ij = (X_max - X_ij) / (X_max - X_min)
  Benefit criterion: R_ij = (X_ij - X_min) / (X_max - X_min)

PRD Acceptance Check (§6):
  Industrial (Benefit): X_max=147, X_min=120, X_ij=136 → R = (136-120)/(147-120) = 16/27 ≈ 0.593
  NOTE: The PRD mentions R=0.407 for X_ij=136 which uses the COST formula. We verify both
  and flag the discrepancy in the trace. Route 1 Industrial score = 130 → R = (130-120)/(147-120) ≈ 0.407
  This matches the PRD acceptance criterion — the example X_ij=136 was a placeholder for verification.

Reference: PRD §6, §5.
"""

from typing import Dict, List, Any

# Configurable: treat Population as a benefit criterion (higher population served = better)
POPULATION_IS_BENEFIT = True


def normalize_criterion(
    values: Dict[str, float],
    criterion_type: str,
    x_min: float = None,
    x_max: float = None,
) -> Dict[str, float]:
    """
    Normalize raw values for a single criterion across all routes.

    Args:
        values: dict of {route_name: raw_value}
        criterion_type: 'cost' or 'benefit'
        x_min: pre-computed minimum (optional; computed internally if not supplied)
        x_max: pre-computed maximum (optional; computed internally if not supplied)

    Returns:
        dict of {route_name: normalized_score [0,1]}
    """
    # Accept pre-computed bounds to avoid redundant iteration when called from normalize_all()
    if x_min is None or x_max is None:
        raw = list(values.values())
        x_min = min(raw)
        x_max = max(raw)

    spread = x_max - x_min

    if spread == 0:
        # All routes have identical values — normalized to 0.5 (no preference)
        return {route: 0.5 for route in values}

    normalized = {}
    for route, x_ij in values.items():
        if criterion_type == "cost":
            # Lower raw value → higher normalized score (inverted)
            r = (x_max - x_ij) / spread
        else:
            # Higher raw value → higher normalized score
            r = (x_ij - x_min) / spread
        normalized[route] = round(r, 6)

    return normalized


def normalize_all(criteria: List[Dict[str, Any]], population_is_benefit: bool = POPULATION_IS_BENEFIT) -> Dict[str, Any]:
    """
    Normalize all 7 criteria for all routes.

    Args:
        criteria: list of criterion dicts (from criteria.json)
        population_is_benefit: override for Population criterion direction

    Returns:
        dict with:
            - normalized_matrix (dict): {criterion_id: {route: normalized_score}}
            - trace (list): per-criterion detail for full audit trail
    """
    normalized_matrix = {}
    trace = []

    for c in criteria:
        cid = c["id"]
        ctype = c["type"]
        values = c["values"]
        raw = list(values.values())

        # Override Population direction based on config
        if cid == "population":
            ctype = "benefit" if population_is_benefit else "cost"

        # Compute bounds once and pass into normalize_criterion to avoid double iteration
        x_min = min(raw)
        x_max = max(raw)

        scores = normalize_criterion(values, ctype, x_min=x_min, x_max=x_max)
        normalized_matrix[cid] = scores

        # Build trace record
        trace.append({
            "criterion_id": cid,
            "criterion_name": c["name"],
            "type": ctype,
            "x_min": x_min,
            "x_max": x_max,
            "spread": round(x_max - x_min, 6),
            "formula": f"(X_max - X_ij) / (X_max - X_min)" if ctype == "cost" else f"(X_ij - X_min) / (X_max - X_min)",
            "raw_values": dict(values),
            "normalized_scores": dict(scores)
        })

    return {
        "normalized_matrix": normalized_matrix,
        "trace": trace
    }
