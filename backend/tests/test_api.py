"""
Integration tests for POST /analyze.

These tests spin up the full FastAPI app (with the Stockfish lifespan) and
send HTTP requests through the ASGI transport — no running server needed.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import create_app

# ── Sample PGNs ────────────────────────────────────────────────────────────────

SCHOLARS_MATE_PGN = """\
[Event "Test"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0
"""

SHORT_PGN = """\
[Event "Test"]
[White "Alice"]
[Black "Bob"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *
"""

INVALID_PGN = "not a pgn at all"

EMPTY_PGN = "   "


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="module")
async def client():
    """
    Module-scoped async client that runs the FastAPI lifespan
    (starts/stops Stockfish) once for the whole test module.

    We drive the lifespan context manager manually so that app.state
    is populated before any test sends a request.
    """
    app = create_app()
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=True),
            base_url="http://test",
        ) as c:
            yield c


# ── Tests ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_endpoint(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "stockfish" in data


@pytest.mark.asyncio
async def test_analyze_short_game_returns_200(client):
    resp = await client.post("/analyze", json={"pgn": SHORT_PGN})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_analyze_response_structure(client):
    resp = await client.post("/analyze", json={"pgn": SHORT_PGN})
    data = resp.json()
    assert "game" in data
    assert "important_moves" in data
    assert "total_moves_analyzed" in data
    assert "analysis_depth" in data


@pytest.mark.asyncio
async def test_analyze_game_info_fields(client):
    resp = await client.post("/analyze", json={"pgn": SHORT_PGN})
    game = resp.json()["game"]
    assert "white" in game
    assert "black" in game
    assert "result" in game
    assert "opening" in game


@pytest.mark.asyncio
async def test_analyze_total_moves_correct(client):
    resp = await client.post("/analyze", json={"pgn": SHORT_PGN})
    data = resp.json()
    # 3 full moves → 6 half-moves
    assert data["total_moves_analyzed"] == 6


@pytest.mark.asyncio
async def test_important_moves_have_required_fields(client):
    resp = await client.post("/analyze", json={"pgn": SCHOLARS_MATE_PGN})
    data = resp.json()
    for move in data["important_moves"]:
        assert "move_number" in move
        assert "color" in move
        assert "played_move_san" in move
        assert "classification" in move
        assert "evaluation_loss" in move
        assert "fen_before" in move
        assert "fen_after" in move


@pytest.mark.asyncio
async def test_invalid_pgn_returns_422(client):
    resp = await client.post("/analyze", json={"pgn": INVALID_PGN})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_empty_pgn_returns_422(client):
    resp = await client.post("/analyze", json={"pgn": EMPTY_PGN})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_missing_pgn_field_returns_422(client):
    resp = await client.post("/analyze", json={})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_evaluation_loss_non_negative(client):
    resp = await client.post("/analyze", json={"pgn": SCHOLARS_MATE_PGN})
    data = resp.json()
    for move in data["important_moves"]:
        assert move["evaluation_loss"] >= 0.0


@pytest.mark.asyncio
async def test_classification_values_are_valid(client):
    valid = {"Brilliant", "Best", "Excellent", "Good", "Inaccuracy", "Mistake", "Blunder", "Book", "Forced"}
    resp = await client.post("/analyze", json={"pgn": SHORT_PGN})
    data = resp.json()
    for move in data["important_moves"]:
        assert move["classification"] in valid
