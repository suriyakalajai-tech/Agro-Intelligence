"""No-key public data adapters for AGRO Intelligence.

External observations are returned with provider, retrieval time, licence/source notes,
and are never silently merged into the bundled illustrative market file.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from functools import lru_cache
from urllib.parse import urlencode
from urllib.request import Request, urlopen


DATA_SOURCES = [
    {
        "id": "world_bank", "name": "World Bank Indicators API",
        "domain": "Economic and population context",
        "coverage": "Global country and regional indicators",
        "access": "Public API; no key required",
        "url": "https://datahelpdesk.worldbank.org/knowledgebase/articles/889392",
        "licence": "Check the terms attached to each indicator and source dataset",
        "status": "API adapter available",
    },
    {
        "id": "open_meteo_archive", "name": "Open-Meteo Historical Weather API",
        "domain": "Historical weather features",
        "coverage": "Global coordinate-based historical weather",
        "access": "Public API; no key for non-commercial use subject to provider terms",
        "url": "https://open-meteo.com/en/docs/historical-weather-api",
        "licence": "CC BY 4.0 for data; attribution required; review terms for intended use",
        "status": "API adapter available",
    },
    {
        "id": "nasa_power", "name": "NASA POWER",
        "domain": "Agroclimatology and solar/weather variables",
        "coverage": "Global gridded and point data",
        "access": "Public API; no key for standard requests",
        "url": "https://power.larc.nasa.gov/docs/services/api/",
        "licence": "NASA data generally open; retain dataset attribution and check product notices",
        "status": "Catalogue entry; adapter planned",
    },
    {
        "id": "faostat", "name": "FAOSTAT",
        "domain": "Crop production, area, yield and food balances",
        "coverage": "Global country/year/commodity statistics",
        "access": "Public bulk downloads; no key for downloads",
        "url": "https://www.fao.org/faostat/en/#data",
        "licence": "FAO terms and dataset-specific notices apply",
        "status": "Catalogue entry; bulk ingestion planned",
    },
    {
        "id": "usda_psd", "name": "USDA Production, Supply and Distribution",
        "domain": "Commodity supply, use, stocks and trade",
        "coverage": "Selected global agricultural commodities",
        "access": "Public API typically requires a free API key; excluded from no-key live path",
        "url": "https://apps.fas.usda.gov/psdonline/app/index.html",
        "licence": "USDA/FAS source attribution and terms apply",
        "status": "Catalogue only; optional key would be needed",
    },
    {
        "id": "un_comtrade", "name": "UN Comtrade",
        "domain": "International trade flows",
        "coverage": "Global reporter/partner trade statistics",
        "access": "Public preview with usage limits; broader access may require registration",
        "url": "https://comtradeapi.un.org/",
        "licence": "UN Comtrade terms and attribution apply",
        "status": "Catalogue only; rate/registration limits apply",
    },
    {
        "id": "openstreetmap", "name": "OpenStreetMap",
        "domain": "Road and transport network geometry",
        "coverage": "Global volunteered geographic data",
        "access": "Open data; public tile/Overpass services have usage policies",
        "url": "https://www.openstreetmap.org/copyright",
        "licence": "ODbL; attribution and share-alike obligations may apply to derived databases",
        "status": "Catalogue only; regional extracts recommended",
    },
    {
        "id": "agmarknet", "name": "AGMARKNET",
        "domain": "Indian agricultural wholesale market prices",
        "coverage": "India only",
        "access": "Public government data; resource/API availability varies",
        "url": "https://data.gov.in/",
        "licence": "Government Open Data License - India where specified",
        "status": "Catalogue only; India-specific",
    },
]


def _get_json(url: str) -> object:
    request = Request(url, headers={"User-Agent": "AGRO-Intelligence/1.0 (open-data research)"})
    with urlopen(request, timeout=18) as response:
        if response.status != 200:
            raise RuntimeError(f"Provider returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def world_bank_indicator(indicator: str, *, country: str = "all", start_year: int = 2000,
                         end_year: int | None = None, per_page: int = 1000) -> dict:
    """Fetch a World Bank indicator series without credentials."""
    end_year = end_year or date.today().year
    if not indicator or len(indicator) > 80 or not indicator.replace(".", "").replace("_", "").isalnum():
        raise ValueError("Invalid World Bank indicator code.")
    if not (1960 <= start_year <= end_year <= date.today().year) or end_year - start_year > 70:
        raise ValueError("Year range must be valid and no longer than 70 years.")
    if per_page < 1 or per_page > 1000:
        raise ValueError("per_page must be between 1 and 1000.")
    query = urlencode({"format": "json", "date": f"{start_year}:{end_year}", "per_page": per_page})
    url = f"https://api.worldbank.org/v2/country/{country}/indicator/{indicator}?{query}"
    payload = _get_json(url)
    if not isinstance(payload, list) or len(payload) < 2:
        raise RuntimeError("Unexpected World Bank API response.")
    meta, observations = payload[0], payload[1] or []
    rows = [{
        "country": (item.get("country") or {}).get("value"),
        "country_code": (item.get("country") or {}).get("id"),
        "year": int(item["date"]),
        "value": item.get("value"),
        "indicator": indicator,
    } for item in observations if item.get("date")]
    return {
        "source": "World Bank Indicators API",
        "source_url": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "indicator": indicator,
        "country_scope": country,
        "total": meta.get("total", len(rows)),
        "pages": meta.get("pages", 1),
        "items": rows,
        "quality": "PUBLIC SOURCE DATA — NOT A MARKET PRICE OR CROP FORECAST",
    }


def historical_weather(latitude: float, longitude: float, start_date: str, end_date: str) -> dict:
    """Fetch daily weather covariates from Open-Meteo historical archive."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude outside valid geographic bounds.")
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end < start or (end - start).days > 3660 or end > date.today():
        raise ValueError("Date range must be ordered, not future-dated, and at most 10 years.")
    params = urlencode({
        "latitude": latitude, "longitude": longitude,
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "daily": "temperature_2m_mean,precipitation_sum",
        "timezone": "UTC",
    })
    url = f"https://archive-api.open-meteo.com/v1/archive?{params}"
    payload = _get_json(url)
    daily = payload.get("daily") or {}
    times = daily.get("time") or []
    temps = daily.get("temperature_2m_mean") or []
    rain = daily.get("precipitation_sum") or []
    rows = [{
        "date": day,
        "mean_temperature_c": temps[i] if i < len(temps) else None,
        "precipitation_mm": rain[i] if i < len(rain) else None,
    } for i, day in enumerate(times)]
    return {
        "source": "Open-Meteo Historical Weather API",
        "source_url": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "coordinates": {"latitude": latitude, "longitude": longitude},
        "timezone": payload.get("timezone", "UTC"),
        "items": rows,
        "quality": "HISTORICAL WEATHER OBSERVATIONS / REANALYSIS — NOT A CROP YIELD MEASUREMENT",
        "attribution": "Open-Meteo; CC BY 4.0; attribution required",
    }
