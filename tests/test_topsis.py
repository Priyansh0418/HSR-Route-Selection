"""
test_topsis.py — Unit tests for the TOPSIS module.
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from topsis import compute_topsis


# ── Fixtures ───────────────────────────────────────────────────────────────────

# Minimal 3-route, 2-criterion dataset (one benefit, one cost)
SIMPLE_RAW = {
    "speed":  {"Route 1": 300.0, "Route 2": 200.0, "Route 3": 250.0},  # benefit
    "cost":   {"Route 1": 100.0, "Route 2": 80.0,  "Route 3": 120.0},  # cost
}
SIMPLE_WEIGHTS   = {"speed": 0.6,  "cost": 0.4}
SIMPLE_TYPES     = {"speed": "benefit", "cost": "cost"}

# The full 7-criterion HSR dataset (from criteria.json)
HSR_RAW = {
    "forest":       {"Route 1": 57.781,  "Route 2": 60.756,  "Route 3": 57.652},
    "water":        {"Route 1": 1.395,   "Route 2": 3.048,   "Route 3": 1.718},
    "accessibility":{"Route 1": 6,       "Route 2": 5,       "Route 3": 7},
    "population":   {"Route 1": 472.55,  "Route 2": 503.65,  "Route 3": 476.66},
    "intermodal":   {"Route 1": 23,      "Route 2": 21,      "Route 3": 28},
    "sensitive":    {"Route 1": 22,      "Route 2": 28,      "Route 3": 20},
    "industrial":   {"Route 1": 130,     "Route 2": 115,     "Route 3": 140},
}
HSR_WEIGHTS = {
    "forest": 0.0724, "water": 0.0481, "accessibility": 0.1435,
    "population": 0.0975, "intermodal": 0.1529, "sensitive": 0.0633,
    "industrial": 0.4223,
}
HSR_TYPES = {
    "forest": "cost",    "water": "cost",       "accessibility": "benefit",
    "population": "benefit", "intermodal": "benefit", "sensitive": "cost",
    "industrial": "benefit",
}


# ── Structure tests ────────────────────────────────────────────────────────────

class TestTOPSISStructure:
    def test_returns_required_keys(self):
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        for key in ["scores", "ranking", "winner", "separation_positive",
                    "separation_negative", "pis", "nis"]:
            assert key in result, f"Missing key: {key}"

    def test_scores_contain_all_routes(self):
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        assert set(result["scores"].keys()) == {"Route 1", "Route 2", "Route 3"}

    def test_ranking_has_correct_length(self):
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        assert len(result["ranking"]) == 3

    def test_ranking_has_rank_field(self):
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        ranks = [r["rank"] for r in result["ranking"]]
        assert sorted(ranks) == [1, 2, 3]

    def test_closeness_scores_in_0_1(self):
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        for route, score in result["scores"].items():
            assert 0.0 <= score <= 1.0, f"C_i={score} for {route} out of [0,1]"

    def test_winner_is_rank_1(self):
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        rank1 = next(r for r in result["ranking"] if r["rank"] == 1)
        assert result["winner"] == rank1["route"]


# ── Correctness tests ──────────────────────────────────────────────────────────

class TestTOPSISCorrectness:
    def test_benefit_criterion_pis_is_max(self):
        """PIS for a benefit criterion must be the highest weighted-normalized value."""
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        # 'speed' is benefit — PIS should be the max column value
        assert result["pis"]["speed"] >= result["nis"]["speed"]

    def test_cost_criterion_pis_is_min(self):
        """PIS for a cost criterion must be the lowest weighted-normalized value (lower = better)."""
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        # 'cost' is a cost criterion — PIS should be less than NIS
        assert result["pis"]["cost"] <= result["nis"]["cost"]

    def test_best_route_has_highest_closeness(self):
        """The winner must have the highest C_i score."""
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        winner = result["winner"]
        max_score = max(result["scores"].values())
        assert result["scores"][winner] == max_score

    def test_separation_positive_gt_zero(self):
        """S_i+ (distance to ideal) should be non-negative for all routes."""
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        for route, sep in result["separation_positive"].items():
            assert sep >= 0.0, f"S_i+ negative for {route}: {sep}"

    def test_separation_negative_gt_zero(self):
        """S_i- (distance to anti-ideal) should be non-negative for all routes."""
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        for route, sep in result["separation_negative"].items():
            assert sep >= 0.0, f"S_i- negative for {route}: {sep}"

    def test_simple_clear_winner(self):
        """Route 1 has highest speed and moderate cost — should rank 1."""
        result = compute_topsis(SIMPLE_RAW, SIMPLE_WEIGHTS, SIMPLE_TYPES)
        assert result["winner"] == "Route 1"


# ── HSR full dataset tests ─────────────────────────────────────────────────────

class TestTOPSISHSR:
    def test_hsr_route3_wins(self):
        """Route 3 should win TOPSIS on the full HSR dataset (consistent with MCDM)."""
        result = compute_topsis(HSR_RAW, HSR_WEIGHTS, HSR_TYPES)
        assert result["winner"] == "Route 3", \
            f"Expected Route 3 to win, got {result['winner']}"

    def test_hsr_all_closeness_in_range(self):
        result = compute_topsis(HSR_RAW, HSR_WEIGHTS, HSR_TYPES)
        for route, score in result["scores"].items():
            assert 0.0 <= score <= 1.0, f"C_i out of range for {route}: {score}"

    def test_hsr_route2_ranks_last(self):
        """Route 2 should rank last on the full HSR dataset."""
        result = compute_topsis(HSR_RAW, HSR_WEIGHTS, HSR_TYPES)
        rank3 = next(r for r in result["ranking"] if r["rank"] == 3)
        assert rank3["route"] == "Route 2", \
            f"Expected Route 2 to rank last, got {rank3['route']}"

    def test_hsr_pis_nis_populated(self):
        """PIS and NIS dicts should have one entry per criterion."""
        result = compute_topsis(HSR_RAW, HSR_WEIGHTS, HSR_TYPES)
        assert set(result["pis"].keys()) == set(HSR_RAW.keys())
        assert set(result["nis"].keys()) == set(HSR_RAW.keys())
