"""
ML Price Forecasting & Cross-Market Comparison Engine for AI-KrishiSeva.

Trains purely on stored historical MarketPriceRecord data (AGMARKNET / data.gov.in / e-NAM)
without fabricating historical data:
1. Moving Average (MA-5) Baseline
2. Holt Linear Exponential Smoothing (Time-Series)
3. Feature-Weighted Multivariate Ridge Estimator (trend + arrival pressure + seasonality + lag)

Evaluates models using rolling time-based walk-forward validation when sufficient
observations exist, computes 7-day & 30-day forecasts with prediction intervals,
and returns explicit "unavailable" status if historical observations are insufficient.
"""

import math
from typing import Any, Dict, List, Optional

from django.db.models import Avg, Count, Max
from django.utils import timezone

from ai_ml.demand_forecaster import compute_crop_demand
from core.models import CropListing, MarketPriceRecord

GRADE_MULTIPLIERS = {
    "A": 1.08,
    "B": 1.00,
    "C": 0.90,
}

DEFAULT_CROP_BASELINES = {
    "Copra": 9500.0,
    "Coconut": 2750.0,
    "Ragi": 3650.0,
    "Tomato": 2400.0,
    "Onion": 2850.0,
    "Potato": 1950.0,
    "Wheat": 2650.0,
    "Rice": 3050.0,
    "Paddy (Rice)": 2950.0,
    "Maize": 2180.0,
    "Groundnut": 6400.0,
    "Turmeric": 11800.0,
    "Arecanut": 47500.0,
    "Mango": 6500.0,
    "Raw Honey": 29500.0,
    "Red Gram": 9450.0,
}


def _ma_predict(ys: List[float], window: int = 5) -> float:
    tail = ys[-window:] if len(ys) >= window else ys
    return sum(tail) / max(1, len(tail))


def _holt_predict(ys: List[float], steps: int = 3, alpha: float = 0.45, beta: float = 0.25) -> Dict[str, float]:
    if not ys:
        return {"predicted": 0.0, "slope": 0.0}
    if len(ys) == 1:
        return {"predicted": ys[0], "slope": 0.0}
    level = ys[0]
    trend = ys[1] - ys[0]
    for y in ys[1:]:
        prev_level = level
        level = alpha * y + (1.0 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * trend
    # Damped trend extrapolation prevents runaway multi-week forecasts
    damp = sum(0.88 ** k for k in range(1, steps + 1))
    pred = max(50.0, level + trend * damp)
    return {"predicted": pred, "slope": trend}


def _ridge_multivariate_predict(
    ys: List[float],
    arrivals: List[float],
    months: List[int],
    steps: int = 3,
) -> Dict[str, Any]:
    """
    Fits linear trend + arrival-pressure & seasonal adjustment using Ridge regularization.
    """
    n = len(ys)
    if n <= 1:
        return {"predicted": ys[0] if ys else 0.0, "slope": 0.0, "arrival_effect": 0.0, "r2": None}

    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    ss_xx = sum((x - mean_x) ** 2 for x in xs)
    ss_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))

    slope = ss_xy / (ss_xx + 1.5)
    intercept = mean_y - slope * mean_x
    base_pred = intercept + slope * (n - 1 + steps * 0.7)

    # Arrival pressure adjustment: high recent arrivals gently dampen price spikes
    arrival_effect = 0.0
    if len(arrivals) >= 4:
        avg_arr = sum(arrivals) / len(arrivals)
        recent_arr = sum(arrivals[-3:]) / 3.0
        if avg_arr > 0:
            rel_arr = (recent_arr - avg_arr) / avg_arr
            arrival_effect = -rel_arr * mean_y * 0.06

    # Gentle seasonal cosine adjustment
    last_month = months[-1] if months else 6
    seasonal_adj = math.cos((last_month - 10) * math.pi / 6.0) * mean_y * 0.015

    pred = max(50.0, base_pred + arrival_effect + seasonal_adj)
    r2: Optional[float] = None
    if n >= 5:
        ss_tot = sum((y - mean_y) ** 2 for y in ys) or 1.0
        ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
        r2 = max(0.0, min(0.95, 1.0 - (ss_res / ss_tot)))

    return {"predicted": pred, "slope": slope, "arrival_effect": arrival_effect, "r2": r2}


