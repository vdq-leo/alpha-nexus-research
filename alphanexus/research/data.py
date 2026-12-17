import io
import logging
import pandas as pd
from typing import Union, List, Optional
from alphanexus.client import Client
from alphanexus import get_default_client
from alphanexus.models import AssetData
from alphanexus.exceptions import APIConnectionError, AlphaNexusError

logger = logging.getLogger("alphanexus.research.data")

MAX_RESEARCH_END_TS = 1767225599  # 2025-12-31 23:59:59 UTC
MAX_RESEARCH_END_DATE = "2025-12-31"
_MAX_RESEARCH_CUTOFF = pd.Timestamp("2025-12-31 23:59:59", tz="UTC")


def _clamp_end_ts(val: Optional[Union[int, float, str, pd.Timestamp]]) -> int:
    ts = _to_epoch_sec(val)
    return min(ts, MAX_RESEARCH_END_TS) if ts is not None else MAX_RESEARCH_END_TS


def _cap_df_to_2025(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    if isinstance(df.index, pd.DatetimeIndex):
        idx = df.index.tz_localize("UTC") if df.index.tz is None else df.index.tz_convert("UTC")
        return df.loc[idx <= _MAX_RESEARCH_CUTOFF]
    for col in ("datetime", "timestamp", "date", "time", "release_time", "obs_date", "trade_date"):
        if col in df.columns:
            ts = pd.to_datetime(df[col], utc=True, errors="coerce")
            return df.loc[ts.isna() | (ts <= _MAX_RESEARCH_CUTOFF)]
    return df

def history(
    symbol: Union[str, List[str]], 
    asset_class: str, 
    interval: str, 
    exchange: str = 'binance',
    client: Optional[Client] = None
) -> Union[AssetData, List[AssetData]]:
    """
    Fetch historical data from the Alpha Nexus Data Warehouse.
    
    Args:
        symbol (str or list of str): The trading symbol (e.g., 'BTCUSDT') or list of symbols.
        asset_class (str): The asset class (e.g., 'crypto', 'stocks').
        interval (str): Timeframe (e.g., '1h', '1d').
        exchange (str, optional): Exchange name (e.g., 'binance').
        client (Client, optional): Explicit client to use (defaults to global client).
        
    Returns:
        AssetData or List[AssetData]: An object containing metadata and historical OHLCV data.
    """
    if client is None:
        client = get_default_client()
        
    if isinstance(symbol, list):
        return [history(sym, asset_class, interval, exchange, client) for sym in symbol]
        
    endpoint = f"{client.base_url}/api/research/data"
    params = {
        "symbol": symbol,
        "asset_class": asset_class,
        "interval": interval,
        "exchange": exchange
    }
    
    logger.info(f"Fetching data for {symbol} ({interval})...")
    
    try:
        resp = client.session.get(endpoint, params=params, headers=client.get_auth_headers())
        
        if resp.status_code != 200:
            raise APIConnectionError(f"Failed to fetch data: {resp.status_code} - {resp.text}")
            
        df = _cap_df_to_2025(pd.read_parquet(io.BytesIO(resp.content)))
        return AssetData(info=params, data=df)
    except Exception as e:
        logger.error(f"Error fetching history for {symbol}: {e}")
        raise

def tradable_tickers(asset_class: str, client: Optional[Client] = None) -> List[dict]:
    """
    Fetch all tradable tickers for a specific asset class.
    
    Args:
        asset_class (str): The asset class (e.g., 'crypto', 'stocks').
        client (Client, optional): Explicit client to use.
        
    Returns:
        List[dict]: A list of dictionaries containing ticker metadata.
    """
    if client is None:
        client = get_default_client()
        
    endpoint = f"{client.base_url}/api/assets/{asset_class}/tradable_tickers"
    
    logger.info(f"Fetching tradable tickers for {asset_class}...")
    try:
        resp = client.session.get(endpoint, headers=client.get_auth_headers())
        
        if resp.status_code != 200:
            raise APIConnectionError(f"Failed to fetch tickers: {resp.status_code} - {resp.text}")
            
        data = resp.json()
        if data.get('status') == 'success':
            tickers = data.get('tickers', [])
            allowed_keys = {
                "symbol", "asset_class", "name", "exchange", 
                "timezone", "calendar", "currency", "region", 
                "backtest_resolutions"
            }
            results = []
            for t in tickers:
                filtered = {}
                for k, v in t.items():
                    if k == "exchange":
                        filtered["broker_id"] = v
                    elif k in allowed_keys and k != "exchange":
                        filtered[k] = v
                results.append(filtered)
            return results
        else:
            raise AlphaNexusError(f"Error fetching tickers: {data}")
    except Exception as e:
        logger.error(f"Error fetching tradable tickers: {e}")
        raise


def _request_warehouse(
    path: str,
    params: Optional[dict] = None,
    client: Optional[Client] = None,
    as_parquet: bool = False,
):
    """Execute a GET request against a research proxy endpoint and parse JSON or Parquet."""
    if client is None:
        client = get_default_client()
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}
    if as_parquet:
        clean_params["format"] = "parquet"
    endpoint = f"{client.base_url}{path}"
    try:
        resp = client.session.get(endpoint, params=clean_params, headers=client.get_auth_headers())
        if resp.status_code != 200:
            raise APIConnectionError(f"Request failed ({path}): {resp.status_code} - {resp.text}")
        if as_parquet:
            return pd.read_parquet(io.BytesIO(resp.content))
        return resp.json()
    except Exception as e:
        logger.error(f"Error requesting {path}: {e}")
        raise


