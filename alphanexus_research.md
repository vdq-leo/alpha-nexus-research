# alphanexus API Reference & User Guide

`alphanexus` is a Python SDK designed for notebook environments (like Google Colab or local Jupyter) that enables quantitative researchers to interact with the Alpha Nexus platform remotely. It provides tools to fetch historical data, generate vectorized signals using `pandas`/`numpy`, and execute highly scalable server-side backtests.

---

## 1. Initialization

You can initialize the SDK connection using either your account credentials or a session token (legacy mode). Must be called before using any other functions.

### Option A: `alphanexus.login(email, password, base_url)`
**Arguments:**
- `email` (str): Your Alpha Nexus account email.
- `password` (str): Your Alpha Nexus password.
- `base_url` (str): The base URL (e.g., `https://alpha-nexus.the20.sg`).

### Option B: `alphanexus.init(token, base_url)`
**Arguments:**
- `token` (str): Your Alpha Nexus session token.
- `base_url` (str): The base URL (e.g., `https://alpha-nexus.the20.sg`).

**Example:**
```python
import alphanexus as an
import alphanexus.research as anr

# Using Session Token
an.init(token="YOUR_SESSION_TOKEN")

# OR Using Email/Password
# an.login(email="user@example.com", password="password")
```

---

## 2. Data Module (`alphanexus.research.data`)

### `data.history(symbol, asset_class, interval, exchange)`
Fetches historical market data for one or multiple tickers.

**Arguments:**
- `symbol` (str | List[str]): A single ticker (e.g., `'BTCUSDT'`) or a list of tickers (e.g., `['BTCUSDT', 'ETHUSDT']`).
- `asset_class` (str): The asset class (e.g., `'crypto'`, `'stocks'`).
- `interval` (str): The timeframe resolution (e.g., `'1d'`, `'1h'`, `'15m'`).
- `exchange` (str): The exchange platform (e.g., `'binance_futures'`, `'alpaca'`).

**Returns:**
- Returns an `AssetData` dataclass (or a list of `AssetData` objects if a list of symbols was passed).
- Each `AssetData` object contains:
  - `asset.symbol` (str): The symbol of the asset.
  - `asset.info` (dict): Asset metadata (exchange, interval, etc.)
  - `asset.data` (pd.DataFrame): Historical OHLCV dataframe.

**Example:**
```python
import alphanexus.research as anr

btc, eth = anr.data.history(['BTCUSDT', 'ETHUSDT'], asset_class='crypto', interval='1d', exchange='binance_futures')
print(btc.data.head())
```

### `data.tradable_tickers(asset_class)`
Retrieves a list of all tradable tickers supported by the platform for a given asset class.

**Parameters:**
- `asset_class` : *str*
  The asset class (e.g., `'crypto'`, `'commodity'`).
- `client` : *Client, optional*
  Explicit client instance (defaults to global client).

**Returns:**
- `list[dict]` : Metadata dictionaries for each tradable asset.

**Examples:**
```python
tickers = anr.data.tradable_tickers('crypto')
print([t['symbol'] for t in tickers[:5]])
```

---

### `data.capabilities(client=None)`
Return a warehouse-wide summary of supported asset classes, exchanges, historical/live resolutions, COT coverage, and WebSocket streams.

**Parameters:**
- `client` : *Client, optional*

**Returns:**
- `dict` : Summary containing `total_symbols`, `asset_classes`, `cot`, `websocket`, and `ohlcv_quality`.

**Examples:**
```python
caps = anr.data.capabilities()
for ac in caps["asset_classes"]:
    print(ac["asset_class"], ac["exchanges"], ac["backtest_resolutions"])
```

---

### `data.assets(asset_class=None, exchange=None, search=None, has_backtest=None, has_livetrade=None, has_cot=None, limit=100, offset=0, client=None)`
Search and filter the supported asset catalog.

**Parameters:**
- `asset_class` : *str, optional* — `'crypto'`, `'commodity'`, `'equity'`, `'forex'`, `'indices'`.
- `exchange` : *str, optional* — e.g., `'binance_futures'`, `'mxv'`, `'nyse'`, `'kospi'`.
- `search` : *str, optional* — Substring match on `symbol` or `canonical_name`.
- `has_backtest` : *bool, optional* — Filter assets with historical Parquet data.
- `has_livetrade` : *bool, optional* — Filter assets with live Redis/WebSocket feeds.
- `has_cot` : *bool, optional* — Filter assets mapped to CFTC COT contracts.
- `limit` : *int, default 100* — Max rows (1–1000).
- `offset` : *int, default 0* — Pagination offset.

