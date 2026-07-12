"""
models/move_analysis.py
-----------------------
Domain models for per-move Stockfish analysis data.
These are plain Python dataclasses — no serialisation logic.
"""

from dataclasses import dataclass, field
from enum import Enum


class MoveClassification(str, Enum):
    """
    Quality classification of a single played move, modelled after
    Chess.com / Lichess conventions.
    """
    BRILLIANT = "Brilliant"
    BEST = "Best"
    EXCELLENT = "Excellent"
    GOOD = "Good"
    INACCURACY = "Inaccuracy"
    MISTAKE = "Mistake"
    BLUNDER = "Blunder"
    BOOK = "Book"          # Opening theory — not evaluated by engine
    FORCED = "Forced"      # Only legal move available


@dataclass
class EngineEvaluation:
    """
    Raw Stockfish evaluation for a single board position.

    Evaluation is stored in *pawns* (not centipawns) from the
    perspective of the side to move.  Positive → advantage for side to move.
    """

    score_pawns: float
    """
    Numeric evaluation in pawn units from the side-to-move's perspective.
    A forced mate is represented as ±999.0 for simplicity.
    """

    is_mate: bool = False
    """True when Stockfish found a forced checkmate sequence."""

    mate_in: int | None = None
    """Number of moves to mate (positive) or being mated in (negative)."""

    best_move_uci: str | None = None
    """Engine's top choice in UCI notation (e.g. 'e2e4')."""

    best_move_san: str | None = None
    """Engine's top choice in SAN notation (e.g. 'e4') — filled after parsing."""

    principal_variation: list[str] = field(default_factory=list)
    """Sequence of best moves (UCI) from current position."""


@dataclass
class MoveAnalysis:
    """
    Full analysis record for a single played move.

    Stores the positions before and after the move, engine evaluations
    at both positions, the resulting quality classification, and enough
    metadata for the frontend to reconstruct the board state.
    """

    move_number: int
    """Chess move number (1-indexed, both half-moves share the same number)."""

    color: str
    """'white' or 'black' — who played this move."""

    played_move_san: str
    """The move actually played, in Standard Algebraic Notation."""

    played_move_uci: str
    """The move actually played, in UCI notation."""

    fen_before: str
    """FEN string of the board position *before* the move was played."""

    fen_after: str
    """FEN string of the board position *after* the move was played."""

    evaluation_before: EngineEvaluation | None = None
    """
    Engine evaluation of the position before the move,
    from the perspective of the player about to move.
    """

    evaluation_after: EngineEvaluation | None = None
    """
    Engine evaluation of the position after the move,
    normalised to the moving player's perspective so that
    evaluation_loss = evaluation_before.score - evaluation_after_normalised.
    """

    evaluation_loss: float = 0.0
    """
    How many pawns the played move cost relative to the engine's best move.
    Always >= 0.  A loss of 0 means the best move was played.
    """

    classification: MoveClassification = MoveClassification.GOOD
    """Quality label assigned by the classification service."""

    is_best_move: bool = False
    """True when the played move matches the engine's top choice."""

    is_sacrifice: bool = False
    """
    True when the move voluntarily gives up material
    (used to detect Brilliant moves).
    """