def capabilities(client: Optional[Client] = None) -> dict:
    """Return supported asset classes, exchanges, resolutions, COT coverage, and live WS metadata."""
    return _request_warehouse("/api/research/capabilities", client=client)


def assets(
    asset_class: Optional[str] = None,
    exchange: Optional[str] = None,
    search: Optional[str] = None,
    has_backtest: Optional[bool] = None,
    has_livetrade: Optional[bool] = None,
    has_cot: Optional[bool] = None,
    limit: int = 100,
    offset: int = 0,
    client: Optional[Client] = None,
) -> List[dict]:
    """Search supported assets with resolution availability, COT mapping, and WS feed info."""
    data = _request_warehouse(
        "/api/research/assets",
        params={
            "asset_class": asset_class,
            "exchange": exchange,
            "search": search,
            "has_backtest": has_backtest,
            "has_livetrade": has_livetrade,
            "has_cot": has_cot,
            "limit": limit,
            "offset": offset,
        },
        client=client,
    )
    return data.get("assets", [])


def cot_metadata(client: Optional[Client] = None) -> dict:
    """Fetch COT families, asset classes, sectors, date coverage, and contract counts."""
    data = _request_warehouse("/api/research/cot/metadata", client=client)
    return data.get("data", data)


def cot_markets(
    asset_class: Optional[str] = None,
    sector: Optional[str] = None,
    search: Optional[str] = None,
    benchmark_only: bool = False,
    limit: int = 500,
    client: Optional[Client] = None,
) -> List[dict]:
    """List normalized CFTC COT contracts from dim_market."""
    data = _request_warehouse(
        "/api/research/cot/markets",
        params={
            "asset_class": asset_class,
            "sector": sector,
            "search": search,
            "benchmark_only": benchmark_only,
            "limit": limit,
        },
        client=client,
    )
    return data.get("data", data.get("markets", []))


def cot_symbol(
    symbol: str,
    family: str = "disagg",
    scope: str = "COMBINED",
    limit: int = 52,
    client: Optional[Client] = None,
) -> dict:
    """Fetch unified profile, OHLCV availability, and recent COT rows for a symbol or contract code."""
    data = _request_warehouse(
        f"/api/research/cot/symbol/{symbol}",
        params={
            "family": family,
            "scope": scope,
            "limit": limit,
        },
        client=client,
    )
    return data.get("data", data)


def cot_positioning(
    symbol: str,
    family: str = "disagg",
    scope: str = "COMBINED",
    start_ts: Optional[int] = None,
    end_ts: Optional[int] = None,
    limit: int = 2000,
    full: bool = False,
    client: Optional[Client] = None,
) -> pd.DataFrame:
    """Fetch computed COT net positioning, %OI, and Z-score metrics as a DataFrame (capped at 2025-12-31)."""
    df = _request_warehouse(
        "/api/research/cot/positioning",
        params={
            "symbol": symbol,
            "family": family,
            "scope": scope,
            "start_ts": start_ts,
            "end_ts": _clamp_end_ts(end_ts),
            "limit": limit,
            "full": full,
        },
        client=client,
        as_parquet=True,
    )
    return _cap_df_to_2025(df)


def cot_latest(
    family: str = "disagg",
    scope: str = "COMBINED",
    asset_class: Optional[str] = None,
    benchmark_only: bool = True,
    symbol: Optional[str] = None,
    client: Optional[Client] = None,
) -> pd.DataFrame:
    """Fetch latest cross-market CFTC COT snapshot as a DataFrame."""
    data = _request_warehouse(
        "/api/research/cot/latest",
        params={
            "family": family,
            "scope": scope,
            "asset_class": asset_class,
            "benchmark_only": benchmark_only,
            "symbol": symbol,
        },
        client=client,
    )
    return pd.DataFrame(data.get("data", []))


def combined(
    symbol: str,
    interval: str = "1d",
    exchange: Optional[str] = None,
    family: str = "disagg",
    scope: str = "COMBINED",
    start_ts: Optional[int] = None,
    end_ts: Optional[int] = None,
    client: Optional[Client] = None,
) -> AssetData:
    """Fetch point-in-time joined OHLCV + CFTC COT data as an AssetData object."""
    params = {
        "symbol": symbol,
        "interval": interval,
        "exchange": exchange,
        "family": family,
        "scope": scope,
        "start_ts": start_ts,
        "end_ts": _clamp_end_ts(end_ts),
    }
    df = _cap_df_to_2025(_request_warehouse("/api/research/combined", params=params, client=client, as_parquet=True))
    return AssetData(info={k: v for k, v in params.items() if v is not None}, data=df)