**Returns:**
- `list[dict]` : Asset records with `symbol`, `canonical_name`, `asset_class`, `exchange`, `backtest_resolutions`, `livetrade_resolutions`, `has_cot`, `cot_contract_code`, and `ws_endpoint`.

**Examples:**
```python
# Find all commodities that have COT positioning data
cot_items = anr.data.assets(asset_class="commodity", has_cot=True, limit=50)
```

---

### `data.cot_metadata(client=None)`
Return CFTC Commitment of Traders metadata (families, asset classes, sectors, date coverage, and contract counts).

**Returns:**
- `dict`

**Examples:**
```python
meta = anr.data.cot_metadata()
print(meta["cot"]["families"])  # ['legacy', 'disagg', 'tff', 'cit']
```

---

### `data.cot_markets(asset_class=None, sector=None, search=None, benchmark_only=False, limit=500, client=None)`
List normalized CFTC COT contracts from `dim_market`.

**Parameters:**
- `asset_class` : *str, optional* — e.g., `'COMMODITY'`, `'FOREX'`, `'CRYPTO'`, `'RATES'`.
- `sector` : *str, optional* — e.g., `'metals'`, `'energy'`, `'grains'`.
- `search` : *str, optional* — Search by symbol, underlying, or contract name.
- `benchmark_only` : *bool, default False* — Return only benchmark contracts.
- `limit` : *int, default 500*

**Returns:**
- `list[dict]`

**Examples:**
```python
metals = anr.data.cot_markets(sector="metals", benchmark_only=True)
```

---

### `data.cot_symbol(symbol, family='disagg', scope='COMBINED', limit=52, client=None)`
Fetch unified instrument profile, OHLCV catalog, and recent COT rows for a symbol or CFTC contract code.

**Parameters:**
- `symbol` : *str* — Ticker, alias, or CFTC code (e.g., `'GOLD'`, `'HG'`, `'EURUSD'`, `'088691'`).
- `family` : *{'disagg', 'tff', 'legacy', 'cit'}, default 'disagg'*
- `scope` : *{'COMBINED', 'FUTURES_ONLY'}, default 'COMBINED'*
- `limit` : *int, default 52*

**Returns:**
- `dict`

**Examples:**
```python
info = anr.data.cot_symbol("GOLD", family="disagg", limit=10)
print(info["cftc_contract_code"], info["ohlcv_catalog"])
```

---

### `data.cot_positioning(symbol, family='disagg', scope='COMBINED', start_ts=None, end_ts=None, limit=2000, full=False, client=None)`
Fetch weekly COT net positioning, `%OI`, and 52-week Z-score time series as a `DataFrame`.

**Parameters:**
- `symbol` : *str* — Ticker, alias, or CFTC contract code.
- `family` : *{'disagg', 'tff', 'legacy', 'cit'}, default 'disagg'*
- `scope` : *{'COMBINED', 'FUTURES_ONLY'}, default 'COMBINED'*
- `start_ts`, `end_ts` : *int, optional* — Unix epoch seconds bounds.
- `limit` : *int, default 2000*
- `full` : *bool, default False* — Include all raw CFTC columns if `True`.

**Returns:**
- `pd.DataFrame`

**Examples:**
```python
df_cot = anr.data.cot_positioning("GOLD", family="legacy", limit=260)
print(df_cot[["report_time", "release_time", "noncomm_net", "noncomm_net_zscore_52w"]].tail())
```

---

### `data.cot_latest(family='disagg', scope='COMBINED', asset_class=None, benchmark_only=True, symbol=None, client=None)`
Fetch the latest weekly COT cross-market snapshot (including week-over-week deltas) as a `DataFrame`.

**Parameters:**
- `family` : *{'disagg', 'tff', 'legacy', 'cit'}, default 'disagg'*
- `scope` : *{'COMBINED', 'FUTURES_ONLY'}, default 'COMBINED'*
- `asset_class` : *str, optional*
- `benchmark_only` : *bool, default True*
- `symbol` : *str, optional*

