"""
services/stockfish_service.py
------------------------------
Thin wrapper around python-chess's UCI engine interface for Stockfish.

Responsibilities:
  - Load and configure the Stockfish process.
  - Evaluate a board position at a given depth.
  - Return an EngineEvaluation with score, best move, and principal variation.
  - Provide a context-manager-friendly lifecycle (open / close).

One instance of StockfishService is created at application startup and
reused across requests to avoid the overhead of spawning a new process
for every analysis.
"""

from __future__ import annotations

import chess
import chess.engine

from app.config import settings
from app.models.move_analysis import EngineEvaluation
from app.utils.evaluation import MATE_SCORE_PAWNS, centipawns_to_pawns, clamp_score


class StockfishNotAvailableError(RuntimeError):
    """Raised when the Stockfish binary cannot be found or started."""


class StockfishService:
    """
    Manages a single Stockfish subprocess.

    Usage (manual):
        svc = StockfishService()
        svc.start()
        eval = svc.evaluate(board)
        svc.stop()

    Usage (context manager):
        with StockfishService() as svc:
            eval = svc.evaluate(board)
    """

    def __init__(self) -> None:
        self._engine: chess.engine.SimpleEngine | None = None
        self._depth = settings.stockfish_depth

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Spawn the Stockfish process and apply engine options."""
        try:
            self._engine = chess.engine.SimpleEngine.popen_uci(
                settings.stockfish_path
            )
        except FileNotFoundError as exc:
            raise StockfishNotAvailableError(
                f"Stockfish binary not found at '{settings.stockfish_path}'. "
                "Set the STOCKFISH_PATH environment variable to the correct path."
            ) from exc
        except Exception as exc:
            raise StockfishNotAvailableError(
                f"Failed to start Stockfish: {exc}"
            ) from exc

        # Configure engine options.
        self._engine.configure(
            {
                "Threads": settings.stockfish_threads,
                "Hash": settings.stockfish_hash_mb,
            }
        )

    def stop(self) -> None:
        """Gracefully terminate the Stockfish process."""
        if self._engine is not None:
            self._engine.quit()
            self._engine = None

    def __enter__(self) -> "StockfishService":
        self.start()
        return self

    def __exit__(self, *_) -> None:
        self.stop()

    # ── Analysis ───────────────────────────────────────────────────────────────

    def evaluate(
        self,
        board: chess.Board,
        depth: int | None = None,
    ) -> EngineEvaluation:
        """
        Evaluate a board position using Stockfish.

        Args:
            board: The position to evaluate (not mutated).
            depth: Search depth; falls back to settings.stockfish_depth.

        Returns:
            EngineEvaluation with score, best move, and PV.

        Raises:
            StockfishNotAvailableError: If start() was not called first.
        """
        if self._engine is None:
            raise StockfishNotAvailableError("StockfishService.start() was not called.")

        search_depth = depth or self._depth
        limit = chess.engine.Limit(depth=search_depth)

        # analyse() with multipv returns a list of InfoDicts.
        # Without multipv it returns a single InfoDict.
        info = self._engine.analyse(board, limit)

        return self._parse_info(board, info)

    # ── Private helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _parse_info(
        board: chess.Board,
        info: chess.engine.InfoDict,
    ) -> EngineEvaluation:
        """Convert a python-chess InfoDict into our EngineEvaluation model."""
        score_obj = info.get("score")

        if score_obj is None:
            # Engine returned no score (shouldn't happen in normal positions).
            return EngineEvaluation(score_pawns=0.0)

        pov_score = score_obj.relative  # From side-to-move perspective.

        is_mate = pov_score.is_mate()
        mate_in: int | None = None
        score_pawns: float

        if is_mate:
            mate_in = pov_score.mate()
            # Represent mate as ±999 pawns (positive = mating, negative = being mated).
            score_pawns = MATE_SCORE_PAWNS if (mate_in is not None and mate_in > 0) else -MATE_SCORE_PAWNS
        else:
            cp = pov_score.score()
            score_pawns = clamp_score(centipawns_to_pawns(cp if cp is not None else 0))

        # Extract the best move (first move of the principal variation).
        pv: list[chess.Move] = info.get("pv", [])
        best_move_uci: str | None = pv[0].uci() if pv else None

        # Convert PV to UCI strings (limit to 5 moves for readability).
        pv_uci = [m.uci() for m in pv[:5]]

        # Convert best move to SAN while the board is still in the right state.
        best_move_san: str | None = None
        if pv and pv[0] in board.legal_moves:
            try:
                best_move_san = board.san(pv[0])
            except Exception:
                best_move_san = best_move_uci

        return EngineEvaluation(
            score_pawns=score_pawns,
            is_mate=is_mate,
            mate_in=mate_in,
            best_move_uci=best_move_uci,
            best_move_san=best_move_san,
            principal_variation=pv_uci,
        )
