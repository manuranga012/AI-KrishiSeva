"""
Independent Demand Forecasting Engine for AI-KrishiSeva.

Estimates buyer demand separately from market price predictions using:
1. Active & historical marketplace bids and unique competing buyers
2. Completed transactions and purchased crop quantities
3. Aggregated buyer search query signals (SearchQueryStat)
4. Open listing supply vs. buyer bid competition
5. Mandi arrival quantities (arrival_tonnes) and seasonal cycles
"""

from datetime import date
from typing import Any, Dict, List

from django.db.models import Count, Q, Sum

from core.models import (
    Bid,
    CropListing,
    CropSubcategory,
    MarketPriceRecord,
    SearchQueryStat,
    Transaction,
)

# Seasonal demand factors by calendar month (1..12) reflecting Indian harvest/festival cycles
MONTHLY_SEASONAL_DEMAND = {
    1: 1.06,
    2: 1.02,
    3: 1.00,
    4: 1.04,
    5: 1.08,
    6: 0.96,
    7: 0.94,
    8: 0.98,
    9: 1.05,
    10: 1.12,
    11: 1.15,
    12: 1.10,
}


def compute_crop_demand(crop_name: str, location_filter: str = "") -> Dict[str, Any]:
    """Computes independent buyer demand forecast & supply-demand balance for one crop."""
    crop_clean = (crop_name or "Tomato").strip()
    listings_qs = CropListing.objects.filter(crop_name__icontains=crop_clean)
    if location_filter:
        listings_qs = listings_qs.filter(
            Q(location__icontains=location_filter) | Q(farmer__location__icontains=location_filter)
        )

    open_lots = listings_qs.filter(status=CropListing.Status.OPEN)
    open_count = open_lots.count()
    open_supply_qtl = float(open_lots.aggregate(total=Sum("quantity"))["total"] or 0.0)

    bids_qs = Bid.objects.filter(listing__crop_name__icontains=crop_clean)
    if location_filter:
        bids_qs = bids_qs.filter(
            Q(listing__location__icontains=location_filter)
            | Q(listing__farmer__location__icontains=location_filter)
        )
    bid_count = bids_qs.count()
    unique_buyers = bids_qs.values("buyer_id").distinct().count()
    requested_qtl = float(bids_qs.aggregate(total=Sum("quantity_requested"))["total"] or 0.0)

    tx_qs = Transaction.objects.filter(
        listing__crop_name__icontains=crop_clean,
        verification_status=Transaction.VerificationStatus.VERIFIED,
    )
    completed_orders = tx_qs.count()
    purchased_qtl = float(
        tx_qs.aggregate(total=Sum("listing__quantity"))["total"] or 0.0
    )

    search_hits = int(
        SearchQueryStat.objects.filter(
            Q(matched_crop__icontains=crop_clean) | Q(keyword__icontains=crop_clean)
        ).aggregate(total=Sum("search_count"))["total"]
        or 0
    )

    mpr_qs = MarketPriceRecord.objects.filter(crop_name__icontains=crop_clean).order_by("price_date")
    arrivals = [float(r.arrival_tonnes) for r in mpr_qs]
    avg_daily_arrival_tonnes = round(sum(arrivals) / len(arrivals), 2) if arrivals else 0.0

    # Seasonal factor
    month_idx = date.today().month
    seasonal_mult = MONTHLY_SEASONAL_DEMAND.get(month_idx, 1.0)

    # Pure demand scoring (does not use market price as a proxy for demand)
    bids_per_open_lot = round(bid_count / max(1, open_count), 2) if open_count else float(bid_count)
    raw_score = (
        34.0
        + min(24.0, bids_per_open_lot * 9.0)
        + min(16.0, unique_buyers * 4.5)
        + min(10.0, completed_orders * 4.0)
        + min(8.0, search_hits * 1.5)
        + ((seasonal_mult - 1.0) * 40.0)
    )
    demand_score = int(max(15, min(98, round(raw_score))))

    if demand_score >= 70:
        demand_level = "High Demand"
    elif demand_score >= 48:
        demand_level = "Moderate Demand"
    else:
        demand_level = "Low Demand"

    # Expected buyer demand quantity grounded in actual bid requests, completed purchases & arrivals
    base_platform_qtl = max(open_supply_qtl * 0.85, requested_qtl, purchased_qtl, avg_daily_arrival_tonnes * 3.5)
    expected_7d_qtl = round(max(0.0, base_platform_qtl * seasonal_mult * (0.85 + demand_score / 200.0)), 1)
    expected_30d_qtl = round(expected_7d_qtl * 4.1, 1)

    if open_supply_qtl > 0:
        demand_supply_ratio = round(expected_7d_qtl / open_supply_qtl, 2)
    else:
        demand_supply_ratio = 1.5 if bid_count > 0 else 0.0

    if demand_supply_ratio >= 1.25 and bids_per_open_lot >= 1.2:
        imbalance_status = "Supply Shortage (High Buyer Competition)"
    elif open_supply_qtl > 0 and demand_supply_ratio < 0.75:
        imbalance_status = "Surplus Supply (Lower Buyer Density)"
    else:
        imbalance_status = "Balanced Supply & Demand"

    # Historical demand chart series (ordered arrival + activity buckets by date)
    demand_series: List[Dict[str, Any]] = []
    date_buckets: Dict[str, float] = {}
    for rec in mpr_qs:
        d_str = rec.price_date.isoformat()
        date_buckets[d_str] = date_buckets.get(d_str, 0.0) + float(rec.arrival_tonnes)
    for d_str in sorted(date_buckets.keys())[-12:]:
        arrival_t = date_buckets[d_str]
        # Estimated absorbed demand in quintals (1 tonne = 10 quintals scaled by demand score)
        absorbed_qtl = round(arrival_t * (0.45 + demand_score / 180.0), 1)
        demand_series.append(
            {
                "date": d_str,
                "arrival_tonnes": round(arrival_t, 1),
                "estimated_demand_index_qtl": absorbed_qtl,
            }
        )

    return {
        "crop_name": crop_clean,
        "demand_score": demand_score,
        "demand_level": demand_level,
        "expected_7d_demand_quintals": expected_7d_qtl,
        "expected_30d_demand_quintals": expected_30d_qtl,
        "forecasted_7d_demand_tonnes": round(expected_7d_qtl / 10.0, 1),
        "open_supply_quintals": round(open_supply_qtl, 1),
        "open_lots_count": open_count,
        "total_bids": bid_count,
        "unique_active_buyers": unique_buyers,
        "bids_per_lot": bids_per_open_lot,
        "completed_orders_count": completed_orders,
        "completed_volume_quintals": round(purchased_qtl, 1),
        "search_interest_hits": search_hits,
        "avg_daily_arrival_tonnes": avg_daily_arrival_tonnes,
        "demand_supply_ratio": demand_supply_ratio,
        "supply_demand_imbalance": imbalance_status,
        "seasonal_multiplier": round(seasonal_mult, 2),
        "forecast_period": "Next 7 to 30 Days",
        "demand_history_series": demand_series,
        "methodology_note": (
            "Demand forecast is computed independently from price using buyer bids, "
            "completed purchases, aggregated search trends, open supply, and mandi arrivals."
        ),
    }