**Returns:**
- `pd.DataFrame`

**Examples:**
```python
latest = anr.data.cot_latest(family="disagg", benchmark_only=True)
print(latest.sort_values("mm_net_zscore_52w", ascending=False).head(10))
```

---

### `data.combined(symbol, interval='1d', exchange=None, family='disagg', scope='COMBINED', start_ts=None, end_ts=None, client=None)`
Fetch lookahead-safe OHLCV + CFTC COT dataset aligned on `release_timestamp <= bar_timestamp`.

**Parameters:**
- `symbol` : *str* — e.g., `'GOLD'`, `'COPPER'`, `'CRUDE_OIL'`, `'EURUSD'`.
- `interval` : *{'1d', '1h', '4h', '15m', '5m', '1m'}, default '1d'*
- `exchange` : *str, optional*
- `family` : *{'disagg', 'tff', 'legacy', 'cit'}, default 'disagg'*
- `scope` : *{'COMBINED', 'FUTURES_ONLY'}, default 'COMBINED'*
- `start_ts`, `end_ts` : *int, optional* — Unix epoch seconds bounds.

**Returns:**
- `AssetData` — Ready to pass directly to `anr.backtest.build_position()`.

**Examples:**
```python
gold = anr.data.combined("GOLD", interval="1d", family="disagg")
df = gold.data
```

---

### `data.hub_metadata(client=None)`
Fetch Commodity Hub metadata: dataset row counts, date ranges, filters, and snake_case `asset_classes`, `sectors`, and `sources`.

**Returns:**
- `dict`

**Examples:**
```python
meta = anr.data.hub_metadata()
print(meta["datasets"].keys())
print(meta["series"]["sectors"])
```

---

### `data.hub_series(asset_class=None, sector=None, source=None, symbol=None, search=None, limit=500, client=None)`
Filter normalized non-COT series metadata from `dim_series`.

**Parameters:**
- `asset_class` : *str, optional* — `'climate'`, `'commodity'`, `'macro'`.
- `sector` : *str, optional* — `'energy'`, `'grains_and_oilseeds'`, `'inventory'`, `'macro_and_rates'`, `'metals'`, `'other'`, `'softs'`, `'weather_and_climate'`.
- `source` : *str, optional* — `'cme_bulletin'`, `'eia'`, `'fed_h10'`, `'noaa_cpc'`, `'us_drought_monitor'`, `'us_treasury'`, `'world_bank_pink_sheet'`.
- `symbol` : *str, optional* — e.g., `'HG'`, `'GC'`, `'CL'`.
- `search` : *str, optional*
- `limit` : *int, default 500*

**Returns:**
- `list[dict]`

**Examples:**
```python
grains = anr.data.hub_series(sector="grains_and_oilseeds")
```

---

### `data.hub_data(dataset, symbol=None, source=None, underlying=None, commodity=None, series_id=None, metric=None, area_code=None, start=None, end=None, limit=2000, client=None)`
Query any Commodity Hub Silver dataset as a `pd.DataFrame`.

**Parameters:**
- `dataset` : *{'market_daily_bars', 'world_bank_monthly_prices', 'macro_daily', 'inventory_observations', 'climate_observations', 'fundamental_vintages'}*
- `symbol` : *str, optional* — e.g., `'HG'`, `'GC'`, `'CL'`.
- `source` : *str, optional* — e.g., `'fed_h10'`, `'us_treasury'`, `'eia'`, `'noaa_cpc'`, `'us_drought_monitor'`, `'world_bank_pink_sheet'`.
- `underlying`, `commodity`, `series_id`, `metric`, `area_code` : *str, optional* — Dataset-specific filters.
- `start`, `end` : *str, optional* — Date bounds in `'YYYY-MM-DD'`.
- `limit` : *int, default 2000* — Max rows (1–20000).

**Returns:**
- `pd.DataFrame`

**Examples:**
```python
usd = anr.data.hub_data("macro_daily", source="fed_h10", start="2024-01-01")
wb_copper = anr.data.hub_data("world_bank_monthly_prices", symbol="HG", start="2020-01-01")
eia_oil = anr.data.hub_data("inventory_observations", source="eia", start="2024-01-01")
drought = anr.data.hub_data("climate_observations", source="us_drought_monitor", start="2024-01-01")
```

