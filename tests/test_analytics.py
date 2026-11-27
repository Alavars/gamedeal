from types import SimpleNamespace
from datetime import datetime, timezone, timedelta
from src.services.analytics import calculate_game_stats, calculate_wishlist_summary


def test_calculate_game_stats_empty():
    stats = calculate_game_stats([])
    assert stats["min_price"] == 0.0
    assert stats["max_price"] == 0.0
    assert stats["store_count"] == 0
    assert stats["best_store"] is None
    assert stats["price_trend"] == "stable"


def test_calculate_game_stats_with_deals_and_dropping_history():
    deals = [
        {"storeID": "1", "store_name": "Steam", "price": "19.99", "retailPrice": "59.99"},
        {"storeID": "7", "store_name": "GOG", "price": "24.99", "retailPrice": "59.99"},
        {"storeID": "25", "store_name": "Epic Games Store", "price": "29.99", "retailPrice": "59.99"},
    ]
    now = datetime.now(timezone.utc)
    history = [
        SimpleNamespace(price=39.99, retail_price=59.99, recorded_at=now - timedelta(days=2)),
        SimpleNamespace(price=29.99, retail_price=59.99, recorded_at=now - timedelta(days=1)),
        SimpleNamespace(price=19.99, retail_price=59.99, recorded_at=now),
    ]

    stats = calculate_game_stats(deals, history_records=history)
    assert stats["min_price"] == 19.99
    assert stats["max_price"] == 59.99
    assert stats["median_price"] == 24.99
    assert stats["avg_price"] == 24.99
    assert stats["store_count"] == 3
    assert stats["best_store"] == "Steam"
    assert stats["max_discount"] > 66.0
    assert stats["historical_min"] == 19.99
    assert stats["price_trend"] == "dropping"
    assert stats["data_points_count"] == 3


def test_calculate_game_stats_rising_trend():
    now = datetime.now(timezone.utc)
    history = [
        SimpleNamespace(price=10.00, retail_price=40.00, recorded_at=now - timedelta(days=1)),
        SimpleNamespace(price=25.00, retail_price=40.00, recorded_at=now),
    ]
    stats = calculate_game_stats([], history_records=history)
    assert stats["price_trend"] == "rising"
    assert stats["historical_min"] == 10.0
    assert stats["historical_avg"] == 17.5


def test_calculate_wishlist_summary():
    items = [
        SimpleNamespace(game_id=1, target_price=20.0, notify_active=True),
        SimpleNamespace(game_id=2, target_price=10.0, notify_active=False),
    ]
    latest_prices = {1: 15.0, 2: 18.0}
    summary = calculate_wishlist_summary(items, latest_prices)
    assert summary["total_games"] == 2
    assert summary["active_alerts"] == 1
    assert summary["targets_met"] == 1
    assert summary["avg_target_price"] == 15.0
    assert summary["total_target_budget"] == 30.0
