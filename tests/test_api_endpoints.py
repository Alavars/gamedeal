import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.main import app
from src.config import settings
from src.database.connection import Base, get_db
from src.services.cheapshark import cheapshark


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "resend_api_key", "")
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Mock CheapShark API calls so tests run 100% offline and deterministically
    async def mock_get_top_deals(limit: int = 6):
        return [
            {
                "gameID": "1001",
                "external": "Cyberpunk 2077",
                "thumb": "https://example.com/cp2077.jpg",
                "cheapest": "29.99",
                "cheapestDealID": "deal-1001",
                "cheapest_store_name": "Steam",
            }
        ][:limit]

    async def mock_search_games(title: str, limit: int = 12):
        return [
            {
                "gameID": "1002",
                "external": f"{title} Edition",
                "thumb": "https://example.com/witcher.jpg",
                "cheapest": "9.99",
                "cheapestDealID": "deal-1002",
                "cheapest_store_name": "GOG",
            }
        ]

    async def mock_get_game_details(game_id: str):
        return {
            "info": {"title": "Cyberpunk 2077", "thumb": "https://example.com/cp2077.jpg"},
            "cheapestPriceEver": {"price": "24.99", "date": 1700000000},
            "deals": [
                {
                    "storeID": "1",
                    "store_name": "Steam",
                    "dealID": "deal-1001",
                    "price": "29.99",
                    "retailPrice": "59.99",
                    "savings": "50.0",
                },
                {
                    "storeID": "7",
                    "store_name": "GOG",
                    "dealID": "deal-1002",
                    "price": "34.99",
                    "retailPrice": "59.99",
                    "savings": "41.6",
                },
            ],
        }

    monkeypatch.setattr(cheapshark, "get_top_deals", mock_get_top_deals)
    monkeypatch.setattr(cheapshark, "search_games", mock_search_games)
    monkeypatch.setattr(cheapshark, "get_game_details", mock_get_game_details)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_root_serves_spa_and_api_info(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")

    api_res = client.get("/api")
    assert api_res.status_code == 200
    data = api_res.json()
    assert data["app"] == "GameDealPulse"
    assert "endpoints" in data


def test_cors_preflight(client):
    res = client.options(
        "/deals/search",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_auth_jwt_and_wishlist_flow(client):
    # Unauthorized request must fail
    unauth = client.get("/auth/me")
    assert unauth.status_code == 401

    email = "student@tuke.sk"
    password = "strongpassword123"

    reg = client.post("/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 201
    token = reg.json()["token"]
    assert token

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    # Add to wishlist
    add_res = client.post(
        "/wishlist/add",
        json={
            "external_id": "1001",
            "title": "Cyberpunk 2077",
            "thumb_url": "https://example.com/cp2077.jpg",
            "target_price": 29.99,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert add_res.status_code == 201
    item_id = add_res.json()["item_id"]

    # Fetch wishlist & analytics
    wl = client.get("/wishlist", headers={"Authorization": f"Bearer {token}"})
    assert wl.status_code == 200
    assert len(wl.json()) == 1

    wl_stats = client.get("/wishlist/analytics", headers={"Authorization": f"Bearer {token}"})
    assert wl_stats.status_code == 200
    assert wl_stats.json()["total_games"] == 1

    # Mock test email
    mail_res = client.post("/wishlist/test-email", headers={"Authorization": f"Bearer {token}"})
    assert mail_res.status_code == 200
    assert mail_res.json()["status"] == "success"

    # Delete wishlist item
    del_res = client.delete(f"/wishlist/{item_id}", headers={"Authorization": f"Bearer {token}"})
    assert del_res.status_code == 200


def test_deals_and_offline_cache_fallback(client, monkeypatch):
    top = client.get("/deals/top?limit=2")
    assert top.status_code == 200
    assert len(top.json()["deals"]) == 1

    short_search = client.get("/deals/search?query=ab")
    assert short_search.status_code == 200
    assert short_search.json()["results"] == []

    details = client.get("/deals/1001")
    assert details.status_code == 200
    body = details.json()
    assert body["stats"]["best_store"] == "Steam"
    assert body["stats"]["min_price"] == 29.99
    assert len(body["history"]) == 1

    history = client.get("/deals/1001/history")
    assert history.status_code == 200
    assert history.json()["count"] == 1

    # Simulate CheapShark outage: cached data from SQLite should still serve!
    async def broken_top(limit: int = 6):
        return []

    monkeypatch.setattr(cheapshark, "get_top_deals", broken_top)
    fallback_top = client.get("/deals/top?limit=2")
    assert fallback_top.status_code == 200
    assert fallback_top.json()["cached"] is True
    assert len(fallback_top.json()["deals"]) == 1
