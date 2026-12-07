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
        "status": "No-key daily point API adapter available",
    },
    {
        "id": "faostat", "name": "FAOSTAT",
        "domain": "Crop production, area, yield and food balances",
        "coverage": "Global country/year/commodity statistics",
        "access": "Public bulk downloads; no key for downloads",
        "url": "https://www.fao.org/faostat/en/#data",
        "licence": "FAO terms and dataset-specific notices apply",
        "status": "No-key FAOSTAT production API adapter available",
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


def nasa_power_daily(latitude: float, longitude: float, start_date: str, end_date: str,
                     parameters: str = "T2M,PRECTOTCORR") -> dict:
    """Fetch daily NASA POWER agroclimatology variables for one global coordinate."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Latitude/longitude outside valid geographic bounds.")
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end < start or (end - start).days > 3660 or end > date.today():
        raise ValueError("Date range must be ordered, not future-dated, and at most 10 years.")
    allowed = {"T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "RH2M", "ALLSKY_SFC_SW_DWN"}
    selected = [part.strip().upper() for part in parameters.split(",") if part.strip()]
    if not selected or len(selected) > 6 or any(item not in allowed for item in selected):
        raise ValueError("Choose up to 6 supported NASA POWER parameters.")
    query = urlencode({
        "parameters": ",".join(selected), "community": "AG",
        "longitude": longitude, "latitude": latitude,
        "start": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d"),
        "format": "JSON",
    })
    url = f"https://power.larc.nasa.gov/api/temporal/daily/point?{query}"
    payload = _get_json(url)
    values = ((payload.get("properties") or {}).get("parameter") or {})
    dates = sorted({day for series in values.values() for day in series})
    rows = [{
        "date": datetime.strptime(day, "%Y%m%d").date().isoformat(),
        **{name: values.get(name, {}).get(day) for name in selected},
    } for day in dates]
    return {
        "source": "NASA POWER", "source_url": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "coordinates": {"latitude": latitude, "longitude": longitude},
        "community": "AG", "parameters": selected, "items": rows,
        "quality": "NASA POWER DAILY AGROCLIMATOLOGY DATA — NOT A CROP YIELD OR MARKET PRICE",
        "attribution": "NASA POWER; cite the selected parameter products and documentation",
    }


def faostat_crop_production(area_code: str = "5000", item_code: str = "27", *,
                            start_year: int = 2000, end_year: int | None = None,
                            element_code: str = "5510", limit: int = 1000) -> dict:
    """Fetch FAOSTAT QCL crop production observations using its public API.

    area_code/item_code/element_code are FAOSTAT codes, not free-text names.
    """
    end_year = end_year or date.today().year
    if not area_code.isdigit() or not item_code.strip().isdigit() or not element_code.isdigit():
        raise ValueError("FAOSTAT area, item and element must be numeric FAOSTAT codes.")
    if not (1961 <= start_year <= end_year <= date.today().year) or end_year - start_year > 60:
        raise ValueError("FAOSTAT year range must be valid and no longer than 60 years.")
    if not (1 <= limit <= 10000):
        raise ValueError("limit must be between 1 and 10000.")
    query = urlencode({
        "area": area_code, "item": item_code.strip(),
        "element": element_code, "year": ",".join(str(year) for year in range(start_year, end_year + 1)),
        "output_type": "objects", "show_codes": "true", "show_flags": "true",
    })
    url = f"https://fenixservices.fao.org/faostat/api/v1/en/data/QCL?{query}"
    payload = _get_json(url)
    rows = payload.get("data", []) if isinstance(payload, dict) else []
    normalized = []
    for row in rows[:limit]:
        normalized.append({
            "area_code": row.get("Area Code (M49)") or row.get("Area Code"),
            "area": row.get("Area"),
            "item_code": row.get("Item Code"),
            "item": row.get("Item"),
            "element_code": row.get("Element Code"),
            "element": row.get("Element"),
            "year": row.get("Year"),
            "value": row.get("Value"),
            "unit": row.get("Unit"),
            "flag": row.get("Flag"),
        })
    return {
        "source": "FAOSTAT Crops and livestock products (QCL)",
        "source_url": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "domain": "QCL", "filters": {"area_code": area_code, "item_code": item_code.strip(),
        "element_code": element_code, "start_year": start_year, "end_year": end_year},
        "count": len(normalized), "items": normalized,
        "quality": "OFFICIAL FAOSTAT OBSERVATIONS — CHECK FLAG, UNIT AND AREA BEFORE MODELLING",
        "licence": "FAO terms and dataset-specific notices apply",
    }
