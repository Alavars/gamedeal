import pandas as pd
from typing import List, Dict, Optional, Any


def calculate_game_stats(
    deals: List[Dict],
    history_records: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """
    Computes market statistics across storefronts and historical price trends
    using pandas DataFrames.
    """
    empty_stats: Dict[str, Any] = {
        "min_price": 0.0,
        "max_price": 0.0,
        "avg_price": 0.0,
        "median_price": 0.0,
        "price_std_dev": 0.0,
        "avg_discount": 0.0,
        "max_discount": 0.0,
        "max_savings_pct": 0.0,
        "store_count": 0,
        "best_store": None,
        "historical_min": None,
        "historical_avg": None,
        "price_trend": "stable",
        "data_points_count": 0,
    }

    result = dict(empty_stats)

    if deals:
        df = pd.DataFrame(deals)
        if "price" in df.columns and "retailPrice" in df.columns:
            df["price"] = pd.to_numeric(df["price"], errors="coerce")
            df["retailPrice"] = pd.to_numeric(df["retailPrice"], errors="coerce")
            df = df.dropna(subset=["price", "retailPrice"])

            if not df.empty:
                mask = df["retailPrice"] > 0
                df["discount"] = 0.0
                df.loc[mask, "discount"] = (
                    (df.loc[mask, "retailPrice"] - df.loc[mask, "price"])
                    / df.loc[mask, "retailPrice"]
                ) * 100.0
                df["discount"] = df["discount"].clip(lower=0.0, upper=100.0)

                best_idx = df["price"].idxmin()
                best_row = df.loc[best_idx]
                best_store = (
                    best_row.get("store_name")
                    or (f"Store {best_row.get('storeID')}" if best_row.get("storeID") else None)
                )

                std_val = float(df["price"].std(ddof=0)) if len(df) > 1 else 0.0

                result.update({
                    "min_price": round(float(df["price"].min()), 2),
                    "max_price": round(float(df["retailPrice"].max()), 2),
                    "avg_price": round(float(df["price"].mean()), 2),
                    "median_price": round(float(df["price"].median()), 2),
                    "price_std_dev": round(std_val, 2),
                    "avg_discount": round(float(df["discount"].mean()), 2),
                    "max_discount": round(float(df["discount"].max()), 2),
                    "max_savings_pct": round(float(df["discount"].max()), 2),
                    "store_count": int(len(df)),
                    "best_store": best_store,
                })

    if history_records:
        hist_rows = [
            {
                "price": float(r.price),
                "retail_price": float(r.retail_price),
                "recorded_at": r.recorded_at,
            }
            for r in history_records
            if getattr(r, "price", None) is not None
        ]
        if hist_rows:
            hdf = pd.DataFrame(hist_rows)
            hdf = hdf.sort_values("recorded_at")
            hist_min = float(hdf["price"].min())
            hist_avg = float(hdf["price"].mean())

            trend = "stable"
            if len(hdf) >= 2:
                first_price = float(hdf["price"].iloc[0])
                latest_price = float(hdf["price"].iloc[-1])
                delta = latest_price - first_price
                if delta < -0.05:
                    trend = "dropping"
                elif delta > 0.05:
                    trend = "rising"

            result.update({
                "historical_min": round(hist_min, 2),
                "historical_avg": round(hist_avg, 2),
                "price_trend": trend,
                "data_points_count": int(len(hdf)),
            })

    return result


def calculate_wishlist_summary(
    wishlist_items: List[Any],
    latest_prices: Dict[int, float],
) -> Dict[str, Any]:
    """
    Aggregates user wishlist targets against latest recorded market prices using pandas.
    """
    if not wishlist_items:
        return {
            "total_games": 0,
            "active_alerts": 0,
            "targets_met": 0,
            "avg_target_price": 0.0,
            "total_target_budget": 0.0,
        }

    rows = []
    for item in wishlist_items:
        current_price = latest_prices.get(item.game_id)
        target = item.target_price
        met = bool(
            current_price is not None and target is not None and current_price <= target
        )
        rows.append({
            "notify_active": bool(item.notify_active),
            "target_price": float(target) if target is not None else None,
            "target_met": met,
        })

    df = pd.DataFrame(rows)
    valid_targets = df["target_price"].dropna()

    return {
        "total_games": int(len(df)),
        "active_alerts": int(df["notify_active"].sum()),
        "targets_met": int(df["target_met"].sum()),
        "avg_target_price": round(float(valid_targets.mean()), 2) if not valid_targets.empty else 0.0,
        "total_target_budget": round(float(valid_targets.sum()), 2) if not valid_targets.empty else 0.0,
    }
