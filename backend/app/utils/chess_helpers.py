"""
utils/chess_helpers.py
----------------------
Thin wrappers around python-chess that keep chess-specific logic
out of the service layer.
"""

import chess
import chess.pgn


def is_capture(board: chess.Board, move: chess.Move) -> bool:
    """Return True if the move captures an opponent piece."""
    return board.is_capture(move)


def is_sacrifice(board: chess.Board, move: chess.Move) -> bool:
    """
    Heuristic: a move is a sacrifice when the moving piece is worth more than
    what it captures (or captures nothing but moves to an attacked square).

    This is intentionally simple — it catches the most common cases without
    requiring a full SEE (Static Exchange Evaluation).
    """
    piece_values = {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
        chess.KING: 0,
    }

    moving_piece = board.piece_at(move.from_square)
    if moving_piece is None:
        return False

    mover_value = piece_values.get(moving_piece.piece_type, 0)

    # Case 1: captures a piece of lesser value.
    if board.is_capture(move):
        captured = board.piece_at(move.to_square)
        if captured is None:
            # En-passant — pawn captures pawn, never a sacrifice.
            return False
        captured_value = piece_values.get(captured.piece_type, 0)
        return mover_value > captured_value

    # Case 2: moves to an attacked square without capturing.
    board_copy = board.copy()
    board_copy.push(move)
    # After the move the opponent is to move; check if the destination is attacked.
    return board_copy.is_attacked_by(board_copy.turn, move.to_square)


def get_move_san(board: chess.Board, move: chess.Move) -> str:
    """Return SAN notation for a move given the board state before the move."""
    return board.san(move)


def move_color(board: chess.Board) -> str:
    """Return 'white' or 'black' based on whose turn it is."""
    return "white" if board.turn == chess.WHITE else "black"


def only_legal_move(board: chess.Board) -> bool:
    """Return True if the position has exactly one legal move (forced move)."""
    return sum(1 for _ in board.legal_moves) == 1
