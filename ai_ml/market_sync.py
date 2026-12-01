"""
Market Price Data Synchronization Service for AI-KrishiSeva.

Primary official agricultural market references:
1. AGMARKNET / data.gov.in Variety-wise Daily Market Prices Data of Commodity
   URL: https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
   API Resource ID: 35985678-0d79-46b4-9ed6-6f13308a1d24
   License: Government Open Data License - India (GODL-India)
2. e-NAM (https://enam.gov.in/) — investigated: no open public REST API; requires formal
   SFAC tender/empanelment onboarding. Unofficial scraping is strictly prohibited.
"""

import csv
import io
import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from django.conf import settings
from django.db.models import Max
from django.utils import timezone

from core.demo_data import sync_demo_mandi_records
from core.models import MarketPriceRecord, MarketSyncLog

logger = logging.getLogger(__name__)

DEFAULT_DATA_GOV_RESOURCE_ID = "35985678-0d79-46b4-9ed6-6f13308a1d24"
LEGACY_DATA_GOV_RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"
LIVE_AGMARKNET_SOURCE = "data.gov.in / AGMARKNET Live"
FILE_IMPORT_SOURCE = "data.gov.in / AGMARKNET File Import"

OFFICIAL_SOURCES: List[Dict[str, str]] = [
    {
        "name": "data.gov.in – Variety-wise Daily Market Prices Data of Commodity (AGMARKNET)",
        "url": "https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity",
        "resource_id": DEFAULT_DATA_GOV_RESOURCE_ID,
        "publisher": "Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare",
        "license": "Government Open Data License - India (GODL-India)",
        "access": "Registered API key via DATA_GOV_IN_API_KEY or official portal CSV/JSON download",
    },
    {
        "name": "AGMARKNET – Agricultural Marketing Information Network",
        "url": "https://agmarknet.gov.in/",
        "resource_id": "",
        "publisher": "Directorate of Marketing & Inspection (DMI), Govt. of India",
        "license": "Official Public Portal",
        "access": "Upstream APMC price and arrival reporting network feeding data.gov.in",
    },
    {
        "name": "e-NAM – National Agriculture Market",
        "url": "https://enam.gov.in/",
        "resource_id": "",
        "publisher": "Small Farmers Agribusiness Consortium (SFAC), Govt. of India",
        "license": "Closed Partner Ecosystem (No Open Public REST API)",
        "access": "Requires formal government tender / empanelment approval (Toll-Free: 1800 270 0224); scraping not permitted",
    },
]

ENAM_INVESTIGATION_SUMMARY: Dict[str, Any] = {
    "portal_url": "https://enam.gov.in/",
    "open_public_api_available": False,
    "scraping_permitted": False,
    "integration_status": "Investigated — Not Connected (Gated by Official SFAC Onboarding)",
    "auth_requirements": (
        "No open developer portal or unauthenticated public REST API is published by e-NAM. "
        "Third-party integration requires formal government tender/RFQ empanelment or offline "
        "administrative approval and partner credentials from SFAC (Helpdesk: 1800 270 0224)."
    ),
}


def _get_field(rec: Dict[str, Any], *keys: str) -> str:
    """Fetches the first non-empty key case-insensitively from an API/CSV row."""
    if not isinstance(rec, dict):
        return ""
    lowered = {str(k).strip().lower(): v for k, v in rec.items()}
    for k in keys:
        val = lowered.get(k.lower())
        if val is not None and str(val).strip() != "":
            return str(val).strip()
    return ""


