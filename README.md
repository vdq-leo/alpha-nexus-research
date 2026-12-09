# alphanexus

A Python research SDK for the **Alpha Nexus** platform. Designed for notebook environments (Google Colab, Jupyter) to seamlessly fetch historical data and execute vectorized backtests using the remote Alpha Nexus engine.

## Installation

```bash
pip install alphanexus
```

Or, to install the latest development version directly from GitHub:

```bash
pip install git+https://github.com/vdq-leo/alpha-nexus-research.git
# In Google Colab (avoids overwriting Colab's preinstalled pandas/numpy):
pip install --no-deps --force-reinstall --no-cache-dir git+https://github.com/vdq-leo/alpha-nexus-research.git -q
```

## Authentication

You can authenticate using your account credentials or a session token (legacy mode) from the Alpha Nexus UI.

```python
import alphanexus as an

# Option A: Login with Email/Password
an.login(email="YOUR_EMAIL", password="YOUR_PASSWORD")

# Option B: Initialize with a Session Token
an.init(token="YOUR_SESSION_TOKEN")

print("Connected to Alpha Nexus Research!")
```

---

## Quick Start

### Example 1: Multi-Asset Momentum Strategy

```python
import alphanexus as an
import alphanexus.research as anr
import pandas as pd
import numpy as np

# 1. Authenticate
an.login(email="user@example.com", password="password")

# 2. Fetch historical data
btc = anr.data.history("BTCUSDT", asset_class="crypto", interval="1d", exchange="binance_futures")
eth = anr.data.history("ETHUSDT", asset_class="crypto", interval="1d", exchange="binance_futures")
assets = [btc, eth]

# 3. Merge close prices into a single DataFrame
df_close = anr.helper.merge_data(assets, target_col="close")

# 4. Generate signals: go long if 30-day return > 0, short if < 0
momentum = df_close.pct_change(periods=30)
signals = pd.DataFrame(
    data=np.where(momentum > 0, 1.0, np.where(momentum < 0, -1.0, 0.0)),
    index=df_close.index,
    columns=df_close.columns
)
signals.iloc[:30] = 0.0  # Flat during lookback period

# 5. Bundle signals with asset metadata
position_series_list = [signals[a.symbol] for a in assets]
targets = anr.backtest.build_position(assets, position_series_list)

# 6. Run the backtest engine
results = anr.backtest.run(targets, capital=100000.0, broker="binance_futures")

# 7. View results
results.summary()
results.rolling_summary()
results.plot()
```

### Example 2: Single Asset SMA Crossover

```python
import alphanexus as an
import alphanexus.research as anr
import numpy as np
import pandas as pd

an.login(email="user@example.com", password="password")

btc = anr.data.history("BTCUSDT", asset_class="crypto", interval="1d", exchange="binance_futures")

close = btc.data["close"]
fast = close.rolling(20).mean()
slow = close.rolling(50).mean()

# 1 = Long, -1 = Short
position = np.where(fast > slow, 1.0, -1.0)
position_series = pd.Series(position, index=close.index).fillna(0.0)

target = anr.backtest.build_position(btc, position_series)
results = anr.backtest.run(target, capital=100000.0)

results.summary()
results.plot()
```

### Example 3: COT Positioning + Point-in-Time Combined Backtest

```python
import alphanexus as an
import alphanexus.research as anr
import numpy as np
import pandas as pd

an.login(email="user@example.com", password="password")

# 1. Discover assets that have CFTC COT coverage
cot_assets = anr.data.assets(has_cot=True, limit=20)
print([a["symbol"] for a in cot_assets[:5]])

# 2. Fetch lookahead-safe OHLCV + COT joined on release_timestamp <= bar_timestamp
gold = anr.data.combined("GOLD", interval="1d", family="disagg", scope="COMBINED")
df = gold.data
print(df[["datetime", "Close", "mm_net", "mm_net_pct_oi", "mm_net_zscore_52w"]].tail())

# 3. Build a COT Z-score signal (long when Managed Money Z-score > 0.5)
sig = pd.Series(np.where(df["mm_net_zscore_52w"] > 0.5, 1.0, 0.0), index=df["datetime"])
target = anr.backtest.build_position(gold, sig)
results = anr.backtest.run(target, capital=100000.0)
results.summary()
```

