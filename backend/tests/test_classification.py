"""Tests for ClassificationService and ImportantMoveService."""

import pytest

from app.models.move_analysis import MoveAnalysis, MoveClassification
from app.services.classification_service import ClassificationService
from app.services.important_move_service import ImportantMoveService


def make_move(
    loss: float = 0.0,
    is_best: bool = False,
    is_sac: bool = False,
    classification: MoveClassification = MoveClassification.GOOD,
    move_number: int = 1,
    color: str = "white",
) -> MoveAnalysis:
    """Factory for MoveAnalysis test fixtures."""
    return MoveAnalysis(
        move_number=move_number,
        color=color,
        played_move_san="e4",
        played_move_uci="e2e4",
        fen_before="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        fen_after="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
        evaluation_loss=loss,
        is_best_move=is_best,
        is_sacrifice=is_sac,
        classification=classification,
    )


class TestClassificationService:
    def setup_method(self):
        self.svc = ClassificationService()

    def test_forced_move_stays_forced(self):
        m = make_move(classification=MoveClassification.FORCED)
        assert self.svc.classify(m) == MoveClassification.FORCED

    def test_best_move_no_sac(self):
        m = make_move(loss=0.0, is_best=True, is_sac=False)
        assert self.svc.classify(m) == MoveClassification.BEST

    def test_brilliant_best_plus_sacrifice(self):
        m = make_move(loss=0.0, is_best=True, is_sac=True)
        assert self.svc.classify(m) == MoveClassification.BRILLIANT

    def test_excellent(self):
        m = make_move(loss=0.2)
        assert self.svc.classify(m) == MoveClassification.EXCELLENT

    def test_good(self):
        m = make_move(loss=0.4)
        assert self.svc.classify(m) == MoveClassification.GOOD

    def test_inaccuracy(self):
        m = make_move(loss=0.7)
        assert self.svc.classify(m) == MoveClassification.INACCURACY

    def test_mistake(self):
        m = make_move(loss=1.5)
        assert self.svc.classify(m) == MoveClassification.MISTAKE

    def test_blunder(self):
        m = make_move(loss=3.0)
        assert self.svc.classify(m) == MoveClassification.BLUNDER

    def test_classify_all_mutates_in_place(self):
        moves = [make_move(loss=3.0), make_move(loss=0.0, is_best=True)]
        self.svc.classify_all(moves)
        assert moves[0].classification == MoveClassification.BLUNDER
        assert moves[1].classification == MoveClassification.BEST


class TestImportantMoveService:
    def setup_method(self):
        self.svc = ImportantMoveService()

    def test_blunders_are_selected(self):
        moves = [
            make_move(loss=3.0, classification=MoveClassification.BLUNDER),
            make_move(loss=0.1, classification=MoveClassification.BEST),
        ]
        selected = self.svc.select(moves)
        assert any(m.classification == MoveClassification.BLUNDER for m in selected)

    def test_brilliant_are_selected(self):
        moves = [
            make_move(loss=0.0, is_best=True, is_sac=True, classification=MoveClassification.BRILLIANT),
        ]
        selected = self.svc.select(moves)
        assert len(selected) == 1

    def test_forced_moves_excluded(self):
        moves = [
            make_move(classification=MoveClassification.FORCED),
        ]
        selected = self.svc.select(moves)
        assert len(selected) == 0

    def test_good_moves_excluded(self):
        moves = [
            make_move(loss=0.1, classification=MoveClassification.GOOD),
            make_move(loss=0.0, classification=MoveClassification.BEST),
        ]
        selected = self.svc.select(moves)
        assert len(selected) == 0

    def test_sorted_chronologically(self):
        moves = [
            make_move(loss=3.0, classification=MoveClassification.BLUNDER, move_number=5),
            make_move(loss=2.5, classification=MoveClassification.BLUNDER, move_number=2),
            make_move(loss=4.0, classification=MoveClassification.BLUNDER, move_number=8),
        ]
        selected = self.svc.select(moves)
        numbers = [m.move_number for m in selected]
        assert numbers == sorted(numbers)
