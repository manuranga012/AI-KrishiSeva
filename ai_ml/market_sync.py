"""
Market Price Data Synchronization Service for AI-KrishiSeva.

Primary official agricultural market references:
1. AGMARKNET (https://agmarknet.gov.in/)
2. data.gov.in Open Government Data Platform (https://data.gov.in/)
3. e-NAM (https://enam.gov.in/)
4. Karnataka Sujala LRI (https://www.sujala3lri.karnataka.gov.in/)

Uses official data.gov.in JSON API ONLY when DATA_GOV_IN_API_KEY and
DATA_GOV_IN_RESOURCE_ID are configured. Never scrapes portals in violation of
terms, never duplicates daily market records, and strictly labels live vs. demo
sample datasets.
"""

import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List

from django.utils import timezone

from core.demo_data import sync_demo_mandi_records
from core.models import MarketPriceRecord

logger = logging.getLogger(__name__)

OFFICIAL_SOURCES: List[Dict[str, str]] = [
    {
        "name": "AGMARKNET – Government of India",
        "url": "https://agmarknet.gov.in/",
        "role": "Primary daily APMC commodity arrivals and min/max/modal prices",
    },
    {
        "name": "data.gov.in – Open Government Data",
        "url": "https://data.gov.in/",
        "role": "Official REST API for Agmarknet daily commodity prices when API key is configured",
    },
    {
        "name": "e-NAM – National Agriculture Market",
        "url": "https://enam.gov.in/",
        "role": "Inter-mandi trade benchmark and modal rate reference",
    },
    {
        "name": "Karnataka Sujala LRI",
        "url": "https://www.sujala3lri.karnataka.gov.in/",
        "role": "Karnataka land/soil & regional agro-climatic advisory reference",
    },
]


def _parse_api_date(raw: str) -> date:
    text = (raw or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return date.today()


def sync_market_prices(state_filter: str = "Karnataka", include_demo_refresh: bool = True) -> Dict[str, Any]:
    """
    Synchronizes official data.gov.in Agmarknet API records when configured,
    and optionally refreshes local demonstration datasets marked is_demo=True.
    Avoids duplicate daily entries via update_or_create on the composite key.
    """
    api_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
    resource_id = os.environ.get(
        "DATA_GOV_IN_RESOURCE_ID",
        "9ef84268-d588-465a-a308-a864a43d0070",
    ).strip()

    live_inserted = 0
    live_updated = 0
    live_status = "not_configured"
    live_message = (
        "DATA_GOV_IN_API_KEY is not configured; live external API fetch skipped. "
        "Showing clearly labeled demonstration datasets."
    )

    if api_key and resource_id:
        params = {
            "api-key": api_key,
            "format": "json",
            "limit": "100",
        }
        if state_filter:
            params["filters[state]"] = state_filter
        url = f"https://api.data.gov.in/resource/{urllib.parse.quote(resource_id)}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            records = payload.get("records") or []
            for rec in records:
                crop = (rec.get("commodity") or "").strip()
                mandi = (rec.get("market") or "").strip()
                if not crop or not mandi:
                    continue
                variety = (rec.get("variety") or "FAQ").strip()[:80]
                district = (rec.get("district") or "").strip()[:80]
                state = (rec.get("state") or state_filter or "India").strip()[:60]
                try:
                    min_p = Decimal(str(rec.get("min_price") or "0"))
                    max_p = Decimal(str(rec.get("max_price") or "0"))
                    modal_p = Decimal(str(rec.get("modal_price") or "0"))
                    if modal_p <= 0:
                        continue
                except InvalidOperation:
                    continue
                p_date = _parse_api_date(rec.get("arrival_date") or "")
                _, created = MarketPriceRecord.objects.update_or_create(
                    crop_name=crop[:80],
                    variety=variety,
                    mandi_name=mandi[:100],
                    price_date=p_date,
                    source="data.gov.in / AGMARKNET Live",
                    defaults={
                        "district": district,
                        "state": state,
                        "min_price": min_p if min_p > 0 else modal_p,
                        "max_price": max_p if max_p > 0 else modal_p,
                        "modal_price": modal_p,
                        "unit": "INR/Quintal",
                        "is_demo": False,
                    },
                )
                if created:
                    live_inserted += 1
                else:
                    live_updated += 1
            live_status = "ok"
            live_message = f"Synced {live_inserted} new and {live_updated} updated official data.gov.in records."
        except Exception as exc:
            logger.warning("data.gov.in live sync failed: %s", exc)
            live_status = "error"
            live_message = f"Official data.gov.in API unavailable ({exc}); preserved existing records without inventing live quotes."

    demo_added = sync_demo_mandi_records() if include_demo_refresh else 0

    return {
        "live_api_status": live_status,
        "live_message": live_message,
        "live_inserted": live_inserted,
        "live_updated": live_updated,
        "demo_records_added": demo_added,
        "total_records": MarketPriceRecord.objects.count(),
        "live_records_count": MarketPriceRecord.objects.filter(is_demo=False).count(),
        "demo_records_count": MarketPriceRecord.objects.filter(is_demo=True).count(),
        "synced_at": timezone.now().isoformat(),
        "sources": OFFICIAL_SOURCES,
    }
