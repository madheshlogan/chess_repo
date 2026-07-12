"""
utils/evaluation.py
-------------------
Pure utility functions for working with chess engine evaluations.
All functions are side-effect-free and trivially unit-testable.
"""

import math

# Sentinel score used to represent a forced mate position.
MATE_SCORE_PAWNS = 999.0


def centipawns_to_pawns(centipawns: int) -> float:
    """Convert a raw centipawn integer to a pawn-unit float."""
    return centipawns / 100.0


def clamp_score(score: float, limit: float = MATE_SCORE_PAWNS) -> float:
    """Clamp a score to ±limit to keep mate scores finite and comparable."""
    return max(-limit, min(limit, score))


def normalize_score_to_white(score_pawns: float, is_white_to_move: bool) -> float:
    """
    Convert a side-to-move score into a White-perspective score.

    Stockfish always reports from the perspective of the side to move.
    For positions where Black is to move, we flip the sign so that
    positive always means White is better.
    """
    return score_pawns if is_white_to_move else -score_pawns


def evaluation_loss(
    eval_before_side_to_move: float,
    eval_after_side_to_move: float,
) -> float:
    """
    Calculate how many pawns the played move cost.

    Both scores must be from the *same* player's perspective (the one who moved).
    The loss is always non-negative: a perfect move returns 0.0.

    Args:
        eval_before_side_to_move: Engine score before the move (side-to-move POV).
        eval_after_side_to_move:  Engine score after the move, negated so it is
                                  back in the moving player's POV.
                                  (After the move, the opponent is to move, so
                                  the sign must be flipped before passing here.)

    Returns:
        Non-negative loss in pawn units.
    """
    loss = eval_before_side_to_move - eval_after_side_to_move
    # Clamp to avoid negative "gains" from rounding / transposition table quirks.
    return max(0.0, round(loss, 3))


def win_probability(score_pawns: float) -> float:
    """
    Map a pawn-unit evaluation to an approximate win probability [0, 1].
    Uses the logistic curve popularised by Lichess / TCEC.
    """
    return 1.0 / (1.0 + math.exp(-0.4 * score_pawns))
