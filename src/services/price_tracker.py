import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from src.database.models import Game, PriceHistory, GameCache


def get_cached_payload(
    db: Session,
    cache_key: str,
    max_age_seconds: Optional[int] = 1800,
) -> Optional[Any]:
    """Reads cached JSON payload from SQLite GameCache if present and fresh."""
    entry = db.query(GameCache).filter(GameCache.cache_key == cache_key).first()
    if not entry:
        return None

    if max_age_seconds is not None and entry.updated_at is not None:
        updated_at = entry.updated_at
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - updated_at > timedelta(seconds=max_age_seconds):
            return None

    try:
        return json.loads(entry.payload_json)
    except (ValueError, TypeError):
        return None


def set_cached_payload(db: Session, cache_key: str, payload: Any) -> None:
    """Upserts a JSON payload into SQLite GameCache."""
    try:
        serialized = json.dumps(payload)
    except (TypeError, ValueError):
        return

    entry = db.query(GameCache).filter(GameCache.cache_key == cache_key).first()
    if entry:
        entry.payload_json = serialized
        entry.updated_at = datetime.now(timezone.utc)
    else:
        entry = GameCache(cache_key=cache_key, payload_json=serialized)
        db.add(entry)
    db.commit()


def ensure_game(
    db: Session,
    external_id: str,
    title: str,
    thumb_url: str = "",
) -> Game:
    """Finds an existing Game row or creates one."""
    game = db.query(Game).filter(Game.external_id == str(external_id)).first()
    if not game:
        game = Game(
            external_id=str(external_id),
            title=title or f"Game #{external_id}",
            thumb_url=thumb_url or "",
        )
        db.add(game)
        db.commit()
        db.refresh(game)
    else:
        updated = False
        if title and not title.startswith("Game #") and game.title.startswith("Game #"):
            game.title = title
            updated = True
        if thumb_url and not game.thumb_url:
            game.thumb_url = thumb_url
            updated = True
        if updated:
            db.commit()
            db.refresh(game)
    return game


def record_price_snapshot(
    db: Session,
    external_id: str,
    title: str,
    thumb_url: str,
    deals: List[Dict[str, Any]],
    dedup_minutes: int = 15,
) -> Optional[Game]:
    """
    Persists the current lowest store offer to PriceHistory, deduplicating
    unchanged prices recorded within `dedup_minutes`.
    """
    if not deals:
        return None

    valid_deals = []
    for d in deals:
        try:
            p = float(d.get("price", 0))
            rp = float(d.get("retailPrice", p))
            valid_deals.append((p, rp, d))
        except (TypeError, ValueError):
            continue

    if not valid_deals:
        return None

    best_price, best_retail, best_deal = min(valid_deals, key=lambda x: x[0])
    game = ensure_game(db, external_id, title, thumb_url)

    latest = (
        db.query(PriceHistory)
        .filter(PriceHistory.game_id == game.id)
        .order_by(PriceHistory.recorded_at.desc())
        .first()
    )

    if latest and latest.recorded_at is not None:
        recorded_at = latest.recorded_at
        if recorded_at.tzinfo is None:
            recorded_at = recorded_at.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - recorded_at
        if age < timedelta(minutes=dedup_minutes) and abs(latest.price - best_price) < 0.01:
            return game

    store_id = str(best_deal.get("storeID", ""))
    store_name = best_deal.get("store_name") or f"Store {store_id}"

    snapshot = PriceHistory(
        game_id=game.id,
        store_id=store_id,
        store_name=store_name,
        price=round(best_price, 2),
        retail_price=round(best_retail, 2),
    )
    db.add(snapshot)
    db.commit()
    return game


def get_game_history(db: Session, external_id: str) -> List[PriceHistory]:
    """Returns chronological PriceHistory rows for a given CheapShark game ID."""
    game = db.query(Game).filter(Game.external_id == str(external_id)).first()
    if not game:
        return []
    return (
        db.query(PriceHistory)
        .filter(PriceHistory.game_id == game.id)
        .order_by(PriceHistory.recorded_at.asc())
        .all()
    )
