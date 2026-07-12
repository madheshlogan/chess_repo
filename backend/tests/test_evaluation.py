"""Tests for evaluation utility functions."""

import pytest

from app.utils.evaluation import (
    MATE_SCORE_PAWNS,
    centipawns_to_pawns,
    clamp_score,
    evaluation_loss,
    normalize_score_to_white,
    win_probability,
)


class TestCentipawnsToPawns:
    def test_positive(self):
        assert centipawns_to_pawns(100) == 1.0

    def test_negative(self):
        assert centipawns_to_pawns(-150) == -1.5

    def test_zero(self):
        assert centipawns_to_pawns(0) == 0.0

    def test_large(self):
        assert centipawns_to_pawns(500) == 5.0


class TestClampScore:
    def test_positive_within_range(self):
        assert clamp_score(3.0) == 3.0

    def test_exceeds_upper(self):
        assert clamp_score(1000.0) == MATE_SCORE_PAWNS

    def test_exceeds_lower(self):
        assert clamp_score(-1000.0) == -MATE_SCORE_PAWNS

    def test_custom_limit(self):
        assert clamp_score(10.0, limit=5.0) == 5.0


class TestNormalizeScore:
    def test_white_to_move_unchanged(self):
        assert normalize_score_to_white(2.0, is_white_to_move=True) == 2.0

    def test_black_to_move_negated(self):
        assert normalize_score_to_white(2.0, is_white_to_move=False) == -2.0

    def test_zero_unchanged(self):
        assert normalize_score_to_white(0.0, is_white_to_move=False) == 0.0


class TestEvaluationLoss:
    def test_perfect_move_zero_loss(self):
        assert evaluation_loss(2.0, 2.0) == 0.0

    def test_blunder_large_loss(self):
        assert evaluation_loss(2.0, -1.5) == 3.5

    def test_slight_improvement_clamped_to_zero(self):
        # Shouldn't produce negative loss (engine rounding).
        result = evaluation_loss(1.0, 1.05)
        assert result == 0.0

    def test_loss_is_non_negative(self):
        for before, after in [(0.0, 0.5), (-1.0, 0.0), (3.0, 3.0)]:
            assert evaluation_loss(before, after) >= 0.0


class TestWinProbability:
    def test_equal_position_near_50_percent(self):
        prob = win_probability(0.0)
        assert abs(prob - 0.5) < 0.01

    def test_winning_position_above_50(self):
        assert win_probability(3.0) > 0.5

    def test_losing_position_below_50(self):
        assert win_probability(-3.0) < 0.5

    def test_bounded(self):
        assert 0.0 <= win_probability(100.0) <= 1.0
        assert 0.0 <= win_probability(-100.0) <= 1.0