---

### Unified Alt-Data Plugins (Factory Parity — Recommended)

These functions query the **exact same point-in-time Alt-Data pipeline** used by `ctx.add_alt(...)` in Factory Backtest, Optimization, PaperTrade, and RealTrade. Every row is indexed by its public UTC `release_ts` (`datetime64[ns]`), eliminating lookahead bias.

#### `data.alt_plugins(client=None)`
List all registered Alt-Data datasets, including their cadence, release schedule, sample targets, available fields, and query parameters.

**Returns:** `list[dict]`

#### `data.alt_targets(dataset, tier="silver", client=None)`
List all available targets inside a dataset (for example, all 116 COT markets across `COMMODITY`, `CRYPTO`, `EQUITY`, `FOREX`, and `RATES`, or all `macro` / `cme_bars` / `world_bank` / `climate` targets).

**Parameters:**
- `dataset` : *str* — `'cot'`, `'snd'`, `'inventory'`, `'macro'`, `'cme_bars'`, `'world_bank'`, `'climate'`, or a custom derived dataset.
- `tier` : *str, default `'silver'`* — `'silver'` (Raw/Base) or `'gold'` (Derived/Curated).

**Returns:** `list[dict]` — Each item includes `target`, `name`, `category`, and (for `cot`) `recommended_family` (`'disagg'` vs `'tff'`).

#### `data.alt_check(dataset, target, tier="silver", client=None, **params)`
Run point-in-time, monotonicity, freshness, and anti-lookahead (`release_ts >= obs_timestamp`) checks on an Alt-Data feed.

**Returns:** `dict`

#### `data.alt_data(dataset, target, tier="silver", start=None, end=None, limit=None, raw_ohlcv=False, client=None, **params)`
Fetch an Alt-Data feed as a UTC `datetime`-indexed `pd.DataFrame` matching Factory's `PyAltFeed.df()`.

**Parameters:**
- `dataset` : *str* — Dataset name (`'cot'`, `'trading_data'`, `'premium_index'`, `'snd'`, `'inventory'`, `'macro'`, `'cme_bars'`, `'world_bank'`, `'climate'`, etc.).
- `target` : *str* — Target symbol / series / region (e.g. `'SILVER'`, `'BTC'`, `'ES'`, `'US10Y_REAL'`, `'CL'`, `'SI'`, `'CONUS'`).
- `tier` : *str, default `'silver'`* — `'silver'` (Raw/Base) or `'gold'` (Derived/Curated).
- `start`, `end` : *int | float | str | pd.Timestamp, optional* — Start/end filter (ISO date string or UTC epoch seconds).
- `limit` : *int, optional* — Return the latest `N` releases.
- `raw_ohlcv` : *bool, default False* — Keep internal Go-engine adapter columns (`Open/High/Low/Close/Volume`).
- `**params` : Dataset-specific options (e.g. `resolution='1h'` for `trading_data`, `family='disagg'` or `family='tff'`, `scope='COMBINED'`).

**Examples:**
```python
import pandas as pd
import alphanexus.research as anr

# 1. Discover datasets & targets
plugins = anr.data.alt_plugins()
cot_markets = anr.data.alt_targets("cot")

# 2. Fetch point-in-time Alt-Data (zero lookahead)
silver_cot = anr.data.alt_data("cot", "SILVER", family="disagg")
btc_cot    = anr.data.alt_data("cot", "BTC", family="tff")
btc_td     = anr.data.alt_data("trading_data", "BTCUSDT", resolution="1h", start="2025-10-01")
btc_pi     = anr.data.alt_data("premium_index", "BTCUSDT", resolution="1h", start="2024-01-01")
real10y    = anr.data.alt_data("macro", "US10Y_REAL", start="2024-01-01")

# 3. Align weekly COT onto 1h SIE bars without lookahead using merge_asof
sie = anr.data.history("SIE", asset_class="commodity", interval="1h", exchange="mxv")
px = sie.data.sort_values("datetime")
px["datetime"] = pd.to_datetime(px["datetime"]).dt.tz_localize(None)
merged = pd.merge_asof(
    px,
    silver_cot[["m_money_net_pct_oi", "open_interest"]].reset_index(),
    on="datetime",
    direction="backward",
)
```

---

## 3. Helper Module (`alphanexus.research.helper`)

