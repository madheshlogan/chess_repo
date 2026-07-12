"""
models/game.py
--------------
Pure domain model representing high-level game metadata extracted from the PGN.
No FastAPI / Pydantic serialisation concerns here — those live in schemas/.
"""

from dataclasses import dataclass, field


@dataclass
class GameInfo:
    """Metadata about a chess game parsed from its PGN headers."""

    white: str = "Unknown"
    """White player's name."""

    black: str = "Unknown"
    """Black player's name."""

    result: str = "*"
    """Game result in PGN notation: '1-0', '0-1', '1/2-1/2', or '*'."""

    date: str = "????.??.??"
    """Date the game was played (PGN header format)."""

    event: str = "Unknown"
    """Tournament or event name."""

    opening: str = "Unknown"
    """Opening name if present in the PGN (ECO / Opening / Variation headers)."""

    white_elo: str = "?"
    """White's Elo rating at game time."""

    black_elo: str = "?"
    """Black's Elo rating at game time."""
