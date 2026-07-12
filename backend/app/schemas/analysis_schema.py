"""
schemas/analysis_schema.py
--------------------------
Pydantic v2 schemas used for FastAPI request validation and JSON serialisation.
These are the shapes that travel over the wire — keep them separate from
internal domain models so the API contract can evolve independently.
"""

from pydantic import BaseModel, Field, field_validator


# ── Request ────────────────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    """Body of POST /analyze."""

    pgn: str = Field(
        ...,
        min_length=10,
        description="A complete PGN string exported from Chess.com or any standard source.",
        examples=[
            '[Event "Live Chess"]\n[White "Alice"]\n[Black "Bob"]\n\n1. e4 e5 2. Nf3 *'
        ],
    )

    @field_validator("pgn")
    @classmethod
    def pgn_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("PGN must not be blank.")
        return stripped


# ── Response sub-models ────────────────────────────────────────────────────────

class GameInfoSchema(BaseModel):
    """High-level game metadata returned in the response."""

    white: str
    black: str
    result: str
    date: str
    event: str
    opening: str
    white_elo: str
    black_elo: str

    model_config = {"from_attributes": True}


class EngineEvaluationSchema(BaseModel):
    """Serialisable form of EngineEvaluation."""

    score_pawns: float = Field(description="Score in pawns from side-to-move perspective.")
    is_mate: bool
    mate_in: int | None
    best_move_san: str | None
    best_move_uci: str | None
    principal_variation: list[str]

    model_config = {"from_attributes": True}


class MoveAnalysisSchema(BaseModel):
    """Serialisable form of MoveAnalysis — one entry per important move."""

    move_number: int
    color: str
    played_move_san: str
    played_move_uci: str
    fen_before: str
    fen_after: str
    evaluation_before: EngineEvaluationSchema | None
    evaluation_after: EngineEvaluationSchema | None
    evaluation_loss: float = Field(description="Pawn loss vs engine best move (≥ 0).")
    classification: str
    is_best_move: bool
    is_sacrifice: bool

    model_config = {"from_attributes": True}


# ── Top-level response ─────────────────────────────────────────────────────────

class AnalyzeResponse(BaseModel):
    """Shape of the JSON response returned by POST /analyze."""

    game: GameInfoSchema
    important_moves: list[MoveAnalysisSchema]
    total_moves_analyzed: int = Field(
        description="Total half-moves evaluated by Stockfish."
    )
    analysis_depth: int = Field(
        description="Stockfish search depth used."
    )


class ErrorResponse(BaseModel):
    """Returned when analysis cannot be completed."""

    detail: str