### `helper.merge_data(assets, target_col)`
A powerful utility to horizontally merge a specific column from multiple `AssetData` objects into a single wide-format DataFrame. This is crucial for **cross-sectional/vectorized** signal generation (e.g., momentum across 50 assets).

**Arguments:**
- `assets` (List[AssetData]): A list of `AssetData` objects fetched via `anr.data.history()`.
- `target_col` (str, default='close'): The OHLCV column to extract from each asset's data.

**Returns:**
- `pd.DataFrame`: A time-indexed DataFrame where each column corresponds to an asset's symbol.

**Example:**
```python
# Merge all 'close' prices into a single dataframe
df_close = anr.helper.merge_data([btc, eth], target_col='close')
# df_close now has columns: 'BTCUSDT', 'ETHUSDT'

# Vectorized signal generation across all assets instantly
momentum = df_close.pct_change(30)
signals = np.where(momentum > 0, 1.0, 0.0)
signals_df = pd.DataFrame(signals, index=df_close.index, columns=df_close.columns)
```

---

## 4. Backtest Module (`alphanexus.research.backtest`)

### `backtest.build_position(asset, position_series)`
Bundles your raw Pandas Series containing target positions (weights or signal values) with the corresponding asset metadata, preparing it for the backtest engine.

**Arguments:**
- `asset` (AssetData | List[AssetData]): The asset(s) metadata object.
- `position_series` (pd.Series | List[pd.Series]): A time-series indicating your desired position size/weight.
  - `1.0` means 100% long, `-0.5` means 50% short, `0.0` means flat.

**Returns:**
- `PositionTarget` (or `List[PositionTarget]`): An internal dataclass ready to be fed to `backtest.run()`.

**Example:**
```python
# Bulk build targets by iterating over the dataframe columns
position_series_list = [signals_df[asset.symbol] for asset in assets]
multi_targets = anr.backtest.build_position(assets, position_series_list)
```

### `backtest.run(positions, capital, broker, auto_normalize)`
Submits the `PositionTarget` objects to the Alpha Nexus backend engine for vectorized execution.

**Arguments:**
- `positions` (PositionTarget | List[PositionTarget]): The targets generated from `build_position()`.
- `capital` (float, default=100000.0): The starting portfolio equity.
- `broker` (str, default="backtest_default"): The broker configuration ID to use for realistic fee/slippage calculation (e.g., `'binance_futures'`).
- `auto_normalize` (bool, default=True): If `True`, the engine will automatically scale down position sizes proportionally if the sum of absolute weights exceeds `1.0` (100% equity). E.g., if you request 100% BTC and 100% ETH, the engine executes 50% BTC and 50% ETH to prevent margin rejection.

**Returns:**
- `VectorizedResult`: An object containing the backtest statistics, time-series arrays, and interactive plotting capabilities.

**Example:**
```python
results = anr.backtest.run(positions=multi_targets, broker="binance_futures", auto_normalize=True)
```

---

## 5. Result Visualization (`VectorizedResult`)

The `VectorizedResult` object returned by `backtest.run()` provides immediate access to performance metrics and charts.

### `results.summary()`
Prints a comprehensive statistics table in the notebook (CAGR, Sharpe, Drawdown, Win Rate, Alpha, Beta, etc.).

### `results.rolling_summary()`
Returns a `pd.DataFrame` containing the yearly rolling performance breakdown. Useful for evaluating the strategy's consistency over time.

### `results.plot(drop_series=None)`
Renders an interactive, dual-panel Plotly chart directly in the notebook.
- **Top Panel:** Displays Strategy Equity, Gross Equity, and Benchmark curves.
- **Bottom Panel:** A dropdown menu allowing you to inspect:
  - Daily Drawdown
  - Portfolio Exposure %
  - Portfolio Turnover
  - Daily Asset Weights
  - Cumulative Trading Fees
  - Rolling Sharpe / Beta
  
**Arguments:**
- `drop_series` (List[str], optional): Specify trace keys you want to hide from the dropdown (e.g., `drop_series=['daily_weights']`).

**Raw Time-Series Access:**
You can directly access raw data arrays via properties:
- `results.strategy_equity`
- `results.drawdown`
- `results.portfolio_turnover`
- `results.daily_weights` (A `pd.DataFrame` showing each asset's weight over time).