def _parse_api_date(raw: str) -> Optional[date]:
    text = (raw or "").strip()
    if not text:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_decimal(raw: str) -> Optional[Decimal]:
    text = (raw or "").strip().replace(",", "")
    if not text or text.lower() in ("na", "n/a", "null", "none", "-", "--"):
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def _normalize_record(
    rec: Dict[str, Any],
    source_label: str,
    state_fallback: str = "",
) -> Optional[Dict[str, Any]]:
    """Cleans and validates a raw data.gov.in JSON or downloaded CSV market record."""
    crop = _get_field(rec, "commodity", "crop", "crop_name")
    mandi = _get_field(rec, "market", "mandi", "mandi_name")
    if not crop or not mandi:
        return None

    p_date = _parse_api_date(_get_field(rec, "arrival_date", "price_date", "date", "reported_date"))
    if p_date is None:
        return None

    modal_p = _parse_decimal(_get_field(rec, "modal_price", "modal_x0020_price"))
    min_p = _parse_decimal(_get_field(rec, "min_price", "min_x0020_price"))
    max_p = _parse_decimal(_get_field(rec, "max_price", "max_x0020_price"))
    if modal_p is None or modal_p <= 0:
        if min_p and max_p and min_p > 0 and max_p >= min_p:
            modal_p = ((min_p + max_p) / Decimal("2")).quantize(Decimal("0.01"))
        else:
            return None

    clean_min = min_p if (min_p is not None and min_p > 0) else modal_p
    clean_max = max_p if (max_p is not None and max_p > 0) else modal_p
    if clean_max < clean_min:
        clean_min, clean_max = clean_max, clean_min

    variety = (_get_field(rec, "variety") or "FAQ")[:80]
    grade = (_get_field(rec, "grade") or "FAQ")[:40]
    district = _get_field(rec, "district")[:80]
    state = (_get_field(rec, "state") or state_fallback or "India")[:60]

    arrivals_val = _parse_decimal(
        _get_field(
            rec,
            "arrival_tonnes",
            "arrivals",
            "arrival_quantity",
            "arrival_qty",
            "arrivals_in_tonnes",
            "arrivals (tonnes)",
        )
    )
    if arrivals_val is not None and arrivals_val < 0:
        arrivals_val = None
    arrival_unit = (_get_field(rec, "unit_of_arrivals", "arrival_unit") or ("Tonnes" if arrivals_val is not None else ""))[:24]

    return {
        "crop_name": crop[:80],
        "variety": variety,
        "grade": grade,
        "mandi_name": mandi[:100],
        "district": district,
        "state": state,
        "min_price": clean_min,
        "max_price": clean_max,
        "modal_price": modal_p,
        "arrival_tonnes": arrivals_val,
        "raw_arrival_unit": arrival_unit or "Tonnes",
        "unit": "INR/Quintal",
        "price_date": p_date,
        "source": source_label[:80],
    }


def upsert_official_records(
    raw_records: Iterable[Dict[str, Any]],
    source_label: str = LIVE_AGMARKNET_SOURCE,
    state_fallback: str = "",
) -> Dict[str, int]:
    """Deduplicates and persists live AGMARKNET/data.gov.in records into MarketPriceRecord."""
    fetched = 0
    inserted = 0
    updated = 0
    skipped = 0

    for raw in raw_records:
        fetched += 1
        norm = _normalize_record(raw, source_label=source_label, state_fallback=state_fallback)
        if not norm:
            skipped += 1
            continue
        _, created = MarketPriceRecord.objects.update_or_create(
            crop_name=norm["crop_name"],
            variety=norm["variety"],
            grade=norm["grade"],
            mandi_name=norm["mandi_name"],
            price_date=norm["price_date"],
            source=norm["source"],
            defaults={
                "district": norm["district"],
                "state": norm["state"],
                "min_price": norm["min_price"],
                "max_price": norm["max_price"],
                "modal_price": norm["modal_price"],
                "arrival_tonnes": norm["arrival_tonnes"],
                "raw_arrival_unit": norm["raw_arrival_unit"],
                "unit": norm["unit"],
                "is_demo": False,
            },
        )
        if created:
            inserted += 1
        else:
            updated += 1

    return {
        "fetched": fetched,
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
    }


