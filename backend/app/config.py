"""
config.py
---------
Central application settings loaded from environment variables (or a .env file).
All tuneable parameters live here so nothing is hardcoded elsewhere in the codebase.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── Stockfish ──────────────────────────────────────────────────────────────
    stockfish_path: str = "/usr/games/stockfish"
    """Absolute path to the Stockfish binary."""

    stockfish_depth: int = 18
    """Search depth for Stockfish analysis. Higher → stronger but slower."""

    stockfish_threads: int = 2
    """Number of CPU threads Stockfish may use."""

    stockfish_hash_mb: int = 128
    """Hash table size in MB allocated to Stockfish."""

    # ── Move Classification Thresholds (centipawns loss) ─────────────────────
    threshold_brilliant: float = 0.0
    """
    A move is Brilliant when the player finds the engine's top choice AND
    it involves a material sacrifice (checked separately in classification).
    Loss must be < threshold_best to qualify.
    """

    threshold_best: float = 0.1
    """Loss < this → Best move."""

    threshold_excellent: float = 0.3
    """Loss < this → Excellent."""

    threshold_good: float = 0.5
    """Loss < this → Good."""

    threshold_inaccuracy: float = 1.0
    """Loss < this → Inaccuracy."""

    threshold_mistake: float = 2.0
    """Loss < this → Mistake. Anything equal-or-above → Blunder."""

    # ── Important Move Selection ───────────────────────────────────────────────
    top_moments: int = 10
    """Maximum number of important moments returned in the response."""

    min_loss_for_important: float = 0.5
    """Minimum evaluation loss (pawns) for a move to be considered important."""

    # ── App ───────────────────────────────────────────────────────────────────
    app_title: str = "AI Chess Review API"
    app_version: str = "0.1.0"
    debug: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


# Module-level singleton — import this everywhere.
settings = Settings()
