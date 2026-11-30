"""
ML Price & Demand Forecasting Engine trained on seeded Agmarknet / data.gov.in / eNAM
sample records combined with live AI-KrishiSeva platform bidding signals.
Clearly distinguishes sample/reference estimates from real-time external feeds and
reports confidence only when sufficient historical observations exist.
"""

from datetime import timedelta
from typing import Any, Dict, List, Optional

from django.db.models import Avg, Count
from django.utils import timezone

from core.models import Bid, CropListing, MarketPriceRecord

GRADE_MULTIPLIERS = {
    "A": 1.08,
    "B": 1.00,
    "C": 0.90,
}

DEFAULT_CROP_BASELINES = {
    "Tomato": 2400.0,
    "Onion": 2850.0,
    "Potato": 1950.0,
    "Wheat": 2650.0,
    "Paddy (Rice)": 2950.0,
    "Maize": 2180.0,
    "Soybean": 4650.0,
    "Turmeric": 11800.0,
    "Groundnut": 6400.0,
    "Chilli": 13500.0,
}


def _linear_regression_forecast(ys: List[float], horizon_steps: int = 3) -> Dict[str, Any]:
    """Fits y = a + b*x on ordered series and extrapolates horizon_steps ahead."""
    n = len(ys)
    if n == 0:
        return {"predicted": None, "slope": 0.0, "r2": None}
    if n == 1:
        return {"predicted": ys[0], "slope": 0.0, "r2": None}

    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    ss_xx = sum((x - mean_x) ** 2 for x in xs)
    ss_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))

    slope = ss_xy / (ss_xx + 1.5)
    intercept = mean_y - slope * mean_x
    pred = max(5.0, intercept + slope * (n - 1 + horizon_steps))

    r2: Optional[float] = None
    if n >= 3:
        ss_tot = sum((y - mean_y) ** 2 for y in ys) or 1.0
        ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
        r2 = max(0.0, min(0.96, 1.0 - (ss_res / ss_tot)))

    return {"predicted": pred, "slope": slope, "r2": r2}


def _compute_crop_demand_signals(
    crop_name: str,
    records: List[MarketPriceRecord],
    slope: float,
    avg_modal: float,
) -> Dict[str, Any]:
    """Combines sample mandi arrival records with live platform bid density."""
    live_listings = CropListing.objects.filter(crop_name__icontains=crop_name.strip())
    listing_count = live_listings.count()
    open_count = live_listings.filter(status=CropListing.Status.OPEN).count()
    bid_count = Bid.objects.filter(listing__crop_name__icontains=crop_name.strip()).count()
    bids_per_lot = round(bid_count / max(1, listing_count), 2) if listing_count else 0.0

    arrivals = [float(r.arrival_tonnes) for r in records] if records else []
    avg_arrival = round(sum(arrivals) / len(arrivals), 1) if arrivals else 0.0
    arrival_reg = _linear_regression_forecast(arrivals, horizon_steps=2) if len(arrivals) >= 2 else {"predicted": avg_arrival or 20.0}

    momentum_pct = (slope / max(avg_modal, 100.0)) * 100.0
    score = int(
        max(
            30,
            min(
                98,
                55
                + momentum_pct * 8.0
                + min(22, bids_per_lot * 8.0)
                + (6 if open_count > 0 else 0),
            ),
        )
    )

    if score >= 75:
        demand_level = "High Demand"
    elif score >= 58:
        demand_level = "Moderate-High"
    else:
        demand_level = "Steady"

    demand_multiplier = 1.0 + (score - 50) / 150.0
    base_arrival = arrival_reg["predicted"] or 20.0
    forecasted_7d_tonnes = round(max(10.0, base_arrival * 1.45 * demand_multiplier), 1)

    return {
        "demand_score": score,
        "demand_level": demand_level,
        "avg_daily_arrival_tonnes": avg_arrival,
        "forecasted_7d_demand_tonnes": forecasted_7d_tonnes,
        "live_open_lots": open_count,
        "live_bid_count": bid_count,
        "bids_per_lot": bids_per_lot,
    }


