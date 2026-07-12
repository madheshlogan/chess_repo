"""
services/analysis_service.py
-----------------------------
Orchestrates the full per-move analysis pipeline:

  PGN snapshots → Stockfish evaluations → MoveAnalysis objects

For each half-move it:
  1. Evaluates the position *before* the move to get engine_best + eval_before.
  2. Evaluates the position *after* the move to get eval_after.
  3. Calculates evaluation_loss (eval_before − eval_after_from_mover_pov).
  4. Detects whether the played move matches the engine's best move.
  5. Detects whether the move was a sacrifice.
  6. Detects forced moves (only one legal option).

Classification is NOT done here — that is the ClassificationService's job.
"""

from __future__ import annotations

import chess

from app.models.move_analysis import EngineEvaluation, MoveAnalysis, MoveClassification
from app.services.pgn_service import MoveSnapshot
from app.services.stockfish_service import StockfishService
from app.utils.chess_helpers import is_sacrifice, only_legal_move
from app.utils.evaluation import evaluation_loss


class AnalysisService:
    """
    Transforms a list of MoveSnapshots into fully-analysed MoveAnalysis objects.

    Requires a running StockfishService instance.
    """

    def __init__(self, stockfish: StockfishService) -> None:
        self._sf = stockfish

    def analyze_moves(self, snapshots: list[MoveSnapshot]) -> list[MoveAnalysis]:
        """
        Evaluate every snapshot and return a MoveAnalysis per half-move.

        We maintain a cache of evaluations keyed by FEN to avoid re-evaluating
        the same position (the 'after' FEN of move N is the 'before' FEN of move N+1).
        """
        eval_cache: dict[str, EngineEvaluation] = {}
        results: list[MoveAnalysis] = []

        for snapshot in snapshots:
            board_before = chess.Board(snapshot.fen_before)
            board_after = chess.Board(snapshot.fen_after)

            # ── Evaluation before (side-to-move perspective) ───────────────────
            if snapshot.fen_before in eval_cache:
                eval_before = eval_cache[snapshot.fen_before]
            else:
                eval_before = self._sf.evaluate(board_before)
                eval_cache[snapshot.fen_before] = eval_before

            # ── Evaluation after (opponent to move; we flip sign below) ────────
            if snapshot.fen_after in eval_cache:
                eval_after = eval_cache[snapshot.fen_after]
            else:
                eval_after = self._sf.evaluate(board_after)
                eval_cache[snapshot.fen_after] = eval_after

            # ── Evaluation loss ────────────────────────────────────────────────
            # eval_after is from the *opponent's* perspective → negate it.
            eval_after_mover_pov = -eval_after.score_pawns
            loss = evaluation_loss(eval_before.score_pawns, eval_after_mover_pov)

            # ── Best-move match ────────────────────────────────────────────────
            is_best = (
                eval_before.best_move_uci is not None
                and snapshot.played_move_uci == eval_before.best_move_uci
            )

            # ── Sacrifice detection ────────────────────────────────────────────
            move = chess.Move.from_uci(snapshot.played_move_uci)
            sacrifice = is_sacrifice(board_before, move)

            # ── Forced move detection ──────────────────────────────────────────
            forced = only_legal_move(board_before)

            analysis = MoveAnalysis(
                move_number=snapshot.move_number,
                color=snapshot.color,
                played_move_san=snapshot.played_move_san,
                played_move_uci=snapshot.played_move_uci,
                fen_before=snapshot.fen_before,
                fen_after=snapshot.fen_after,
                evaluation_before=eval_before,
                evaluation_after=eval_after,
                evaluation_loss=loss,
                is_best_move=is_best,
                is_sacrifice=sacrifice,
                # Pre-set forced; ClassificationService will overwrite others.
                classification=MoveClassification.FORCED if forced else MoveClassification.GOOD,
            )
            results.append(analysis)

        return results
