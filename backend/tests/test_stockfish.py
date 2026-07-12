"""Tests for StockfishService — require Stockfish binary to be installed."""

import pytest
import chess

from app.services.stockfish_service import StockfishNotAvailableError, StockfishService


@pytest.fixture(scope="module")
def stockfish():
    """Module-scoped fixture: start Stockfish once, stop after all tests."""
    with StockfishService() as svc:
        yield svc


class TestStockfishConnection:
    def test_starts_without_error(self):
        """Engine should start and stop cleanly."""
        svc = StockfishService()
        svc.start()
        svc.stop()

    def test_context_manager(self):
        with StockfishService() as svc:
            assert svc._engine is not None

    def test_invalid_path_raises(self, monkeypatch):
        monkeypatch.setattr("app.services.stockfish_service.settings.stockfish_path", "/nonexistent/stockfish")
        svc = StockfishService()
        with pytest.raises(StockfishNotAvailableError):
            svc.start()

    def test_evaluate_without_start_raises(self):
        svc = StockfishService()
        with pytest.raises(StockfishNotAvailableError):
            svc.evaluate(chess.Board())


class TestStockfishEvaluation:
    def test_starting_position_near_zero(self, stockfish):
        board = chess.Board()
        ev = stockfish.evaluate(board, depth=10)
        # Starting position has a slight White advantage; allow up to ±1 pawn.
        assert abs(ev.score_pawns) < 1.0

    def test_returns_best_move(self, stockfish):
        board = chess.Board()
        ev = stockfish.evaluate(board, depth=10)
        assert ev.best_move_uci is not None
        assert len(ev.best_move_uci) in (4, 5)  # e.g. 'e2e4' or 'e7e8q'

    def test_returns_san_for_best_move(self, stockfish):
        board = chess.Board()
        ev = stockfish.evaluate(board, depth=10)
        assert ev.best_move_san is not None

    def test_returns_principal_variation(self, stockfish):
        board = chess.Board()
        ev = stockfish.evaluate(board, depth=12)
        assert len(ev.principal_variation) >= 1

    def test_mate_position_detected(self, stockfish):
        """Fool's mate position — White is being mated."""
        # After 1.f3 e5 2.g4 Qh4# — but let's use a pre-built mated position.
        # Scholar's mate setup: Black to move has just delivered mate.
        board = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
        ev = stockfish.evaluate(board, depth=1)
        assert ev.is_mate is True

    def test_score_is_finite(self, stockfish):
        board = chess.Board()
        ev = stockfish.evaluate(board, depth=8)
        assert -999.0 <= ev.score_pawns <= 999.0