def _fetch_page_with_retry(
    url: str,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
    max_retries: int = 2,
) -> Dict[str, Any]:
    """Fetches one page from data.gov.in with clean rate-limit (HTTP 429) handling."""
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "AI-KrishiSeva/1.0 (+https://data.gov.in/)",
            },
            method="GET",
        )
        try:
            with urlopen_fn(req, timeout=15) as resp:
                raw_text = resp.read().decode("utf-8")
            payload = json.loads(raw_text)
            if not isinstance(payload, dict):
                raise ValueError("Unexpected non-object API response from data.gov.in.")
            if str(payload.get("status") or "").lower() == "error" or payload.get("error"):
                msg = payload.get("message") or payload.get("error") or "data.gov.in returned API error"
                raise RuntimeError(str(msg))
            return payload
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code == 429 and attempt < max_retries:
                retry_after = 1.5 * (attempt + 1)
                hdr = getattr(exc, "headers", None)
                if hdr and hdr.get("Retry-After"):
                    try:
                        retry_after = min(5.0, max(0.5, float(hdr.get("Retry-After"))))
                    except ValueError:
                        pass
                time.sleep(retry_after)
                continue
            raise
        except Exception as exc:
            last_exc = exc
            raise
    if last_exc:
        raise last_exc
    return {}


def import_official_file(file_path_or_bytes: Any, filename: str = "") -> Dict[str, Any]:
    """
    Imports officially downloaded CSV or JSON files from data.gov.in into live storage.
    Supports the portal's direct download facility cleanly when API access is unavailable.
    """
    raw_name = filename or (str(file_path_or_bytes) if isinstance(file_path_or_bytes, (str, Path)) else "dataset.csv")
    ext = Path(raw_name).suffix.lower()

    if isinstance(file_path_or_bytes, (str, Path)):
        text = Path(file_path_or_bytes).read_text(encoding="utf-8-sig")
    elif isinstance(file_path_or_bytes, bytes):
        text = file_path_or_bytes.decode("utf-8-sig")
    elif hasattr(file_path_or_bytes, "read"):
        data = file_path_or_bytes.read()
        text = data.decode("utf-8-sig") if isinstance(data, bytes) else str(data)
    else:
        raise ValueError("Unsupported file input for official market import.")

    records: List[Dict[str, Any]]
    if ext == ".json":
        parsed = json.loads(text)
        records = parsed.get("records") if isinstance(parsed, dict) else parsed
        if not isinstance(records, list):
            raise ValueError("JSON file must contain a 'records' list or a top-level array.")
    else:
        reader = csv.DictReader(io.StringIO(text))
        records = list(reader)

    counts = upsert_official_records(records, source_label=FILE_IMPORT_SOURCE)
    msg = (
        f"Imported {counts['inserted']} new and {counts['updated']} updated live record(s) from official file "
        f"({counts['skipped']} incomplete/invalid row(s) skipped)."
    )
    sync_log = MarketSyncLog.objects.create(
        source_name=FILE_IMPORT_SOURCE,
        resource_id=getattr(settings, "DATA_GOV_IN_RESOURCE_ID", DEFAULT_DATA_GOV_RESOURCE_ID),
        status=MarketSyncLog.Status.OK,
        records_fetched=counts["fetched"],
        records_inserted=counts["inserted"],
        records_updated=counts["updated"],
        records_skipped=counts["skipped"],
        message=msg,
    )
    return {
        "live_api_status": "ok",
        "live_message": msg,
        "live_fetched": counts["fetched"],
        "live_inserted": counts["inserted"],
        "live_updated": counts["updated"],
        "live_skipped": counts["skipped"],
        "sync_log_id": sync_log.id,
        **get_market_sync_counts(),
        "synced_at": timezone.now().isoformat(),
        "sources": OFFICIAL_SOURCES,
    }


