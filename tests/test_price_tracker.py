from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from src.database.connection import Base
from src.services.price_tracker import (
    get_cached_payload,
    set_cached_payload,
    record_price_snapshot,
    get_game_history,
)


def _create_memory_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return Session()


def test_sqlite_game_cache_roundtrip():
    db = _create_memory_session()
    try:
        payload = {"deals": [{"gameID": "101", "title": "Hollow Knight"}]}
        set_cached_payload(db, "top_deals:6", payload)
        loaded = get_cached_payload(db, "top_deals:6", max_age_seconds=3600)
        assert loaded == payload

        # Overwrite existing cache key
        updated = {"deals": [{"gameID": "102", "title": "Celeste"}]}
        set_cached_payload(db, "top_deals:6", updated)
        assert get_cached_payload(db, "top_deals:6", max_age_seconds=None) == updated
    finally:
        db.close()


def test_price_snapshot_dedup_and_price_change():
    db = _create_memory_session()
    try:
        deals_initial = [
            {"storeID": "1", "store_name": "Steam", "price": "14.99", "retailPrice": "29.99"},
            {"storeID": "7", "store_name": "GOG", "price": "19.99", "retailPrice": "29.99"},
        ]
        record_price_snapshot(db, "42", "Hades", "https://example.com/hades.jpg", deals_initial)
        # Immediate duplicate call at same price should be deduplicated
        record_price_snapshot(db, "42", "Hades", "https://example.com/hades.jpg", deals_initial)

        history = get_game_history(db, "42")
        assert len(history) == 1
        assert history[0].price == 14.99
        assert history[0].store_name == "Steam"

        # New lower price should append a second snapshot
        deals_dropped = [
            {"storeID": "7", "store_name": "GOG", "price": "9.99", "retailPrice": "29.99"},
        ]
        record_price_snapshot(db, "42", "Hades", "https://example.com/hades.jpg", deals_dropped)
        history_after = get_game_history(db, "42")
        assert len(history_after) == 2
        assert history_after[-1].price == 9.99
        assert history_after[-1].store_name == "GOG"
    finally:
        db.close()
