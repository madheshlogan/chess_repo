"""Tests for PGNService: parsing, metadata extraction, and move replay."""

import pytest

from app.services.pgn_service import PGNParseError, PGNService

# ── Sample PGNs ────────────────────────────────────────────────────────────────

VALID_PGN = """\
[Event "Live Chess"]
[Site "Chess.com"]
[Date "2024.01.15"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]
[WhiteElo "1500"]
[BlackElo "1480"]
[ECO "C60"]
[Opening "Ruy Lopez"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6
8. c3 O-O 9. h3 Na5 10. Bc2 c5 11. d4 Qc7 1-0
"""

MINIMAL_PGN = "1. e4 e5 2. Nf3 Nc6 *"

EMPTY_PGN = ""

INVALID_PGN = "This is not chess at all!"

NO_MOVES_PGN = "[White \"Alice\"]\n[Black \"Bob\"]\n\n*"


class TestPGNParsing:
    def setup_method(self):
        self.svc = PGNService()

    def test_valid_pgn_parses_successfully(self):
        game = self.svc.parse_game(VALID_PGN)
        assert game is not None

    def test_minimal_pgn_parses(self):
        game = self.svc.parse_game(MINIMAL_PGN)
        assert game is not None

    def test_empty_pgn_raises(self):
        with pytest.raises(PGNParseError):
            self.svc.parse_game(EMPTY_PGN)

    def test_no_moves_pgn_raises(self):
        with pytest.raises(PGNParseError):
            self.svc.parse_game(NO_MOVES_PGN)

    def test_whitespace_only_raises(self):
        with pytest.raises(PGNParseError):
            self.svc.parse_game("   \n  ")


class TestGameInfoExtraction:
    def setup_method(self):
        self.svc = PGNService()

    def test_extracts_player_names(self):
        game = self.svc.parse_game(VALID_PGN)
        info = self.svc.extract_game_info(game)
        assert info.white == "Alice"
        assert info.black == "Bob"

    def test_extracts_result(self):
        game = self.svc.parse_game(VALID_PGN)
        info = self.svc.extract_game_info(game)
        assert info.result == "1-0"

    def test_extracts_elo(self):
        game = self.svc.parse_game(VALID_PGN)
        info = self.svc.extract_game_info(game)
        assert info.white_elo == "1500"
        assert info.black_elo == "1480"

    def test_extracts_opening(self):
        game = self.svc.parse_game(VALID_PGN)
        info = self.svc.extract_game_info(game)
        assert "Ruy Lopez" in info.opening
        assert "C60" in info.opening

    def test_minimal_pgn_defaults(self):
        game = self.svc.parse_game(MINIMAL_PGN)
        info = self.svc.extract_game_info(game)
        assert info.white == "Unknown"
        assert info.black == "Unknown"
        assert info.opening == "Unknown"


class TestMoveReplay:
    def setup_method(self):
        self.svc = PGNService()

    def test_correct_number_of_snapshots(self):
        game = self.svc.parse_game(VALID_PGN)
        snapshots = self.svc.replay_moves(game)
        # 11 full moves but last move is only White's → 22 half-moves - 1 = 22
        # Actually: 11 full moves × 2 - 1 (no black 11th) = 21, but let's count.
        assert len(snapshots) == 22  # 11 × 2 half-moves

    def test_first_move_is_e4(self):
        game = self.svc.parse_game(VALID_PGN)
        snapshots = self.svc.replay_moves(game)
        assert snapshots[0].played_move_san == "e4"
        assert snapshots[0].color == "white"
        assert snapshots[0].move_number == 1

    def test_second_half_move_is_black(self):
        game = self.svc.parse_game(VALID_PGN)
        snapshots = self.svc.replay_moves(game)
        assert snapshots[1].color == "black"
        assert snapshots[1].move_number == 1

    def test_fen_before_is_starting_position_for_first_move(self):
        import chess
        game = self.svc.parse_game(VALID_PGN)
        snapshots = self.svc.replay_moves(game)
        starting_fen = chess.Board().fen()
        assert snapshots[0].fen_before == starting_fen

    def test_fen_after_differs_from_fen_before(self):
        game = self.svc.parse_game(VALID_PGN)
        snapshots = self.svc.replay_moves(game)
        for snap in snapshots:
            assert snap.fen_before != snap.fen_after

    def test_consecutive_fen_chain(self):
        """The 'after' FEN of move N must equal the 'before' FEN of move N+1."""
        game = self.svc.parse_game(VALID_PGN)
        snapshots = self.svc.replay_moves(game)
        for i in range(len(snapshots) - 1):
            assert snapshots[i].fen_after == snapshots[i + 1].fen_before