def get_market_sync_counts() -> Dict[str, Any]:
    live_qs = MarketPriceRecord.objects.filter(is_demo=False)
    demo_qs = MarketPriceRecord.objects.filter(is_demo=True)
    live_latest = live_qs.aggregate(d=Max("price_date"), f=Max("fetched_at"))
    demo_latest = demo_qs.aggregate(d=Max("price_date"), f=Max("fetched_at"))
    return {
        "total_records": MarketPriceRecord.objects.count(),
        "live_records_count": live_qs.count(),
        "demo_records_count": demo_qs.count(),
        "live_latest_date": live_latest["d"].isoformat() if live_latest["d"] else None,
        "live_last_fetched_at": live_latest["f"].isoformat() if live_latest["f"] else None,
        "demo_latest_date": demo_latest["d"].isoformat() if demo_latest["d"] else None,
    }


def get_market_sync_status() -> Dict[str, Any]:
    """Returns non-secret live/demo sync readiness, latest sync log, and source docs."""
    api_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip() or getattr(settings, "DATA_GOV_IN_API_KEY", "")
    resource_id = (
        os.environ.get("DATA_GOV_IN_RESOURCE_ID", "").strip()
        or getattr(settings, "DATA_GOV_IN_RESOURCE_ID", DEFAULT_DATA_GOV_RESOURCE_ID)
    )
    last_log = MarketSyncLog.objects.order_by("-started_at").first()
    counts = get_market_sync_counts()
    return {
        "api_key_configured": bool(api_key),
        "resource_id": resource_id,
        "dataset_url": "https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity",
        **counts,
        "last_sync": (
            {
                "id": last_log.id,
                "source_name": last_log.source_name,
                "resource_id": last_log.resource_id,
                "state_filter": last_log.state_filter,
                "commodity_filter": last_log.commodity_filter,
                "status": last_log.status,
                "records_fetched": last_log.records_fetched,
                "records_inserted": last_log.records_inserted,
                "records_updated": last_log.records_updated,
                "records_skipped": last_log.records_skipped,
                "message": last_log.message,
                "synced_at": last_log.completed_at.isoformat() if last_log.completed_at else last_log.started_at.isoformat(),
            }
            if last_log
            else None
        ),
        "sources": OFFICIAL_SOURCES,
        "enam_investigation": ENAM_INVESTIGATION_SUMMARY,
    }