### Example 4: Macro, World Bank Prices, Inventories & Climate (Commodity Hub)

```python
import alphanexus.research as anr

# Discover available datasets & snake_case filters
meta = anr.data.hub_metadata()
print(meta["series"]["sectors"])   # ['energy', 'grains_and_oilseeds', 'inventory', 'macro_and_rates', ...]
print(meta["series"]["sources"])   # ['cme_bulletin', 'eia', 'fed_h10', 'noaa_cpc', ...]

# Fetch US Broad Dollar Index (Fed H.10)
usd = anr.data.hub_data("macro_daily", source="fed_h10", start="2024-01-01")

# Fetch World Bank monthly Copper prices
wb_hg = anr.data.hub_data("world_bank_monthly_prices", symbol="HG", start="2020-01-01")

# Fetch EIA crude oil inventories & NOAA RONI climate index
eia = anr.data.hub_data("inventory_observations", source="eia", start="2024-01-01")
roni = anr.data.hub_data("climate_observations", source="noaa_cpc", start="2020-01-01")
```

### Example 5: Unified Alt-Data Plugins (Recommended — Exact Factory Parity)

Use `alt_plugins`, `alt_targets`, and `alt_data` to get the **exact same point-in-time `release_ts`-indexed DataFrames** used by `ctx.add_alt(...)` in Factory strategies (zero lookahead bias):

```python
import alphanexus as an
import alphanexus.research as anr

an.login(email="user@example.com", password="password")

# 1. Discover all Alt-Data datasets, fields, and release schedules
for p in anr.data.alt_plugins():
    print(p["name"], p["cadence"], list(p.get("fields", {}).keys())[:5])

# 2. List all targets inside a dataset (e.g. 116 COT markets across Commodity/Crypto/Equity/FX/Rates)
cot_targets = anr.data.alt_targets("cot")
print([t for t in cot_targets if t["category"] in ("CRYPTO", "EQUITY")])

# 3. Fetch point-in-time aligned Alt-Data (indexed by UTC release datetime)
silver_cot = anr.data.alt_data("cot", "SILVER", family="disagg")
btc_cot    = anr.data.alt_data("cot", "BTC", family="tff")
real10y    = anr.data.alt_data("macro", "US10Y_REAL", start="2024-01-01")
eia_cl     = anr.data.alt_data("inventory", "CL", start="2024-01-01")
snd_si     = anr.data.alt_data("snd", "SI")
btc_oi     = anr.data.alt_data("trading_data", "BTCUSDT", resolution="1h")

# 4. Run anti-lookahead & freshness audit
report = anr.data.alt_check("cot", "BTC", family="tff")
print(report["valid"], report["checks"])
```

---

## API Reference

### Authentication
- `alphanexus.login(email, password, base_url="https://alpha-nexus.the20.sg")`
- `alphanexus.init(token, base_url="https://alpha-nexus.the20.sg")`

### `alphanexus.research.data`

#### OHLCV & Discovery
| Function | Returns | Description |
|---|---|---|
| `history(symbol, asset_class, interval, exchange="binance")` | `AssetData \| list[AssetData]` | Historical OHLCV bars (`datetime`, `Open`, `High`, `Low`, `Close`, `Volume`). |
| `tradable_tickers(asset_class)` | `list[dict]` | List tradable tickers and `backtest_resolutions`. |
| `capabilities()` | `dict` | Warehouse summary: asset classes, exchanges, resolutions, COT & WS coverage. |
| `assets(asset_class=None, exchange=None, search=None, has_backtest=None, has_livetrade=None, has_cot=None, limit=100, offset=0)` | `list[dict]` | Searchable asset catalog with resolution & COT flags. |

#### Unified Alt-Data Plugins (Factory Parity — Recommended)
| Function | Returns | Description |
|---|---|---|
| `alt_plugins()` | `list[dict]` | List all registered Alt-Data datasets (`cot`, `snd`, `inventory`, `macro`, `cme_bars`, `world_bank`, `climate`, plus derived datasets) with fields & release schedules. |
| `alt_targets(dataset, tier="silver")` | `list[dict]` | List all available targets inside a dataset (e.g. `SILVER`, `BTC`, `ES`, `6E`, `ZN`, `US10Y_REAL`, `CL`, `CONUS`). |
| `alt_data(dataset, target, tier="silver", start=None, end=None, limit=None, raw_ohlcv=False, **params)` | `pd.DataFrame` | Fetch point-in-time `release_ts`-indexed Alt-Data matching Factory `ctx.add_alt(...)` (zero lookahead bias). |
| `alt_check(dataset, target, tier="silver", **params)` | `dict` | Run anti-lookahead & freshness validation checks on an Alt-Data feed. |