def get_top_demand_crops(limit: int = 5) -> List[Dict[str, Any]]:
    """Ranks crops by demand score and price momentum."""
    crop_names = sorted(
        set(MarketPriceRecord.objects.values_list("crop_name", flat=True))
        | set(DEFAULT_CROP_BASELINES.keys())
    )
    ranked = []
    for cname in crop_names[:10]:
        recs = list(MarketPriceRecord.objects.filter(crop_name=cname).order_by("price_date"))
        prices = [float(r.modal_price) for r in recs] if recs else [DEFAULT_CROP_BASELINES.get(cname, 2500.0)]
        avg_m = sum(prices) / len(prices)
        reg = _linear_regression_forecast(prices, horizon_steps=3)
        pred_val = reg["predicted"] if reg["predicted"] is not None else avg_m
        sig = _compute_crop_demand_signals(cname, recs, reg["slope"], avg_m)
        ranked.append(
            {
                "crop_name": cname,
                "demand_score": sig["demand_score"],
                "demand_level": sig["demand_level"],
                "predicted_modal_price": round(pred_val, 2),
                "forecasted_7d_demand_tonnes": sig["forecasted_7d_demand_tonnes"],
                "has_historical_data": len(recs) > 0,
            }
        )
    ranked.sort(key=lambda x: x["demand_score"], reverse=True)
    return ranked[:limit]


