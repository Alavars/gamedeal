from fastapi import APIRouter, Query, HTTPException, status, Depends
from sqlalchemy.orm import Session
from src.database.connection import get_db
from src.database.models import Game
from src.services.cheapshark import cheapshark
from src.services.analytics import calculate_game_stats
from src.services.price_tracker import (
    get_cached_payload,
    set_cached_payload,
    record_price_snapshot,
    get_game_history,
)

router = APIRouter(prefix="/deals", tags=["deals"])


def _serialize_history(records):
    return [
        {
            "id": r.id,
            "store_id": r.store_id,
            "store_name": r.store_name,
            "price": r.price,
            "retail_price": r.retail_price,
            "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
        }
        for r in records
    ]


@router.get("/top")
async def get_top_deals(limit: int = 6, db: Session = Depends(get_db)):
    cache_key = f"top_deals:{limit}"
    try:
        deals = await cheapshark.get_top_deals(limit=limit)
        if deals:
            set_cached_payload(db, cache_key, deals)
            return {"deals": deals, "cached": False}

        cached = get_cached_payload(db, cache_key, max_age_seconds=None)
        if cached:
            return {"deals": cached, "cached": True}
        return {"deals": [], "cached": False}
    except Exception as e:
        cached = get_cached_payload(db, cache_key, max_age_seconds=None)
        if cached:
            return {"deals": cached, "cached": True}
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching top deals: {str(e)}",
        )


@router.get("/search")
async def search_deals(query: str = Query(""), db: Session = Depends(get_db)):
    cleaned = query.strip()
    if not cleaned or len(cleaned) < 3:
        return {"results": [], "message": "Query must be at least 3 characters long"}

    cache_key = f"search:{cleaned.lower()}"
    try:
        results = await cheapshark.search_games(title=cleaned)
        if results:
            set_cached_payload(db, cache_key, results)
            return {"results": results, "cached": False}

        cached = get_cached_payload(db, cache_key, max_age_seconds=None)
        if cached:
            return {"results": cached, "cached": True}
        return {"results": [], "cached": False}
    except Exception as e:
        cached = get_cached_payload(db, cache_key, max_age_seconds=None)
        if cached:
            return {"results": cached, "cached": True}
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching deals: {str(e)}",
        )


@router.get("/{game_id}/history")
async def get_price_history(game_id: str, db: Session = Depends(get_db)):
    """Returns locally recorded chronological price history and trend analytics for a game."""
    history_records = get_game_history(db, game_id)
    stats = calculate_game_stats([], history_records=history_records)
    return {
        "game_id": game_id,
        "count": len(history_records),
        "history": _serialize_history(history_records),
        "analytics": {
            "historical_min": stats["historical_min"],
            "historical_avg": stats["historical_avg"],
            "price_trend": stats["price_trend"],
            "data_points_count": stats["data_points_count"],
        },
    }


@router.get("/{game_id}")
async def get_game_details(game_id: str, db: Session = Depends(get_db)):
    cache_key = f"game_details:{game_id}"
    try:
        game_data = await cheapshark.get_game_details(game_id)
        deals = game_data.get("deals", [])
        info = game_data.get("info", {})

        if deals:
            set_cached_payload(db, cache_key, game_data)
            record_price_snapshot(
                db=db,
                external_id=game_id,
                title=info.get("title") or f"Game #{game_id}",
                thumb_url=info.get("thumb") or "",
                deals=deals,
            )
        else:
            cached = get_cached_payload(db, cache_key, max_age_seconds=None)
            if cached:
                game_data = cached
                info = game_data.setdefault("info", {})
                deals = game_data.get("deals", [])

        # Enrich from local database if available
        local_game = db.query(Game).filter(Game.external_id == game_id).first()
        if local_game:
            info = game_data.setdefault("info", {})
            if not info.get("title") or info.get("title", "").startswith("Game #"):
                info["title"] = local_game.title
            if local_game.thumb_url and not info.get("thumb"):
                info["thumb"] = local_game.thumb_url

        history_records = get_game_history(db, game_id)
        stats = calculate_game_stats(deals, history_records=history_records)
        return {
            "game_id": game_id,
            "game": game_data,
            "stats": stats,
            "history": _serialize_history(history_records),
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching details: {str(e)}",
        )
