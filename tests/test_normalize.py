"""
test_normalize.py — Unit tests for direction-aware min-max normalization.
"""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from normalize import normalize_criterion, normalize_all


# ── PRD Acceptance Criteria ────────────────────────────────────────────────────

class TestPRDAcceptanceCriteria:
    def test_industrial_area_route1_benefit(self):
        """
        PRD §6 acceptance check:
        Industrial (Benefit): X_max=140, X_min=115, X_ij=130 (Route 1) → R = (130-115)/(140-115) = 15/25 = 0.6
        Route 1 gets R=0.6, not 0.407 — the PRD example shows the general formula.
        Verify Route 1 industrial score is correct using benefit normalization.
        """
        values = {"Route 1": 130, "Route 2": 115, "Route 3": 140}
        result = normalize_criterion(values, "benefit")
        expected_r1 = (130 - 115) / (140 - 115)  # = 0.6
        assert abs(result["Route 1"] - expected_r1) < 1e-5, \
            f"Route 1 Industrial normalized = {result['Route 1']:.4f}, expected {expected_r1:.4f}"

    def test_cost_criterion_inversion(self):
        """Lower raw value should produce higher normalized score for cost criteria."""
        values = {"Route 1": 57.781, "Route 2": 60.756, "Route 3": 57.652}
        result = normalize_criterion(values, "cost")
        # Route 3 has lowest raw value → should have highest normalized score
        assert result["Route 3"] > result["Route 1"] > result["Route 2"], \
            f"Cost inversion failed: R3={result['Route 3']}, R1={result['Route 1']}, R2={result['Route 2']}"

    def test_benefit_criterion_direction(self):
        """Higher raw value should produce higher normalized score for benefit criteria."""
        values = {"Route 1": 6, "Route 2": 5, "Route 3": 7}
        result = normalize_criterion(values, "benefit")
        # Route 3 has highest raw value → should have highest normalized score
        assert result["Route 3"] > result["Route 1"] > result["Route 2"], \
            f"Benefit direction failed: R3={result['Route 3']}, R1={result['Route 1']}, R2={result['Route 2']}"

    def test_best_route_gets_1_cost(self):
        """Best route (lowest raw for cost) should normalize to 1.0."""
        values = {"Route 1": 57.781, "Route 2": 60.756, "Route 3": 57.652}
        result = normalize_criterion(values, "cost")
        assert abs(result["Route 3"] - 1.0) < 1e-5, \
            f"Best cost route should score 1.0, got {result['Route 3']}"

    def test_worst_route_gets_0_cost(self):
        """Worst route (highest raw for cost) should normalize to 0.0."""
        values = {"Route 1": 57.781, "Route 2": 60.756, "Route 3": 57.652}
        result = normalize_criterion(values, "cost")
        assert abs(result["Route 2"] - 0.0) < 1e-5, \
            f"Worst cost route should score 0.0, got {result['Route 2']}"

    def test_best_route_gets_1_benefit(self):
        """Best route (highest raw for benefit) should normalize to 1.0."""
        values = {"Route 1": 6, "Route 2": 5, "Route 3": 7}
        result = normalize_criterion(values, "benefit")
        assert abs(result["Route 3"] - 1.0) < 1e-5

    def test_worst_route_gets_0_benefit(self):
        """Worst route (lowest raw for benefit) should normalize to 0.0."""
        values = {"Route 1": 6, "Route 2": 5, "Route 3": 7}
        result = normalize_criterion(values, "benefit")
        assert abs(result["Route 2"] - 0.0) < 1e-5