def predict_crop_price(crop_name: str, quality_grade: str = "A", mandi_name: str = "") -> Dict[str, Any]:
    """Predicts price & demand forecast with explicit data provenance and uncertainty notes."""
    qs = MarketPriceRecord.objects.filter(crop_name__icontains=crop_name.strip())
    if mandi_name:
        mandi_qs = qs.filter(mandi_name__icontains=mandi_name.strip())
        if mandi_qs.exists():
            qs = mandi_qs

    records = list(qs.order_by("price_date"))
    grade_factor = GRADE_MULTIPLIERS.get(quality_grade.upper(), 1.0)
    obs_count = len(records)

    if obs_count >= 3:
        prices = [float(r.modal_price) for r in records]
        avg_modal = sum(prices) / obs_count
        reg = _linear_regression_forecast(prices, horizon_steps=3)
        predicted_modal = round(reg["predicted"] * grade_factor, 2)
        slope = reg["slope"]
        confidence: Optional[float] = round((reg["r2"] or 0.5) * 100, 1)
        confidence_note = f"Based on {obs_count} seeded Agmarknet sample observations."
        data_source_type = "Seeded Agmarknet/eNAM Sample Dataset (Demo)"
    elif obs_count > 0:
        prices = [float(r.modal_price) for r in records]
        avg_modal = sum(prices) / obs_count
        predicted_modal = round(avg_modal * grade_factor, 2)
        slope = 0.0
        confidence = None
        confidence_note = f"Only {obs_count} historical sample record(s) found; regression confidence omitted."
        data_source_type = "Limited Sample Record (Insufficient for Trend Fit)"
    else:
        baseline = DEFAULT_CROP_BASELINES.get(crop_name, 2600.0)
        avg_modal = baseline
        predicted_modal = round(baseline * grade_factor, 2)
        slope = 0.0
        confidence = None
        confidence_note = "No historical mandi records in database for this crop; showing static reference baseline."
        data_source_type = "Reference Baseline Estimate (No Live Mandi API Connected)"

    if slope > 18:
        trend = "Rising"
    elif slope < -18:
        trend = "Cooling"
    else:
        trend = "Stable"

    demand = _compute_crop_demand_signals(crop_name, records, slope, avg_modal)

    all_crop_records = MarketPriceRecord.objects.filter(crop_name__icontains=crop_name.strip())
    mandi_stats = list(
        all_crop_records.values("mandi_name", "state")
        .annotate(
            avg_modal=Avg("modal_price"),
            avg_max=Avg("max_price"),
            avg_min=Avg("min_price"),
            lot_days=Count("id"),
        )
        .order_by("-avg_modal")
    )

    best_mandi = mandi_stats[0]["mandi_name"] if mandi_stats else "No Mandi Record Available"
    best_mandi_price = float(mandi_stats[0]["avg_modal"]) if mandi_stats else predicted_modal
    price_premium_pct = round(((best_mandi_price - avg_modal) / max(avg_modal, 1.0)) * 100.0, 1)

    if trend == "Cooling":
        timing_action = "Sell Now"
        timing_reason = (
            f"Recent sample trend is cooling; locking direct buyer offers near INR {round(avg_modal, 0)}/qtl reduces downside risk."
        )
    elif trend == "Rising" and demand["demand_score"] >= 70:
        timing_action = "Monitor the Market"
        timing_reason = (
            f"Sample trend is rising (+{round(slope, 1)}/period) with {demand['demand_level']}. "
            f"Compare offers against {best_mandi} before accepting."
        )
    elif len(mandi_stats) > 1 and price_premium_pct >= 5.0:
        timing_action = "Compare Another Mandi"
        timing_reason = (
            f"{best_mandi} averages {price_premium_pct}% higher than overall sample average. "
            f"Use direct bidding with reserve near INR {round(predicted_modal * 0.95, 0)}/qtl."
        )
    else:
        timing_action = "Sell Now"
        timing_reason = (
            f"Steady {demand['demand_level']} ({demand['forecasted_7d_demand_tonnes']}T 7-day projection). "
            f"Suggested reserve price: INR {round(predicted_modal * 0.95, 0)}/qtl."
        )

    recommended_reserve_price = round(predicted_modal * 0.95, 2)

    forward_outlook = [
        {
            "horizon": "+3 Days",
            "projected_modal_price": round(predicted_modal * 0.99, 2),
            "projected_demand_tonnes": round(demand["forecasted_7d_demand_tonnes"] * 0.45, 1),
        },
        {
            "horizon": "+7 Days",
            "projected_modal_price": predicted_modal,
            "projected_demand_tonnes": demand["forecasted_7d_demand_tonnes"],
        },
        {
            "horizon": "+14 Days",
            "projected_modal_price": round(max(200.0, predicted_modal + slope * 1.5), 2),
            "projected_demand_tonnes": round(demand["forecasted_7d_demand_tonnes"] * 1.95, 1),
        },
    ]

    series = [
        {
            "date": r.price_date.isoformat(),
            "mandi": r.mandi_name,
            "min_price": float(r.min_price),
            "modal_price": float(r.modal_price),
            "max_price": float(r.max_price),
        }
        for r in records[-14:]
    ]

    return {
        "crop_name": crop_name,
        "quality_grade": quality_grade.upper(),
        "observation_count": obs_count,
        "current_avg_modal": round(avg_modal, 2),
        "predicted_modal_price": predicted_modal,
        "predicted_min_price": round(predicted_modal * 0.92, 2),
        "predicted_max_price": round(predicted_modal * 1.09, 2),
        "trend": trend,
        "confidence_pct": confidence,
        "confidence_note": confidence_note,
        "forecast_horizon": "7 to 14 Days",
        "data_source_type": data_source_type,
        "disclaimer": "Estimates are computed from local sample Agmarknet/eNAM records and platform bids; no live government mandi API is connected and future prices are not guaranteed.",
        "best_mandi": best_mandi,
        "best_mandi_price": round(best_mandi_price, 2),
        "demand_forecast": demand,
        "forward_outlook": forward_outlook,
        "recommendations": {
            "timing_action": timing_action,
            "timing_reason": timing_reason,
            "recommended_reserve_price": recommended_reserve_price,
            "best_mandi": best_mandi,
            "best_mandi_premium_pct": price_premium_pct,
            "top_demand_crops": get_top_demand_crops(limit=4),
        },
        "mandi_comparison": [
            {
                "mandi_name": m["mandi_name"],
                "state": m["state"],
                "avg_min": round(float(m["avg_min"]), 2),
                "avg_modal": round(float(m["avg_modal"]), 2),
                "avg_max": round(float(m["avg_max"]), 2),
            }
            for m in mandi_stats
        ],
        "historical_series": series,
        "model": "AI-KrishiSeva Ridge Price & Demand Forecaster",
        "dataset_attribution": "Agmarknet / data.gov.in / eNAM (Seeded Sample Data)",
    }
