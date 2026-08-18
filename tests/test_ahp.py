"""
test_ahp.py — Unit tests for the AHP module.
"""
import sys
import os
import math
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from ahp import compute_ahp, RANDOM_INDEX


# ── Fixtures ───────────────────────────────────────────────────────────────────

# A perfect 3×3 consistent matrix (all ratios equal → CR = 0.0)
PERFECT_3X3 = [
    [1,   2,   4],
    [0.5, 1,   2],
    [0.25, 0.5, 1]
]

# The 7×7 matrix from pairwise_matrix.json
MATRIX_7X7 = [
    [1,     2,     0.333, 0.5,   0.333, 2,     0.25 ],
    [0.5,   1,     0.25,  0.333, 0.25,  1,     0.2  ],
    [3,     4,     1,     2,     1,     3,     0.5  ],
    [2,     3,     0.5,   1,     0.5,   2,     0.333],
    [3,     4,     1,     2,     1,     4,     0.5  ],
    [0.5,   1,     0.333, 0.5,   0.25,  1,     0.2  ],
    [4,     5,     2,     3,     2,     5,     1    ]
]

LABELS_7 = ["Forest", "Water", "Accessibility", "Population", "Intermodal", "Sensitive", "Industrial"]


# ── Tests ──────────────────────────────────────────────────────────────────────

class TestAHPStructure:
    def test_returns_required_keys(self):
        result = compute_ahp(PERFECT_3X3, ["A", "B", "C"])
        for key in ["weights", "priority_vector", "lambda_max", "ci", "ri", "cr", "n", "is_consistent"]:
            assert key in result, f"Missing key: {key}"

    def test_weights_sum_to_one(self):
        result = compute_ahp(PERFECT_3X3, ["A", "B", "C"])
        total = sum(result["weights"].values())
        assert abs(total - 1.0) < 1e-6, f"Weights sum = {total}, expected 1.0"

    def test_priority_vector_length(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        assert len(result["priority_vector"]) == 7

    def test_n_value_correct(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        assert result["n"] == 7

    def test_non_square_raises(self):
        with pytest.raises(ValueError):
            compute_ahp([[1, 2], [0.5, 1], [0.25, 0.5]])

    def test_mismatched_labels_raises(self):
        with pytest.raises(ValueError):
            compute_ahp(PERFECT_3X3, ["A", "B"])  # 3x3 matrix but only 2 labels


class TestAHPConsistency:
    def test_7x7_matrix_cr_below_010(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        assert result["cr"] < 0.10, f"CR = {result['cr']:.4f} should be < 0.10"

    def test_7x7_is_consistent_flag(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        assert result["is_consistent"] is True

    def test_perfect_matrix_ci_near_zero(self):
        result = compute_ahp(PERFECT_3X3, ["A", "B", "C"])
        assert abs(result["ci"]) < 0.01, f"CI = {result['ci']:.6f} for perfect matrix"

    def test_ri_for_7_criteria(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        assert result["ri"] == 1.32

    def test_lambda_max_close_to_n_for_consistent(self):
        """For a perfectly consistent matrix, λ_max should be ≈ n."""
        result = compute_ahp(PERFECT_3X3, ["A", "B", "C"])
        assert abs(result["lambda_max"] - 3.0) < 0.05, \
            f"λ_max = {result['lambda_max']:.4f}, expected ≈ 3.0 for perfect 3x3"


class TestAHPWeights:
    def test_all_weights_positive(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        for label, w in result["weights"].items():
            assert w > 0, f"Weight for {label} = {w}, should be positive"

    def test_industrial_highest_weight(self):
        """Industrial should have the highest weight given the matrix design."""
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        weights = result["weights"]
        max_label = max(weights, key=weights.get)
        assert max_label == "Industrial", \
            f"Expected 'Industrial' to have highest weight, got '{max_label}'"

    def test_weights_between_0_and_1(self):
        result = compute_ahp(MATRIX_7X7, LABELS_7)
        for label, w in result["weights"].items():
            assert 0.0 < w < 1.0, f"Weight {label}={w} out of (0,1) range"
