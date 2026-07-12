"""
main.py
-------
FastAPI application factory and route definitions.

The Stockfish engine is started once at application startup (lifespan) and
shared across all requests via dependency injection — spawning a new
Stockfish process per request would be prohibitively slow.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

import chess
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.models.game import GameInfo
from app.models.move_analysis import EngineEvaluation, MoveAnalysis
from app.schemas.analysis_schema import (
    AnalyzeRequest,
    AnalyzeResponse,
    EngineEvaluationSchema,
    ErrorResponse,
    GameInfoSchema,
    MoveAnalysisSchema,
)
from app.services.analysis_service import AnalysisService
from app.services.classification_service import ClassificationService
from app.services.important_move_service import ImportantMoveService
from app.services.pgn_service import PGNParseError, PGNService
from app.services.stockfish_service import StockfishNotAvailableError, StockfishService


# ── Application state ──────────────────────────────────────────────────────────

class AppState:
    stockfish: StockfishService


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start Stockfish on startup, shut it down cleanly on shutdown."""
    sf = StockfishService()
    try:
        sf.start()
    except StockfishNotAvailableError as exc:
        # Log the error but allow the app to start; /analyze will return 503.
        print(f"[WARNING] Stockfish could not be started: {exc}")
        sf = None  # type: ignore[assignment]

    app.state.stockfish = sf
    yield
    if sf is not None:
        sf.stop()


# ── Application factory ────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_title,
        version=settings.app_version,
        description=(
            "Submit a Chess.com PGN and receive a JSON breakdown of "
            "the most critical moments, powered by Stockfish."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["POST", "GET"],
        allow_headers=["*"],
    )

    # ── Routes ─────────────────────────────────────────────────────────────────

    @app.get("/health", tags=["Health"])
    async def health_check(request: Request):
        """Quick liveness probe."""
        sf_ok = request.app.state.stockfish is not None
        return {
            "status": "ok" if sf_ok else "degraded",
            "stockfish": "running" if sf_ok else "unavailable",
            "version": settings.app_version,
        }

    @app.post(
        "/analyze",
        response_model=AnalyzeResponse,
        responses={
            422: {"model": ErrorResponse, "description": "Invalid PGN"},
            503: {"model": ErrorResponse, "description": "Stockfish unavailable"},
        },
        tags=["Analysis"],
        summary="Analyze a Chess.com PGN",
    )
    async def analyze_game(body: AnalyzeRequest, request: Request) -> AnalyzeResponse:
        """
        Accept a PGN string, run it through Stockfish, and return the most
        important moments annotated with evaluation data and move quality labels.
        """
        sf: StockfishService | None = request.app.state.stockfish
        if sf is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Stockfish engine is not available. "
                    "Check STOCKFISH_PATH and restart the server."
                ),
            )

        # 1. Parse PGN.
        pgn_svc = PGNService()
        try:
            game = pgn_svc.parse_game(body.pgn)
        except PGNParseError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        # 2. Extract metadata.
        game_info: GameInfo = pgn_svc.extract_game_info(game)

        # 3. Replay moves into snapshots.
        snapshots = pgn_svc.replay_moves(game)

        # 4. Stockfish analysis.
        analysis_svc = AnalysisService(sf)
        analyzed_moves: list[MoveAnalysis] = analysis_svc.analyze_moves(snapshots)

        # 5. Classify every move.
        ClassificationService().classify_all(analyzed_moves)

        # 6. Filter to important moments.
        important = ImportantMoveService().select(analyzed_moves)

        # 7. Build response.
        return AnalyzeResponse(
            game=_game_info_to_schema(game_info),
            important_moves=[_move_to_schema(m) for m in important],
            total_moves_analyzed=len(analyzed_moves),
            analysis_depth=settings.stockfish_depth,
        )

    return app


# ── Serialisation helpers ──────────────────────────────────────────────────────

def _game_info_to_schema(info: GameInfo) -> GameInfoSchema:
    return GameInfoSchema(
        white=info.white,
        black=info.black,
        result=info.result,
        date=info.date,
        event=info.event,
        opening=info.opening,
        white_elo=info.white_elo,
        black_elo=info.black_elo,
    )


def _eval_to_schema(ev: EngineEvaluation | None) -> EngineEvaluationSchema | None:
    if ev is None:
        return None
    return EngineEvaluationSchema(
        score_pawns=ev.score_pawns,
        is_mate=ev.is_mate,
        mate_in=ev.mate_in,
        best_move_san=ev.best_move_san,
        best_move_uci=ev.best_move_uci,
        principal_variation=ev.principal_variation,
    )


def _move_to_schema(m: MoveAnalysis) -> MoveAnalysisSchema:
    return MoveAnalysisSchema(
        move_number=m.move_number,
        color=m.color,
        played_move_san=m.played_move_san,
        played_move_uci=m.played_move_uci,
        fen_before=m.fen_before,
        fen_after=m.fen_after,
        evaluation_before=_eval_to_schema(m.evaluation_before),
        evaluation_after=_eval_to_schema(m.evaluation_after),
        evaluation_loss=m.evaluation_loss,
        classification=m.classification.value,
        is_best_move=m.is_best_move,
        is_sacrifice=m.is_sacrifice,
    )


# ── Entry point ────────────────────────────────────────────────────────────────

app = create_app()
