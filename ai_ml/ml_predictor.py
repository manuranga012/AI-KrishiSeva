"""
ML Price Forecasting & Cross-Market Comparison Engine for AI-KrishiSeva.

Trains purely on stored historical MarketPriceRecord data (AGMARKNET / data.gov.in)
with strict separation between verified LIVE DATA (is_demo=False) and DEMO DATA
(is_demo=True). Never mixes live and demo rows, and never fabricates predictions when
historical observations are insufficient or live data is unavailable.
"""

import math
import os
from typing import Any, Dict, List, Optional, Tuple

from django.conf import settings
from django.db.models import Max
from django.utils import timezone

from ai_ml.demand_forecaster import compute_crop_demand, resolve_market_mode
from core.models import MarketPriceRecord, MarketSyncLog

GRADE_MULTIPLIERS = {
    "A": 1.08,
    "B": 1.00,
    "C": 0.90,
}

# Used strictly as optional farmer listing-reserve suggestion in parse_voice_listing, NEVER in forecasting.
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
    damp = sum(0.88 ** k for k in range(1, steps + 1))
    pred = max(50.0, level + trend * damp)
    return {"predicted": pred, "slope": trend}


def _ridge_multivariate_predict(
    ys: List[float],
    arrivals: List[Optional[float]],
    months: List[int],
    steps: int = 3,
) -> Dict[str, Any]:
    """Fits linear trend + arrival-pressure (only when reported) & seasonal adjustment."""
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

    reported_arrivals = [a for a in arrivals if a is not None and a >= 0]
    arrival_effect = 0.0
    if len(reported_arrivals) >= 4:
        avg_arr = sum(reported_arrivals) / len(reported_arrivals)
        recent_arr = sum(reported_arrivals[-3:]) / 3.0
        if avg_arr > 0:
            rel_arr = (recent_arr - avg_arr) / avg_arr
            arrival_effect = -rel_arr * mean_y * 0.06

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
    ys: List[float], arrivals: List[Optional[float]], months: List[int]
) -> Dict[str, Any]:
    """Performs time-ordered walk-forward validation over recent historical points."""
    n = len(ys)
    if n < 8:
        return {"selected_model": "Insufficient Data for Validation", "validation_performed": False, "metrics": []}

    split_start = max(5, n - min(5, n // 3))
    errors: Dict[str, List[float]] = {"Moving Average (MA-5)": [], "Holt Time-Series": [], "Multivariate Ridge": []}
    abs_pct: Dict[str, List[float]] = {"Moving Average (MA-5)": [], "Holt Time-Series": [], "Multivariate Ridge": []}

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


def _apply_market_filters(qs, state: str = "", district: str = "", mandi_name: str = ""):
    if state:
        qs = qs.filter(state__icontains=state.strip())
    if district:
        qs = qs.filter(district__icontains=district.strip())
    if mandi_name:
        needle = mandi_name.strip()
        m_qs = qs.filter(mandi_name__icontains=needle)
        if not m_qs.exists():
            m_qs = qs.filter(district__icontains=needle)
        qs = m_qs
    return qs


def _get_sync_diagnostic() -> Dict[str, Any]:
    api_key = (os.environ.get("DATA_GOV_IN_API_KEY", "").strip() or getattr(settings, "DATA_GOV_IN_API_KEY", "")).strip()
    last_log = MarketSyncLog.objects.order_by("-started_at").first()
    return {
        "api_key_configured": bool(api_key),
        "last_sync_status": last_log.status if last_log else "never_run",
        "last_sync_message": last_log.message if last_log else (
            "Live AGMARKNET API has not been synchronized yet. Configure DATA_GOV_IN_API_KEY and run Market Sync."
            if not api_key
            else "Click Sync Official Markets or run `python manage.py sync_market_prices` to fetch live data."
        ),
        "last_sync_at": (
            (last_log.completed_at or last_log.started_at).isoformat() if last_log else None
        ),
    }


def compare_crop_markets(
    crop_name: str,
    target_market: str = "",
    compare_market: str = "",
    state: str = "",
    district: str = "",
    mode: str = "auto",
) -> Dict[str, Any]:
    """
    Finds latest observed MarketPriceRecord per APMC market strictly within the selected
    data mode (live vs demo), compares modal prices, identifies the highest-price market,
    and preserves report dates, district, source, and last update timestamps.
    """
    active_mode, is_demo_filter, live_exists = resolve_market_mode(mode)
    crop_clean = (crop_name or "").strip()
    base_qs = MarketPriceRecord.objects.filter(is_demo=is_demo_filter)
    qs = base_qs.filter(crop_name__icontains=crop_clean) if crop_clean else base_qs
    qs = _apply_market_filters(qs, state=state, district=district, mandi_name="")

    if not qs.exists():
        return {
            "found": False,
            "crop_name": crop_clean,
            "active_mode": active_mode,
            "is_demo_data": is_demo_filter,
            "live_records_available": live_exists,
            "markets": [],
            "requested_market": None,
            "compare_market": None,
            "requested_market_missing": bool(target_market),
            "highest_market": None,
            "latest_fetched_at": None,
        }

    latest_dates = (
        qs.values("mandi_name")
        .annotate(latest_date=Max("price_date"))
        .order_by("-latest_date")
    )
    market_rows: List[Dict[str, Any]] = []
    for item in latest_dates:
        rec = qs.filter(mandi_name=item["mandi_name"], price_date=item["latest_date"]).order_by("-fetched_at", "-id").first()
        if not rec:
            continue
        market_rows.append(
            {
                "mandi_name": rec.mandi_name,
                "district": rec.district,
                "state": rec.state,
                "variety": rec.variety,
                "grade": rec.grade,
                "min_price": float(rec.min_price),
                "max_price": float(rec.max_price),
                "modal_price": float(rec.modal_price),
                "arrival_tonnes": float(rec.arrival_tonnes) if rec.arrival_tonnes is not None else None,
                "unit": rec.unit,
                "price_date": rec.price_date.isoformat(),
                "source": rec.source,
                "is_demo": rec.is_demo,
                "fetched_at": rec.fetched_at.isoformat() if rec.fetched_at else None,
            }
        )

    market_rows.sort(key=lambda m: m["modal_price"], reverse=True)
    highest_market = market_rows[0] if market_rows else None
    latest_fetched_at = max((m["fetched_at"] for m in market_rows if m["fetched_at"]), default=None)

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
        "active_mode": active_mode,
        "is_demo_data": is_demo_filter,
        "live_records_available": live_exists,
        "markets": market_rows,
        "requested_market": req_mkt,
        "compare_market": cmp_mkt,
        "requested_market_missing": bool(target_market and not req_mkt),
        "highest_market": highest_market,
        "latest_fetched_at": latest_fetched_at,
    }


def predict_crop_price(
    crop_name: str,
    quality_grade: str = "A",
    mandi_name: str = "",
    state: str = "",
    district: str = "",
    mode: str = "auto",
) -> Dict[str, Any]:
    """
    Trains & validates price forecasting models strictly on stored historical observations
    within the active mode (live AGMARKNET vs demo sample), never mixing records or inventing
    prices when observations are absent or live API data is unavailable.
    """
    active_mode, is_demo_filter, live_exists = resolve_market_mode(mode)
    crop_clean = (crop_name or "Tomato").strip()
    mode_qs = MarketPriceRecord.objects.filter(is_demo=is_demo_filter)
    sync_diag = _get_sync_diagnostic()

    filter_options = {
        "crops": sorted(set(mode_qs.values_list("crop_name", flat=True))),
        "states": sorted(s for s in set(mode_qs.values_list("state", flat=True)) if s),
        "districts": sorted(
            d for d in set(
                (mode_qs.filter(state__icontains=state) if state else mode_qs).values_list("district", flat=True)
            )
            if d
        ),
        "markets": sorted(
            m for m in set(
                (
                    mode_qs.filter(state__icontains=state) if state else mode_qs
                ).filter(
                    **({"district__icontains": district} if district else {})
                ).values_list("mandi_name", flat=True)
            )
            if m
        ),
    }

    qs = mode_qs.filter(crop_name__icontains=crop_clean) if crop_clean else mode_qs
    qs = _apply_market_filters(qs, state=state, district=district, mandi_name=mandi_name)
    records = list(qs.order_by("price_date", "id"))
    grade_upper = quality_grade.upper() if quality_grade else "A"
    grade_factor = GRADE_MULTIPLIERS.get(grade_upper, 1.0)
    obs_count = len(records)

    latest_rec = records[-1] if records else None
    latest_date = latest_rec.price_date.isoformat() if latest_rec else None
    last_updated = (
        latest_rec.fetched_at.isoformat()
        if (latest_rec and latest_rec.fetched_at)
        else sync_diag.get("last_sync_at")
    )
    live_unavailable = active_mode == "live" and not live_exists

    if obs_count >= 5:
        prices = [float(r.modal_price) for r in records]
        arrivals = [float(r.arrival_tonnes) if r.arrival_tonnes is not None else None for r in records]
        months = [r.price_date.month for r in records]

        avg_modal = sum(prices) / obs_count
        current_observed_modal: Optional[float] = round(prices[-1], 2)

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

        pred_7d: Optional[float] = round(raw_7d * grade_factor, 2)
        pred_30d: Optional[float] = round(raw_30d * grade_factor, 2)
        interval_margin = round(max(pred_7d * 0.05, (cv_eval.get("best_mae_inr") or pred_7d * 0.04) * 1.4), 2)
        confidence: Optional[float] = cv_eval.get("best_accuracy_pct") or (
            round((ridge_7d["r2"] or 0.5) * 100.0, 1) if ridge_7d["r2"] is not None else None
        )
        forecast_available = True
        data_source_type = (
            "Official data.gov.in / AGMARKNET Live Feed"
            if active_mode == "live"
            else "AGMARKNET Demo Sample Dataset (Switch to Live Mode when API key is configured)"
        )
        confidence_note = (
            f"Walk-forward validation selected '{selected}' across {obs_count} historical observations"
            + (f" (out-of-sample MAE: INR {cv_eval['best_mae_inr']}/qtl)." if cv_eval["validation_performed"] else ".")
        )
    elif obs_count > 0:
        prices = [float(r.modal_price) for r in records]
        avg_modal = sum(prices) / obs_count
        current_observed_modal = round(prices[-1], 2)
        pred_7d = None
        pred_30d = None
        slope = 0.0
        interval_margin = 0.0
        confidence = None
        cv_eval = {"selected_model": "Unavailable", "validation_performed": False, "metrics": []}
        forecast_available = False
        data_source_type = (
            "Limited Live AGMARKNET Sample Record (Insufficient History for ML Forecast)"
            if active_mode == "live"
            else "Limited Demo Sample Record (Insufficient History for ML Forecast)"
        )
        confidence_note = (
            f"Only {obs_count} historical observation(s) found (minimum 5 needed); ML price prediction is disabled."
        )
    else:
        avg_modal = 0.0
        current_observed_modal = None
        pred_7d = None
        pred_30d = None
        slope = 0.0
        interval_margin = 0.0
        confidence = None
        cv_eval = {"selected_model": "Unavailable", "validation_performed": False, "metrics": []}
        forecast_available = False
        if live_unavailable:
            data_source_type = "Official data.gov.in / AGMARKNET Live Feed (Unavailable)"
            confidence_note = (
                f"Live AGMARKNET market data is currently unavailable. {sync_diag['last_sync_message']}"
            )
        else:
            data_source_type = (
                "Official data.gov.in / AGMARKNET Live Feed (No Matching Records)"
                if active_mode == "live"
                else "Demo Sample Dataset (No Matching Records)"
            )
            confidence_note = (
                f"No stored historical observations found for '{crop_clean}'"
                + (f" in {mandi_name or district or state}" if (mandi_name or district or state) else "")
                + "; no price prediction was generated."
            )

    if not forecast_available:
        trend = "Unavailable"
    elif slope > max(12.0, avg_modal * 0.004):
        trend = "Rising"
    elif slope < -max(12.0, avg_modal * 0.004):
        trend = "Cooling"
    else:
        trend = "Stable"

    demand = compute_crop_demand(
        crop_clean,
        location_filter=mandi_name,
        state_filter=state,
        district_filter=district,
        mode=active_mode,
    )

    comp = compare_crop_markets(
        crop_clean,
        target_market=mandi_name,
        state=state,
        district=district,
        mode=active_mode,
    )
    mandi_list = comp["markets"]
    best_mandi = comp["highest_market"]["mandi_name"] if comp["highest_market"] else "Unavailable"
    best_mandi_district = comp["highest_market"].get("district", "") if comp["highest_market"] else ""
    best_mandi_price: Optional[float] = comp["highest_market"]["modal_price"] if comp["highest_market"] else None
    price_premium_pct = (
        round(((best_mandi_price - avg_modal) / max(avg_modal, 1.0)) * 100.0, 1)
        if avg_modal > 0 and best_mandi_price is not None
        else 0.0
    )

    factors = []
    if forecast_available:
        factors.append(f"Recent price trend slope: {'+' if slope >= 0 else ''}{round(slope, 1)} INR/period")
        if demand["avg_daily_arrival_tonnes"] is not None:
            factors.append(f"Reported mandi arrivals: {demand['avg_daily_arrival_tonnes']} Tonnes/report")
        else:
            factors.append("Mandi arrivals volume not reported by source; excluded from arrival adjustment")
        factors.append(f"Seasonal demand index: {demand['seasonal_multiplier']}x (Month cycle)")
        factors.append(f"Platform buyer demand: {demand['total_bids']} bid(s), {demand['supply_demand_imbalance']}")

    if not forecast_available:
        timing_action = "Insufficient Forecast Data"
        timing_reason = confidence_note
    elif trend == "Cooling" and current_observed_modal is not None:
        timing_action = "Sell Now"
        timing_reason = f"Observed trend is softening; securing direct buyer bids near INR {round(current_observed_modal, 0)}/qtl limits downside."
    elif trend == "Rising":
        timing_action = "Watch Rising Trend"
        timing_reason = f"Prices show upward momentum (+{round(slope, 1)}/period). Compare direct buyer bids against {best_mandi} rates."
    elif len(mandi_list) > 1 and price_premium_pct >= 5.0 and best_mandi_price is not None:
        timing_action = "Compare Higher Mandi"
        timing_reason = f"{best_mandi} trades {price_premium_pct}% higher in latest observed reports (INR {best_mandi_price:.0f}/qtl)."
    else:
        timing_action = "Sell at Fair Reserve"
        timing_reason = f"Market prices appear stable around INR {round(avg_modal, 0)}/qtl; suggested reserve near INR {round((pred_7d or avg_modal) * 0.96, 0)}/qtl."

    forward_outlook = (
        [
            {"horizon": "+7 Days", "projected_modal_price": pred_7d, "low": round(max(50.0, pred_7d - interval_margin), 2), "high": round(pred_7d + interval_margin, 2)},
            {"horizon": "+14 Days", "projected_modal_price": round((pred_7d + pred_30d) / 2.0, 2), "low": round(max(50.0, ((pred_7d + pred_30d) / 2.0) - interval_margin * 1.2), 2), "high": round(((pred_7d + pred_30d) / 2.0) + interval_margin * 1.2, 2)},
            {"horizon": "+30 Days", "projected_modal_price": pred_30d, "low": round(max(50.0, pred_30d - interval_margin * 1.4), 2), "high": round(pred_30d + interval_margin * 1.4, 2)},
        ]
        if (forecast_available and pred_7d is not None and pred_30d is not None)
        else []
    )

    series = [
        {
            "date": r.price_date.isoformat(),
            "mandi": r.mandi_name,
            "district": r.district,
            "state": r.state,
            "min_price": float(r.min_price),
            "modal_price": float(r.modal_price),
            "max_price": float(r.max_price),
            "source": r.source,
            "is_demo": r.is_demo,
        }
        for r in records[-20:]
    ]

    records_table = [
        {
            "id": r.id,
            "crop_name": r.crop_name,
            "variety": r.variety,
            "grade": r.grade,
            "mandi_name": r.mandi_name,
            "district": r.district,
            "state": r.state,
            "min_price": float(r.min_price),
            "max_price": float(r.max_price),
            "modal_price": float(r.modal_price),
            "arrival_tonnes": float(r.arrival_tonnes) if r.arrival_tonnes is not None else None,
            "unit": r.unit,
            "price_date": r.price_date.isoformat(),
            "source": r.source,
            "is_demo": r.is_demo,
            "fetched_at": r.fetched_at.isoformat() if r.fetched_at else None,
        }
        for r in reversed(records[-25:])
    ]

    from ai_ml.demand_forecaster import get_demand_dashboard_data
    top_demand_crops = get_demand_dashboard_data(crop_clean, mode=active_mode)["high_demand_crops"]

    return {
        "crop_name": crop_clean,
        "quality_grade": grade_upper,
        "filters": {"state": state, "district": district, "mandi": mandi_name, "mode": mode},
        "active_mode": active_mode,
        "data_mode_label": "DEMO DATA" if is_demo_filter else "LIVE DATA",
        "is_demo_data": is_demo_filter,
        "live_records_available": live_exists,
        "live_unavailable": live_unavailable,
        "has_market_data": obs_count > 0,
        "observation_count": obs_count,
        "forecast_available": forecast_available,
        "latest_observed_date": latest_date,
        "last_updated": last_updated,
        "unit": "INR/Quintal",
        "current_observed_modal": current_observed_modal,
        "current_avg_modal": round(avg_modal, 2) if obs_count > 0 else None,
        "predicted_modal_price": pred_7d,
        "predicted_30d_modal_price": pred_30d,
        "predicted_min_price": round(max(0.0, pred_7d - interval_margin), 2) if pred_7d is not None else None,
        "predicted_max_price": round(pred_7d + interval_margin, 2) if pred_7d is not None else None,
        "trend": trend,
        "confidence_pct": confidence,
        "confidence_note": confidence_note,
        "limitations": (
            "Price forecast relies purely on stored historical modal prices (min 5 points required) and is an analytical estimate, not a guaranteed mandi price. Demand is modeled separately."
        ),
        "influencing_factors": factors,
        "model_validation": cv_eval,
        "forecast_horizon": "7-Day & 30-Day Estimates",
        "data_source_type": data_source_type,
        "sync_status": sync_diag,
        "disclaimer": (
            "Observed rates reflect stored AGMARKNET/data.gov.in records when in LIVE mode, or clearly labeled Demo Samples in DEMO mode. "
            "Future agricultural market prices are NOT guaranteed."
        ),
        "best_mandi": best_mandi,
        "best_mandi_district": best_mandi_district,
        "best_mandi_price": round(best_mandi_price, 2) if best_mandi_price is not None else None,
        "demand_forecast": demand,
        "forward_outlook": forward_outlook,
        "recommendations": {
            "timing_action": timing_action,
            "timing_reason": timing_reason,
            "recommended_reserve_price": round(pred_7d * 0.96, 2) if pred_7d is not None else None,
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
                "grade": m["grade"],
                "avg_min": m["min_price"],
                "avg_modal": m["modal_price"],
                "avg_max": m["max_price"],
                "arrival_tonnes": m["arrival_tonnes"],
                "price_date": m["price_date"],
                "source": m["source"],
                "is_demo": m["is_demo"],
                "fetched_at": m["fetched_at"],
            }
            for m in mandi_list
        ],
        "records_table": records_table,
        "historical_series": series,
        "filter_options": filter_options,
        "model": f"AI-KrishiSeva Multi-Model Forecaster ({cv_eval['selected_model']})",
        "dataset_attribution": "AGMARKNET / data.gov.in (GODL-India)",
    }