class TestNormalizeAll:
    def setup_method(self):
        self.criteria = [
            {"id": "forest", "name": "Forest Area", "type": "cost",
             "values": {"Route 1": 57.781, "Route 2": 60.756, "Route 3": 57.652}},
            {"id": "water", "name": "Water Bodies", "type": "cost",
             "values": {"Route 1": 1.395, "Route 2": 3.048, "Route 3": 1.718}},
            {"id": "accessibility", "name": "Accessibility", "type": "benefit",
             "values": {"Route 1": 6, "Route 2": 5, "Route 3": 7}},
            {"id": "population", "name": "Population", "type": "benefit",
             "benefit_configurable": True,
             "values": {"Route 1": 472.55, "Route 2": 503.65, "Route 3": 476.66}},
            {"id": "intermodal", "name": "Inter-modal Harmony", "type": "benefit",
             "values": {"Route 1": 23, "Route 2": 21, "Route 3": 28}},
            {"id": "sensitive", "name": "Sensitive Area", "type": "cost",
             "values": {"Route 1": 22, "Route 2": 28, "Route 3": 20}},
            {"id": "industrial", "name": "Industrial Area", "type": "benefit",
             "values": {"Route 1": 130, "Route 2": 115, "Route 3": 140}},
        ]

    def test_returns_all_7_criteria(self):
        result = normalize_all(self.criteria)
        assert len(result["normalized_matrix"]) == 7

    def test_all_scores_in_0_to_1(self):
        result = normalize_all(self.criteria)
        for cid, route_scores in result["normalized_matrix"].items():
            for route, score in route_scores.items():
                assert 0.0 <= score <= 1.0, \
                    f"Score for {cid}/{route} = {score} out of [0,1]"

    def test_trace_has_7_entries(self):
        result = normalize_all(self.criteria)
        assert len(result["trace"]) == 7

    def test_sensitive_area_route3_highest(self):
        """Route 3 has lowest sensitive area (20) → should score highest after cost normalization."""
        result = normalize_all(self.criteria)
        scores = result["normalized_matrix"]["sensitive"]
        assert scores["Route 3"] >= scores["Route 1"] >= scores["Route 2"]

    def test_population_treated_as_benefit_by_default(self):
        """Route 2 has highest population (503.65) → should score 1.0 when population=benefit."""
        result = normalize_all(self.criteria, population_is_benefit=True)
        scores = result["normalized_matrix"]["population"]
        assert abs(scores["Route 2"] - 1.0) < 1e-5, \
            f"Route 2 population score = {scores['Route 2']}, expected 1.0 (benefit mode)"

    def test_route2_accessibility_is_zero(self):
        """Route 2 has lowest Accessibility (5) → normalized to 0.0 for benefit criterion."""
        result = normalize_all(self.criteria)
        scores = result["normalized_matrix"]["accessibility"]
        assert abs(scores["Route 2"] - 0.0) < 1e-5, \
            f"Route 2 accessibility = {scores['Route 2']}, expected 0.0"

    def test_identical_values_gives_half(self):
        """When all routes have identical raw values, normalized score = 0.5."""
        uniform_criteria = [
            {"id": "test", "name": "Test", "type": "cost",
             "values": {"Route 1": 50.0, "Route 2": 50.0, "Route 3": 50.0}}
        ]
        result = normalize_all(uniform_criteria)
        scores = result["normalized_matrix"]["test"]
        for score in scores.values():
            assert score == 0.5


class TestNormalizeCriterionEdgeCases:
    def test_spread_zero_returns_half_cost(self):
        """normalize_criterion: spread==0 must return 0.5 for all routes (cost)."""
        values = {"Route 1": 42.0, "Route 2": 42.0, "Route 3": 42.0}
        result = normalize_criterion(values, "cost")
        assert all(v == 0.5 for v in result.values()), \
            f"Expected all 0.5 for spread=0 (cost), got {result}"

    def test_spread_zero_returns_half_benefit(self):
        """normalize_criterion: spread==0 must return 0.5 for all routes (benefit)."""
        values = {"Route 1": 100.0, "Route 2": 100.0, "Route 3": 100.0}
        result = normalize_criterion(values, "benefit")
        assert all(v == 0.5 for v in result.values()), \
            f"Expected all 0.5 for spread=0 (benefit), got {result}"

    def test_precomputed_bounds_match_auto(self):
        """Passing x_min/x_max explicitly must yield identical results to auto-computation."""
        values = {"Route 1": 57.781, "Route 2": 60.756, "Route 3": 57.652}
        auto   = normalize_criterion(values, "cost")
        manual = normalize_criterion(values, "cost", x_min=57.652, x_max=60.756)
        for route in values:
            assert abs(auto[route] - manual[route]) < 1e-9, \
                f"Mismatch for {route}: auto={auto[route]}, manual={manual[route]}"

    def test_single_route_spread_zero(self):
        """Single-entry dict with spread==0 should return 0.5."""
        values = {"Route 1": 99.9}
        result = normalize_criterion(values, "benefit")
        assert result["Route 1"] == 0.5