def sync_market_prices(
    state_filter: str = "Karnataka",
    commodity_filter: str = "",
    include_demo_refresh: bool = False,
    limit: int = 100,
    max_pages: int = 3,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> Dict[str, Any]:
    """
    Synchronizes official data.gov.in Variety-wise Daily Market Prices (AGMARKNET)
    when DATA_GOV_IN_API_KEY is configured, logs every run to MarketSyncLog, and
    optionally seeds/refreshes demo samples strictly marked is_demo=True.
    """
    api_key = (os.environ.get("DATA_GOV_IN_API_KEY", "").strip() or getattr(settings, "DATA_GOV_IN_API_KEY", "")).strip()
    resource_id = (
        os.environ.get("DATA_GOV_IN_RESOURCE_ID", "").strip()
        or getattr(settings, "DATA_GOV_IN_RESOURCE_ID", DEFAULT_DATA_GOV_RESOURCE_ID)
    ).strip()

    safe_limit = max(1, min(int(limit or 100), 1000))
    safe_pages = max(1, min(int(max_pages or 1), 10))
    state_clean = (state_filter or "").strip()
    commodity_clean = (commodity_filter or "").strip()

    live_fetched = 0
    live_inserted = 0
    live_updated = 0
    live_skipped = 0
    live_status = MarketSyncLog.Status.NOT_CONFIGURED
    live_message = (
        "DATA_GOV_IN_API_KEY is not configured; live external API fetch skipped. "
        "Configure DATA_GOV_IN_API_KEY in .env or upload an official data.gov.in CSV/JSON export. "
        "No live market rates were invented."
    )

    if api_key and resource_id:
        all_records: List[Dict[str, Any]] = []
        try:
            for page_idx in range(safe_pages):
                offset = page_idx * safe_limit
                params: Dict[str, str] = {
                    "api-key": api_key,
                    "format": "json",
                    "offset": str(offset),
                    "limit": str(safe_limit),
                }
                if state_clean:
                    params["filters[state]"] = state_clean
                if commodity_clean:
                    params["filters[commodity]"] = commodity_clean
                url = f"https://api.data.gov.in/resource/{urllib.parse.quote(resource_id)}?{urllib.parse.urlencode(params)}"
                payload = _fetch_page_with_retry(url, urlopen_fn=urlopen_fn)
                batch = payload.get("records") or []
                if not batch:
                    break
                all_records.extend(batch)
                total_available = payload.get("total")
                if len(batch) < safe_limit:
                    break
                if isinstance(total_available, int) and offset + len(batch) >= total_available:
                    break

            counts = upsert_official_records(
                all_records,
                source_label=LIVE_AGMARKNET_SOURCE,
                state_fallback=state_clean,
            )
            live_fetched = counts["fetched"]
            live_inserted = counts["inserted"]
            live_updated = counts["updated"]
            live_skipped = counts["skipped"]
            live_status = MarketSyncLog.Status.OK
            if live_fetched == 0:
                live_message = (
                    f"Connected to data.gov.in (resource {resource_id}), but 0 records matched "
                    f"(state='{state_clean or 'All'}', commodity='{commodity_clean or 'All'}'). Existing records preserved."
                )
            else:
                live_message = (
                    f"Synced {live_inserted} new and {live_updated} updated official AGMARKNET/data.gov.in records "
                    f"({live_skipped} skipped)."
                )
        except urllib.error.HTTPError as exc:
            logger.warning("data.gov.in HTTP %s during market sync", exc.code)
            if exc.code == 429:
                live_status = MarketSyncLog.Status.RATE_LIMITED
                live_message = (
                    "Official data.gov.in API rate limit reached (HTTP 429). "
                    "Please retry later; existing records were preserved without inventing live prices."
                )
            elif exc.code in (401, 403):
                live_status = MarketSyncLog.Status.ERROR
                live_message = (
                    "Official data.gov.in API rejected credentials (HTTP 401/403). "
                    "Verify DATA_GOV_IN_API_KEY; existing records were preserved."
                )
            else:
                live_status = MarketSyncLog.Status.ERROR
                live_message = (
                    f"Official data.gov.in API returned HTTP {exc.code}; existing records preserved without inventing live quotes."
                )
        except Exception as exc:
            logger.warning("data.gov.in live sync failed: %s", exc)
            live_status = MarketSyncLog.Status.ERROR
            live_message = (
                f"Official data.gov.in API unavailable ({exc}); preserved existing records without inventing live quotes."
            )

    sync_log = MarketSyncLog.objects.create(
        source_name=LIVE_AGMARKNET_SOURCE,
        resource_id=resource_id,
        state_filter=state_clean,
        commodity_filter=commodity_clean,
        status=live_status,
        records_fetched=live_fetched,
        records_inserted=live_inserted,
        records_updated=live_updated,
        records_skipped=live_skipped,
        message=live_message,
    )

    demo_added = sync_demo_mandi_records() if include_demo_refresh else 0

    return {
        "live_api_status": str(live_status),
        "live_message": live_message,
        "live_fetched": live_fetched,
        "live_inserted": live_inserted,
        "live_updated": live_updated,
        "live_skipped": live_skipped,
        "demo_records_added": demo_added,
        "sync_log_id": sync_log.id,
        "api_key_configured": bool(api_key),
        "resource_id": resource_id,
        **get_market_sync_counts(),
        "synced_at": timezone.now().isoformat(),
        "sources": OFFICIAL_SOURCES,
        "enam_investigation": ENAM_INVESTIGATION_SUMMARY,
    }