def hub_metadata(client: Optional[Client] = None) -> dict:
    """Fetch Commodity Hub datasets, row counts, date ranges, and dim_series summary."""
    data = _request_warehouse("/api/research/commodity-hub/metadata", client=client)
    return data.get("data", data)


def hub_series(
    asset_class: Optional[str] = None,
    sector: Optional[str] = None,
    source: Optional[str] = None,
    symbol: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 500,
    client: Optional[Client] = None,
) -> List[dict]:
    """List normalized Commodity Hub series from dim_series."""
    data = _request_warehouse(
        "/api/research/commodity-hub/series",
        params={
            "asset_class": asset_class,
            "sector": sector,
            "source": source,
            "symbol": symbol,
            "search": search,
            "limit": limit,
        },
        client=client,
    )
    return data.get("data", [])


def hub_data(
    dataset: str,
    symbol: Optional[str] = None,
    source: Optional[str] = None,
    underlying: Optional[str] = None,
    commodity: Optional[str] = None,
    series_id: Optional[str] = None,
    metric: Optional[str] = None,
    area_code: Optional[str] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
    limit: int = 2000,
    client: Optional[Client] = None,
) -> pd.DataFrame:
    """Fetch a Commodity Hub Silver dataset (world_bank_monthly_prices, macro_daily, inventory_observations, climate_observations, market_daily_bars, fundamental_vintages) as a DataFrame."""
    capped_end = MAX_RESEARCH_END_DATE if (not end or str(end).strip() > MAX_RESEARCH_END_DATE) else str(end).strip()
    return _cap_df_to_2025(_request_warehouse(
        f"/api/research/commodity-hub/data/{dataset}",
        params={
            "symbol": symbol,
            "source": source,
            "underlying": underlying,
            "commodity": commodity,
            "series_id": series_id,
            "metric": metric,
            "area_code": area_code,
            "start": start,
            "end": capped_end,
            "limit": limit,
        },
        client=client,
        as_parquet=True,
    ))


def _to_epoch_sec(val: Optional[Union[int, float, str, pd.Timestamp]]) -> Optional[int]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val)
    ts = pd.Timestamp(val)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    else:
        ts = ts.tz_convert("UTC")
    return int(ts.timestamp())


def alt_plugins(client: Optional[Client] = None) -> List[dict]:
    """
    List all registered Alt-Data datasets (cadence, release schedule, sample targets, and fields).
    Matches the exact datasets available to `ctx.add_alt(...)` in Factory strategies.
    """
    res = _request_warehouse("/api/research/alt/plugins", client=client)
    return res.get("plugins", [])


def alt_targets(
    dataset: str,
    tier: str = "silver",
    client: Optional[Client] = None,
) -> List[dict]:
    """
    List all available targets/assets inside an Alt-Data dataset (e.g. all 116 COT symbols).
    """
    res = _request_warehouse(
        "/api/research/alt/targets",
        params={"dataset": dataset, "tier": tier},
        client=client,
    )
    return res.get("targets", [])


def alt_check(
    dataset: str,
    target: str,
    tier: str = "silver",
    client: Optional[Client] = None,
    **params,
) -> dict:
    """
    Run point-in-time & anti-lookahead validation on an Alt-Data feed.
    """
    q = {"dataset": dataset, "target": target, "tier": tier, **params}
    res = _request_warehouse("/api/research/alt/check", params=q, client=client)
    return res.get("report", res)


def alt_data(
    dataset: str,
    target: str,
    tier: str = "silver",
    start: Optional[Union[int, float, str, pd.Timestamp]] = None,
    end: Optional[Union[int, float, str, pd.Timestamp]] = None,
    limit: Optional[int] = None,
    raw_ohlcv: bool = False,
    client: Optional[Client] = None,
    **params,
) -> pd.DataFrame:
    """
    Fetch an Alt-Data feed using the exact same point-in-time pipeline as Factory's `ctx.add_alt(...)`.

    - Indexed by UTC `datetime` (public `release_ts`, zero lookahead bias).
    - Strips internal dummy `Open/High/Low/Close/Volume` columns by default (`raw_ohlcv=False`).

    Example:
        cot = alphanexus.research.data.alt_data("cot", "SILVER", family="disagg")
        btc_cot = alphanexus.research.data.alt_data("cot", "BTC", family="tff")
        r10 = alphanexus.research.data.alt_data("macro", "US10Y_REAL")
    """
    q = {
        "dataset": dataset,
        "target": target,
        "tier": tier,
        "start_ts": _to_epoch_sec(start),
        "end_ts": _clamp_end_ts(end),
        "limit": limit,
        **params,
    }
    df = _cap_df_to_2025(_request_warehouse("/api/research/alt", params=q, client=client, as_parquet=True))
    if not raw_ohlcv and not df.empty:
        dummy_cols = [c for c in ("Open", "High", "Low", "Close", "Volume") if c in df.columns]
        if dummy_cols:
            df = df.drop(columns=dummy_cols)
    return df