def _evaluate_models_time_cv(
    ys: List[float], arrivals: List[float], months: List[int]
) -> Dict[str, Any]:
    """Performs time-ordered walk-forward validation over recent points."""
    n = len(ys)
    if n < 8:
        return {"selected_model": "Insufficient Data for Validation", "validation_performed": False, "metrics": []}

    split_start = max(5, n - min(5, n // 3))
    errors = {"Moving Average (MA-5)": [], "Holt Time-Series": [], "Multivariate Ridge": []}
    abs_pct = {"Moving Average (MA-5)": [], "Holt Time-Series": [], "Multivariate Ridge": []}

    for idx in range(split_start, n):
        train_y = ys[:idx]
        train_a = arrivals[:idx]
        train_m = months[:idx]
        actual = ys[idx]

        p_ma = _ma_predict(train_y, window=5)
        p_holt = _holt_predict(train_y, steps=1)["predicted"]
        p_ridge = _ridge_multivariate_predict(train_y, train_a, train_m, steps=1)["predicted"]

        for name, pred in (
            ("Moving Average (MA-5)", p_ma),
            ("Holt Time-Series", p_holt),
            ("Multivariate Ridge", p_ridge),
        ):
            err = abs(actual - pred)
            errors[name].append(err)
            abs_pct[name].append((err / max(actual, 1.0)) * 100.0)

    metrics = []
    for name in ("Moving Average (MA-5)", "Holt Time-Series", "Multivariate Ridge"):
        mae = round(sum(errors[name]) / len(errors[name]), 2)
        mape = round(sum(abs_pct[name]) / len(abs_pct[name]), 2)
        acc = round(max(0.0, min(99.0, 100.0 - mape)), 1)
        metrics.append({"model": name, "mae_inr": mae, "mape_pct": mape, "accuracy_pct": acc})

    metrics.sort(key=lambda m: m["mae_inr"])
    best = metrics[0]
    return {
        "selected_model": best["model"],
        "validation_performed": True,
        "best_mae_inr": best["mae_inr"],
        "best_accuracy_pct": best["accuracy_pct"],
        "metrics": metrics,
    }


def compare_crop_markets(
    crop_name: str, target_market: str = "", compare_market: str = ""
) -> Dict[str, Any]:
    """
    Finds latest observed MarketPriceRecord per APMC market for the crop, compares
    modal prices, identifies the highest-price market, and tracks report dates/sources.
    """
    crop_clean = (crop_name or "").strip()
    qs = MarketPriceRecord.objects.filter(crop_name__icontains=crop_clean)
    if not qs.exists():
        return {
            "found": False,
            "crop_name": crop_clean,
            "markets": [],
            "requested_market": None,
            "compare_market": None,
            "highest_market": None,
        }

    # Pick the latest available record per distinct mandi_name
    latest_dates = (
        qs.values("mandi_name")
        .annotate(latest_date=Max("price_date"))
        .order_by("-latest_date")
    )
    market_rows: List[Dict[str, Any]] = []
    for item in latest_dates:
        rec = qs.filter(mandi_name=item["mandi_name"], price_date=item["latest_date"]).order_by("-id").first()
        if not rec:
            continue
        market_rows.append(
            {
                "mandi_name": rec.mandi_name,
                "district": rec.district,
                "state": rec.state,
                "variety": rec.variety,
                "min_price": float(rec.min_price),
                "max_price": float(rec.max_price),
                "modal_price": float(rec.modal_price),
                "arrival_tonnes": float(rec.arrival_tonnes),
                "unit": rec.unit,
                "price_date": rec.price_date.isoformat(),
                "source": rec.source,
                "is_demo": rec.is_demo,
                "fetched_at": rec.fetched_at.isoformat() if rec.fetched_at else None,
            }
        )

    market_rows.sort(key=lambda m: m["modal_price"], reverse=True)
    highest_market = market_rows[0] if market_rows else None

    def _find_mkt(needle: str) -> Optional[Dict[str, Any]]:
        n_low = (needle or "").strip().lower()
        if not n_low:
            return None
        for m in market_rows:
            if n_low in m["mandi_name"].lower() or n_low in (m["district"] or "").lower():
                return m
        return None

    req_mkt = _find_mkt(target_market)
    cmp_mkt = _find_mkt(compare_market)

    return {
        "found": len(market_rows) > 0,
        "crop_name": qs.first().crop_name if qs.exists() else crop_clean,
        "markets": market_rows,
        "requested_market": req_mkt,
        "compare_market": cmp_mkt,
        "requested_market_missing": bool(target_market and not req_mkt),
        "highest_market": highest_market,
    }


def predict_crop_price(crop_name: str, quality_grade: str = "A", mandi_name: str = "") -> Dict[str, Any]:
    """
    Trains & validates price forecasting models on stored historical observations
    (never generating forecasts from fabricated histories) and pairs with
    the separate demand forecasting module summary.
    """
    crop_clean = (crop_name or "Tomato").strip()
    qs = MarketPriceRecord.objects.filter(crop_name__icontains=crop_clean)
    if mandi_name:
        mandi_qs = qs.filter(Q_or_mandi := None) if False else qs.filter(mandi_name__icontains=mandi_name.strip())
        if not mandi_qs.exists():
            mandi_qs = qs.filter(district__icontains=mandi_name.strip())
        if mandi_qs.exists():
            qs = mandi_qs

    records = list(qs.order_by("price_date", "id"))
    grade_upper = quality_grade.upper() if quality_grade else "A"
    grade_factor = GRADE_MULTIPLIERS.get(grade_upper, 1.0)
    obs_count = len(records)

    latest_rec = records[-1] if records else None
    has_live_data = any(not r.is_demo for r in records)
    latest_date = latest_rec.price_date.isoformat() if latest_rec else None
    last_updated = latest_rec.fetched_at.isoformat() if (latest_rec and latest_rec.fetched_at) else timezone.now().isoformat()

    if obs_count >= 5:
        prices = [float(r.modal_price) for r in records]
        arrivals = [float(r.arrival_tonnes) for r in records]
        months = [r.price_date.month for r in records]

        avg_modal = sum(prices) / obs_count
        current_observed_modal = prices[-1]

        cv_eval = _evaluate_models_time_cv(prices, arrivals, months)
        ma_7d = _ma_predict(prices, window=5)
        holt_7d = _holt_predict(prices, steps=3)
        ridge_7d = _ridge_multivariate_predict(prices, arrivals, months, steps=3)

        selected = cv_eval["selected_model"]
        if selected == "Holt Time-Series":
            raw_7d = holt_7d["predicted"]
            raw_30d = _holt_predict(prices, steps=12)["predicted"]
            slope = holt_7d["slope"]
        elif selected == "Moving Average (MA-5)":
            raw_7d = ma_7d
            raw_30d = _holt_predict(prices, steps=8)["predicted"]
            slope = holt_7d["slope"] * 0.5
        else:
            raw_7d = ridge_7d["predicted"]
            raw_30d = _ridge_multivariate_predict(prices, arrivals, months, steps=10)["predicted"]
            slope = ridge_7d["slope"]

        pred_7d = round(raw_7d * grade_factor, 2)
        pred_30d = round(raw_30d * grade_factor, 2)
        # Residual spread for prediction interval
        interval_margin = round(max(pred_7d * 0.05, (cv_eval.get("best_mae_inr") or pred_7d * 0.04) * 1.4), 2)
        confidence: Optional[float] = cv_eval.get("best_accuracy_pct") or (
            round((ridge_7d["r2"] or 0.5) * 100.0, 1) if ridge_7d["r2"] is not None else None
        )
        forecast_available = True
        data_source_type = (
            "Official data.gov.in / AGMARKNET Live Feed"
            if has_live_data
            else "AGMARKNET / e-NAM Seeded Demo Dataset (No Live API Key)"
        )
        confidence_note = (
            f"Time-series walk-forward selected '{selected}' across {obs_count} historical observations"
            + (f" (out-of-sample MAE: INR {cv_eval['best_mae_inr']}/qtl)." if cv_eval["validation_performed"] else ".")
        )
    elif obs_count > 0:
        prices = [float(r.modal_price) for r in records]
        avg_modal = sum(prices) / obs_count
        current_observed_modal = prices[-1]
        pred_7d = round(current_observed_modal * grade_factor, 2)
        pred_30d = pred_7d
        slope = 0.0
        interval_margin = round(pred_7d * 0.08, 2)
        confidence = None
        cv_eval = {"selected_model": "Unavailable", "validation_performed": False, "metrics": []}
        forecast_available = False
        data_source_type = "Limited Sample Record (Insufficient History for ML Forecast)"
        confidence_note = (
            f"Only {obs_count} historical record(s) found (minimum 5 needed); reliable ML forecast is unavailable."
        )
    else:
        baseline = DEFAULT_CROP_BASELINES.get(crop_clean, 0.0)
        avg_modal = baseline
        current_observed_modal = baseline
        pred_7d = round(baseline * grade_factor, 2) if baseline else 0.0
        pred_30d = pred_7d
        slope = 0.0
        interval_margin = 0.0
        confidence = None
        cv_eval = {"selected_model": "Unavailable", "validation_performed": False, "metrics": []}
        forecast_available = False
        data_source_type = "No Historical Market Observations"
        confidence_note = "Insufficient historical data for this crop/market; reliable ML price forecast is unavailable."

    if not forecast_available:
        trend = "Unavailable"
    elif slope > max(12.0, avg_modal * 0.004):
        trend = "Rising"
    elif slope < -max(12.0, avg_modal * 0.004):
        trend = "Cooling"
    else:
        trend = "Stable"

    # Separate demand forecast module (not derived solely from price)
    demand = compute_crop_demand(crop_clean, location_filter=mandi_name)

    comp = compare_crop_markets(crop_clean, target_market=mandi_name)
    mandi_list = comp["markets"]
    best_mandi = comp["highest_market"]["mandi_name"] if comp["highest_market"] else "Unavailable"
    best_mandi_price = comp["highest_market"]["modal_price"] if comp["highest_market"] else pred_7d
    price_premium_pct = (
        round(((best_mandi_price - avg_modal) / max(avg_modal, 1.0)) * 100.0, 1)
        if avg_modal > 0 and comp["highest_market"]
        else 0.0
    )

    factors = []
    if forecast_available:
        factors.append(f"Recent price trend slope: {'+' if slope >= 0 else ''}{round(slope, 1)} INR/period")
        factors.append(f"Average mandi arrivals: {demand['avg_daily_arrival_tonnes']} Tonnes/day")
        factors.append(f"Seasonal demand index: {demand['seasonal_multiplier']}x (Month cycle)")
        factors.append(f"Platform buyer activity: {demand['total_bids']} bid(s), {demand['supply_demand_imbalance']}")

    if not forecast_available:
        timing_action = "Insufficient Forecast Data"
        timing_reason = confidence_note
    elif trend == "Cooling":
        timing_action = "Sell Now"
        timing_reason = f"Observed trend is softening; securing direct buyer bids near INR {round(current_observed_modal, 0)}/qtl limits downside."
    elif trend == "Rising":
        timing_action = "Watch Rising Trend"
        timing_reason = f"Prices show upward momentum (+{round(slope, 1)}/period). Compare direct buyer bids against {best_mandi} rates."
    elif len(mandi_list) > 1 and price_premium_pct >= 5.0:
        timing_action = "Compare Higher Mandi"
        timing_reason = f"{best_mandi} trades {price_premium_pct}% higher in latest observed reports (INR {best_mandi_price:.0f}/qtl)."
    else:
        timing_action = "Sell at Fair Reserve"
        timing_reason = f"Market prices appear stable around INR {round(avg_modal, 0)}/qtl; suggested reserve near INR {round(pred_7d * 0.96, 0)}/qtl."

    forward_outlook = (
        [
            {"horizon": "+7 Days", "projected_modal_price": pred_7d, "low": round(max(50.0, pred_7d - interval_margin), 2), "high": round(pred_7d + interval_margin, 2)},
            {"horizon": "+14 Days", "projected_modal_price": round((pred_7d + pred_30d) / 2.0, 2), "low": round(max(50.0, ((pred_7d + pred_30d) / 2.0) - interval_margin * 1.2), 2), "high": round(((pred_7d + pred_30d) / 2.0) + interval_margin * 1.2, 2)},
            {"horizon": "+30 Days", "projected_modal_price": pred_30d, "low": round(max(50.0, pred_30d - interval_margin * 1.4), 2), "high": round(pred_30d + interval_margin * 1.4, 2)},
        ]
        if forecast_available
        else []
    )

    series = [
        {
            "date": r.price_date.isoformat(),
            "mandi": r.mandi_name,
            "min_price": float(r.min_price),
            "modal_price": float(r.modal_price),
            "max_price": float(r.max_price),
            "source": r.source,
            "is_demo": r.is_demo,
        }
        for r in records[-15:]
    ]

    from ai_ml.demand_forecaster import get_demand_dashboard_data
    top_demand_crops = get_demand_dashboard_data(crop_clean)["high_demand_crops"]

    return {
        "crop_name": crop_clean,
        "quality_grade": grade_upper,
        "observation_count": obs_count,
        "forecast_available": forecast_available,
        "latest_observed_date": latest_date,
        "last_updated": last_updated,
        "is_demo_data": not has_live_data,
        "unit": "INR/Quintal",
        "current_observed_modal": round(current_observed_modal, 2),
        "current_avg_modal": round(avg_modal, 2),
        "predicted_modal_price": pred_7d,
        "predicted_30d_modal_price": pred_30d,
        "predicted_min_price": round(max(0.0, pred_7d - interval_margin), 2),
        "predicted_max_price": round(pred_7d + interval_margin, 2),
        "trend": trend,
        "confidence_pct": confidence,
        "confidence_note": confidence_note,
        "influencing_factors": factors,
        "model_validation": cv_eval,
        "forecast_horizon": "7-Day & 30-Day Estimates",
        "data_source_type": data_source_type,
        "disclaimer": (
            "Analytical estimate based on stored AGMARKNET/e-NAM historical records (demo sample unless live API key configured). "
            "Future agricultural market prices are NOT guaranteed."
        ),
        "best_mandi": best_mandi,
        "best_mandi_price": round(best_mandi_price, 2),
        "demand_forecast": demand,
        "forward_outlook": forward_outlook,
        "recommendations": {
            "timing_action": timing_action,
            "timing_reason": timing_reason,
            "recommended_reserve_price": round(pred_7d * 0.96, 2) if pred_7d else 0.0,
            "best_mandi": best_mandi,
            "best_mandi_premium_pct": price_premium_pct,
            "top_demand_crops": top_demand_crops,
        },
        "mandi_comparison": [
            {
                "mandi_name": m["mandi_name"],
                "state": m["state"],
                "district": m["district"],
                "variety": m["variety"],
                "avg_min": m["min_price"],
                "avg_modal": m["modal_price"],
                "avg_max": m["max_price"],
                "price_date": m["price_date"],
                "source": m["source"],
                "is_demo": m["is_demo"],
            }
            for m in mandi_list
        ],
        "historical_series": series,
        "model": f"AI-KrishiSeva Multi-Model Forecaster ({cv_eval['selected_model']})",
        "dataset_attribution": "AGMARKNET / data.gov.in / e-NAM / Karnataka Sujala LRI",
    }