#### CFTC Commitment of Traders (COT — Legacy Direct)
| Function | Returns | Description |
|---|---|---|
| `cot_metadata()` | `dict` | COT families (`legacy`, `disagg`, `tff`, `cit`), sectors, and date coverage. |
| `cot_markets(asset_class=None, sector=None, search=None, benchmark_only=False, limit=500)` | `list[dict]` | Normalized CFTC contract directory. |
| `cot_symbol(symbol, family="disagg", scope="COMBINED", limit=52)` | `dict` | Unified profile, OHLCV catalog, and recent COT rows for a symbol. |
| `cot_positioning(symbol, family="disagg", scope="COMBINED", start_ts=None, end_ts=None, limit=2000, full=False)` | `pd.DataFrame` | Weekly COT net positioning, `%OI`, and 52w Z-score series. |
| `cot_latest(family="disagg", scope="COMBINED", asset_class=None, benchmark_only=True, symbol=None)` | `pd.DataFrame` | Latest weekly COT snapshot + WoW delta across markets. |
| `combined(symbol, interval="1d", exchange=None, family="disagg", scope="COMBINED", start_ts=None, end_ts=None)` | `AssetData` | Lookahead-safe OHLCV + COT join (`release_timestamp <= bar_timestamp`). |

#### Commodity Hub (Macro, Prices, Inventories & Climate)
| Function | Returns | Description |
|---|---|---|
| `hub_metadata()` | `dict` | Dataset row counts, date ranges, and snake_case `asset_classes`, `sectors`, `sources`. |
| `hub_series(asset_class=None, sector=None, source=None, symbol=None, search=None, limit=500)` | `list[dict]` | Filter normalized `dim_series` catalog. |
| `hub_data(dataset, symbol=None, source=None, underlying=None, commodity=None, series_id=None, metric=None, area_code=None, start=None, end=None, limit=2000)` | `pd.DataFrame` | Query `world_bank_monthly_prices`, `macro_daily`, `inventory_observations`, `climate_observations`, `market_daily_bars`, or `fundamental_vintages`. |

See [alphanexus_research.md](alphanexus_research.md) for full pandas-style parameter & return docs.

### `alphanexus.research.backtest.build_position(asset, position_series)`
Package asset metadata with a signal Series.
- Supports single or list of `AssetData` and `pd.Series`.
- Returns: `PositionTarget` or `list[PositionTarget]`.

### `alphanexus.research.backtest.run(positions, capital, broker, auto_normalize, timeout)`
Submit a vectorized backtest to the remote engine.
- `capital` *(float)*: Starting capital. Default `100000.0`.
- `broker` *(str)*: Fee model. Default `"backtest_default"`.
- `auto_normalize` *(bool)*: Auto-scale weights to sum to 1.0 daily. Default `True`.
- `timeout` *(int)*: Max seconds to wait. Default `300`.
- Returns: `VectorizedResult`.

### `VectorizedResult`
| Method / Attribute | Description |
|---|---|
| `.summary()` | Prints a table of performance statistics |
| `.rolling_summary()` | Returns a DataFrame of yearly rolling performance |
| `.plot(drop_series=[])` | Interactive 2-panel Plotly chart |
| `.strategy_equity` | Equity curve (pd.Series or pd.DataFrame) |
| `.drawdown` | Drawdown series |
| `.rolling_sharpe` | Rolling Sharpe ratio |
| `.rolling_beta` | Rolling Beta |

### `alphanexus.research.helper.merge_data(assets, target_col)`
Merge a column across multiple `AssetData` objects into a wide DataFrame.

---

## Rate Limits

| Endpoint | Limit |
|---|---|
| Historical Data Fetch | 60 requests / minute |
| Backtest Submissions | 10 requests / minute |
| Concurrent Backtests | 1 at a time per user |

---

## License

MIT License © Alpha Nexus / The20.sg
