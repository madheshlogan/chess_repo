"""
services/classification_service.py
------------------------------------
Assigns a quality label (Brilliant / Best / Excellent … Blunder) to each
played move based on the evaluation loss and contextual signals.

Thresholds are read from settings so they can be tuned without touching code.
"""

from __future__ import annotations

from app.config import settings
from app.models.move_analysis import MoveAnalysis, MoveClassification


class ClassificationService:
    """Stateless service that classifies a MoveAnalysis in-place."""

    def classify(self, move: MoveAnalysis) -> MoveClassification:
        """
        Determine the quality classification for a single move.

        Classification hierarchy (checked in priority order):

        1. FORCED   — only legal move; no choice was made.
        2. BRILLIANT— played the best move AND it was a material sacrifice.
        3. BEST     — played the engine's top choice (loss < threshold_best).
        4. EXCELLENT— tiny loss (< threshold_excellent).
        5. GOOD     — small loss (< threshold_good).
        6. INACCURACY
        7. MISTAKE
        8. BLUNDER
        """
        loss = move.evaluation_loss

        if move.classification == MoveClassification.FORCED:
            return MoveClassification.FORCED

        if move.is_best_move:
            if move.is_sacrifice:
                return MoveClassification.BRILLIANT
            return MoveClassification.BEST

        t = settings  # shorthand

        if loss < t.threshold_best:
            return MoveClassification.BEST
        if loss < t.threshold_excellent:
            return MoveClassification.EXCELLENT
        if loss < t.threshold_good:
            return MoveClassification.GOOD
        if loss < t.threshold_inaccuracy:
            return MoveClassification.INACCURACY
        if loss < t.threshold_mistake:
            return MoveClassification.MISTAKE
        return MoveClassification.BLUNDER

    def classify_all(self, moves: list[MoveAnalysis]) -> None:
        """Classify every move in-place, updating the .classification field."""
        for move in moves:
            move.classification = self.classify(move)
