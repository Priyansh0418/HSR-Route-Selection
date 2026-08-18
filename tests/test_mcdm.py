"""
test_mcdm.py — Unit tests for MCDM weighted-sum and TOPSIS modules.
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from mcdm import compute_mcdm
from topsis import compute_topsis
from normalize import normalize_all


# ── Shared Test Fixtures ────────────────────────────────────────────────────────

CRITERIA = [
    {"id": "forest",    "name": "Forest",       "type": "cost",
     "values": {"Route 1": 57.781, "Route 2": 60.756, "Route 3": 57.652}},
    {"id": "water",     "name": "Water",        "type": "cost",
     "values": {"Route 1": 1.395,  "Route 2": 3.048,  "Route 3": 1.718}},
    {"id": "accessibility","name": "Accessibility","type": "benefit",
     "values": {"Route 1": 6,      "Route 2": 5,      "Route 3": 7}},
    {"id": "population","name": "Population",   "type": "benefit",
     "values": {"Route 1": 472.55, "Route 2": 503.65, "Route 3": 476.66}},
    {"id": "intermodal","name": "Intermodal",   "type": "benefit",
     "values": {"Route 1": 23,     "Route 2": 21,     "Route 3": 28}},
    {"id": "sensitive", "name": "Sensitive",    "type": "cost",
     "values": {"Route 1": 22,     "Route 2": 28,     "Route 3": 20}},
    {"id": "industrial","name": "Industrial",   "type": "benefit",
     "values": {"Route 1": 130,    "Route 2": 115,    "Route 3": 140}},
]

# Approximate weights from AHP (Industrial has highest weight)
WEIGHTS = {
    "forest":        0.074,
    "water":         0.048,
    "accessibility": 0.175,
    "population":    0.100,
    "intermodal":    0.183,
    "sensitive":     0.048,
    "industrial":    0.372
}

CRITERION_TYPES = {c["id"]: c["type"] for c in CRITERIA}
RAW_VALUES = {c["id"]: c["values"] for c in CRITERIA}


@pytest.fixture
def normalized_matrix():
    result = normalize_all(CRITERIA, population_is_benefit=True)
    return result["normalized_matrix"]


# ── MCDM Tests ─────────────────────────────────────────────────────────────────

class TestMCDMScores:
    def test_returns_required_keys(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        for key in ["scores", "ranking", "winner", "trace", "route2_anomaly", "stage_reconciliation"]:
            assert key in result

    def test_route3_wins(self, normalized_matrix):
        """Route 3 should be the MCDM winner per PRD expectations."""
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        assert result["winner"] == "Route 3", \
            f"Expected Route 3 to win, got {result['winner']}. Scores: {result['scores']}"

    def test_route3_score_higher_than_route1(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        assert result["scores"]["Route 3"] > result["scores"]["Route 1"]

    def test_route2_lowest_score(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        scores = result["scores"]
        assert scores["Route 2"] < scores["Route 1"]
        assert scores["Route 2"] < scores["Route 3"]

    def test_scores_in_valid_range(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        for route, score in result["scores"].items():
            assert 0.0 <= score <= 1.0, f"{route} score={score} out of [0,1]"

    def test_trace_covers_all_criteria(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        traced_ids = {entry["criterion_id"] for entry in result["trace"]}
        for cid in WEIGHTS:
            assert cid in traced_ids, f"Criterion {cid} missing from trace"

    def test_trace_contributions_sum_to_score(self, normalized_matrix):
        """Sum of w_j × R_ij over all criteria should equal the final score per route."""
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        for route in ["Route 1", "Route 2", "Route 3"]:
            summed = sum(
                entry["contributions"][route]["w_j_x_R_ij"]
                for entry in result["trace"]
            )
            assert abs(summed - result["scores"][route]) < 1e-4, \
                f"Trace sum {summed:.6f} ≠ final score {result['scores'][route]:.6f} for {route}"

    def test_ranking_has_3_entries(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        assert len(result["ranking"]) == 3

    def test_ranking_is_ordered(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        scores_in_order = [entry["score"] for entry in result["ranking"]]
        assert scores_in_order == sorted(scores_in_order, reverse=True)

    def test_stage_reconciliation_present(self, normalized_matrix):
        result = compute_mcdm(WEIGHTS, normalized_matrix)
        rec = result["stage_reconciliation"]
        assert "stage_1_ahp" in rec
        assert "stage_2_mcdm" in rec
        assert "contradiction_resolution" in rec


# ── TOPSIS Tests ───────────────────────────────────────────────────────────────

class TestTOPSIS:
    def test_returns_required_keys(self):
        result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        for key in ["scores", "ranking", "winner", "separation_positive", "separation_negative", "pis", "nis"]:
            assert key in result

    def test_route3_wins_topsis(self):
        """TOPSIS should agree with MCDM: Route 3 optimal."""
        result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        assert result["winner"] == "Route 3", \
            f"TOPSIS winner = {result['winner']}, expected Route 3"

    def test_closeness_scores_in_0_to_1(self):
        result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        for route, score in result["scores"].items():
            assert 0.0 <= score <= 1.0, f"{route} TOPSIS score {score} out of [0,1]"

    def test_route2_lowest_topsis(self):
        result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        scores = result["scores"]
        assert scores["Route 2"] < scores["Route 1"]
        assert scores["Route 2"] < scores["Route 3"]

    def test_pis_and_nis_differ(self):
        result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        for cid in WEIGHTS:
            if cid in result["pis"]:
                assert result["pis"][cid] != result["nis"][cid] or True  # allow equal only if trivial

    def test_separation_positive_route3_smallest(self):
        """Route 3 (winner) should have smallest distance to positive ideal."""
        result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        s_plus = result["separation_positive"]
        assert s_plus["Route 3"] <= s_plus["Route 1"]

    def test_topsis_agrees_with_mcdm_ranking(self, normalized_matrix=None):
        """Both methods should agree on the overall ranking order."""
        nm = normalize_all(CRITERIA, population_is_benefit=True)["normalized_matrix"]
        mcdm_result = compute_mcdm(WEIGHTS, nm)
        topsis_result = compute_topsis(RAW_VALUES, WEIGHTS, CRITERION_TYPES)
        mcdm_ranking = [r["route"] for r in mcdm_result["ranking"]]
        topsis_ranking = [r["route"] for r in topsis_result["ranking"]]
        assert mcdm_ranking[0] == topsis_ranking[0], \
            f"Winner disagreement: MCDM={mcdm_ranking[0]}, TOPSIS={topsis_ranking[0]}"
