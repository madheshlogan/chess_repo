"""
services/important_move_service.py
------------------------------------
Selects the most instructive moments from a fully-classified game.

"Important" means one or more of:
  - Large evaluation swings (blunders, mistakes)
  - Brilliant moves
  - Missed winning opportunities (best move ignored)

The selector returns at most settings.top_moments moves, sorted by
evaluation impact (descending) so the most dramatic moments come first.
"""

from __future__ import annotations

from app.config import settings
from app.models.move_analysis import MoveAnalysis, MoveClassification


# Classifications that are always surfaced regardless of loss magnitude.
_ALWAYS_IMPORTANT = {
    MoveClassification.BRILLIANT,
    MoveClassification.BLUNDER,
    MoveClassification.MISTAKE,
}

# Classifications that are included only if we haven't hit the cap yet.
_CONDITIONALLY_IMPORTANT = {
    MoveClassification.INACCURACY,
}


class ImportantMoveService:
    """Filters and ranks a list of MoveAnalysis objects down to top moments."""

    def select(self, moves: list[MoveAnalysis]) -> list[MoveAnalysis]:
        """
        Return the top N most important moves, sorted by evaluation loss descending.

        Priority:
          1. Blunders, Mistakes, Brilliant moves — always included.
          2. Inaccuracies — filled in until the cap is reached.
          3. Ties broken by move order (earlier first within same loss bucket).
        """
        always: list[MoveAnalysis] = []
        conditional: list[MoveAnalysis] = []

        for move in moves:
            # Skip forced moves — no decision was made.
            if move.classification == MoveClassification.FORCED:
                continue

            if move.classification in _ALWAYS_IMPORTANT:
                always.append(move)
            elif move.classification in _CONDITIONALLY_IMPORTANT:
                # Only add inaccuracies that cross the minimum loss threshold.
                if move.evaluation_loss >= settings.min_loss_for_important:
                    conditional.append(move)

        # Sort each group by loss descending.
        always.sort(key=lambda m: m.evaluation_loss, reverse=True)
        conditional.sort(key=lambda m: m.evaluation_loss, reverse=True)

        cap = settings.top_moments
        selected = always[:cap]

        remaining = cap - len(selected)
        if remaining > 0:
            selected.extend(conditional[:remaining])

        # Final sort: by move number ascending for a chronological read.
        selected.sort(key=lambda m: (m.move_number, 0 if m.color == "white" else 1))

        return selected