def get_demand_dashboard_data(crop_name: str = "") -> Dict[str, Any]:
    """Returns full platform demand intelligence: crop-wise, high/low demand, and location trends."""
    crop_pool = sorted(
        set(CropListing.objects.values_list("crop_name", flat=True))
        | set(CropSubcategory.objects.values_list("name", flat=True)[:20])
    )
    if not crop_pool:
        crop_pool = ["Copra", "Tomato", "Ragi", "Onion", "Rice", "Maize", "Groundnut", "Turmeric"]

    crop_forecasts = [compute_crop_demand(c) for c in crop_pool[:24]]
    crop_forecasts.sort(key=lambda x: x["demand_score"], reverse=True)

    high_demand = [c for c in crop_forecasts if c["demand_score"] >= 65][:6]
    low_demand = sorted(crop_forecasts, key=lambda x: x["demand_score"])[:5]

    # Demand trends by location from live bids & open listings
    location_rows = (
        CropListing.objects.values("location")
        .annotate(
            lots=Count("id"),
            supply_qtl=Sum("quantity"),
            bids=Count("bids"),
        )
        .order_by("-bids", "-lots")[:12]
    )
    location_trends = [
        {
            "location": row["location"],
            "open_or_total_lots": row["lots"],
            "total_bids": row["bids"],
            "supply_quintals": float(row["supply_qtl"] or 0.0),
            "demand_intensity": round(row["bids"] / max(1, row["lots"]), 2),
        }
        for row in location_rows
    ]

    selected_crop = crop_name.strip() if crop_name.strip() else (crop_forecasts[0]["crop_name"] if crop_forecasts else "Tomato")
    selected_detail = compute_crop_demand(selected_crop)

    return {
        "selected_crop": selected_detail,
        "crop_wise_demand": crop_forecasts[:16],
        "high_demand_crops": high_demand,
        "low_demand_crops": low_demand,
        "location_trends": location_trends,
        "forecast_period": "Next 7 to 30 Days",
    }
