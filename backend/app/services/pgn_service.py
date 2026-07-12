"""
services/pgn_service.py
-----------------------
Responsible for:
  1. Parsing a raw PGN string into a python-chess Game object.
  2. Extracting GameInfo metadata from PGN headers.
  3. Replaying every move and collecting per-move positional snapshots
     (FEN before, FEN after, SAN, UCI, color, move number).

This service has NO Stockfish dependency — it is pure python-chess logic.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import chess
import chess.pgn

from app.models.game import GameInfo
from app.utils.chess_helpers import get_move_san, move_color


class PGNParseError(ValueError):
    """Raised when the PGN string is invalid or unplayable."""


@dataclass
class MoveSnapshot:
    """Lightweight record of a single half-move before Stockfish analysis."""

    move_number: int
    color: str
    played_move_san: str
    played_move_uci: str
    fen_before: str
    fen_after: str


class PGNService:
    """Stateless PGN parser and move-replay engine."""

    # ── Public API ─────────────────────────────────────────────────────────────

    def parse_game(self, pgn_string: str) -> chess.pgn.Game:
        """
        Parse a PGN string and return a python-chess Game.

        Raises:
            PGNParseError: If the PGN cannot be read or has no moves.
        """
        pgn_io = io.StringIO(pgn_string.strip())
        game = chess.pgn.read_game(pgn_io)

        if game is None:
            raise PGNParseError("Could not parse PGN: the string appears to be empty or malformed.")

        # Ensure the game has at least one move.
        if game.end() == game:
            raise PGNParseError("PGN parsed successfully but contains no moves.")

        # Replay to check for illegal moves.
        board = game.board()
        for node in game.mainline():
            move = node.move
            if move not in board.legal_moves:
                raise PGNParseError(
                    f"Illegal move encountered while replaying PGN: {move.uci()}"
                )
            board.push(move)

        return game

    def extract_game_info(self, game: chess.pgn.Game) -> GameInfo:
        """Extract metadata from a parsed Game's PGN headers."""
        headers = game.headers

        # Opening: prefer "Opening", fall back to "ECO", then "Unknown".
        opening_parts = []
        if headers.get("ECO", "?") not in ("?", ""):
            opening_parts.append(headers["ECO"])
        if headers.get("Opening", "?") not in ("?", ""):
            opening_parts.append(headers["Opening"])
        if headers.get("Variation", "?") not in ("?", ""):
            opening_parts.append(headers["Variation"])
        opening = " — ".join(opening_parts) if opening_parts else "Unknown"

        def header(key: str, default: str = "Unknown") -> str:
            val = headers.get(key, default)
            return default if val in ("?", "") else val

        return GameInfo(
            white=header("White"),
            black=header("Black"),
            result=headers.get("Result", "*"),
            date=header("Date", "????.??.??"),
            event=header("Event"),
            opening=opening,
            white_elo=header("WhiteElo", "?"),
            black_elo=header("BlackElo", "?"),
        )

    def replay_moves(self, game: chess.pgn.Game) -> list[MoveSnapshot]:
        """
        Replay every mainline move and return a snapshot for each half-move.

        Each snapshot captures the board FEN *before* and *after* the move so
        Stockfish can evaluate both positions independently.
        """
        snapshots: list[MoveSnapshot] = []
        board = game.board()
        full_move_number = 1
        is_white_turn = True

        for node in game.mainline():
            move = node.move
            fen_before = board.fen()
            color = move_color(board)
            san = get_move_san(board, move)
            uci = move.uci()

            board.push(move)
            fen_after = board.fen()

            snapshots.append(
                MoveSnapshot(
                    move_number=full_move_number,
                    color=color,
                    played_move_san=san,
                    played_move_uci=uci,
                    fen_before=fen_before,
                    fen_after=fen_after,
                )
            )

            # Advance the full-move counter after Black plays.
            if not is_white_turn:
                full_move_number += 1
            is_white_turn = not is_white_turn

        return snapshots
