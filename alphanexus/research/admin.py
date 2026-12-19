import time
import requests
from typing import Any, Dict, Optional
import pandas as pd
from alphanexus import get_default_client
from alphanexus.client import Client
from alphanexus.exceptions import APIConnectionError, AlphaNexusError


def _resolve_client(client: Optional[Client]) -> Client:
    return client if client is not None else get_default_client()


def _req(
    c: Client,
    method: str,
    path: str,
    params: Optional[Dict[str, Any]] = None,
    json: Optional[Dict[str, Any]] = None,
    timeout: int = 30,
) -> Dict[str, Any]:
    url = f"{c.base_url}{path}"
    try:
        resp = c.session.request(
            method,
            url,
            headers=c.get_auth_headers(),
            params=params,
            json=json,
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise APIConnectionError(f"Network error calling {path}: {e}")
    if resp.status_code >= 400:
        raise AlphaNexusError(f"API error {resp.status_code} on {path}: {resp.text}")
    return resp.json()


def strategies(
    page: int = 1,
    page_size: int = 50,
    owner: Optional[str] = None,
    asset_class: Optional[str] = None,
    env: Optional[str] = None,
    live_only: bool = False,
    search: Optional[str] = None,
    sort_by: str = "updated",
    sort_dir: str = "desc",
    client: Optional[Client] = None,
) -> Dict[str, Any]:
    """List strategies across all users (Admin only)."""
    c = _resolve_client(client)
    params: Dict[str, Any] = {
        "page": page,
        "page_size": page_size,
        "live_only": live_only,
        "sort_by": sort_by,
        "sort_dir": sort_dir,
    }
    if owner:
        params["owner"] = owner
    if asset_class:
        params["asset_class"] = asset_class
    if env:
        params["env"] = env
    if search:
        params["search"] = search
    return _req(c, "GET", "/api/admin/strategies", params=params)


def versions(strategy_id: str, client: Optional[Client] = None) -> Dict[str, Any]:
    """List all versions and latest runs for a strategy (Admin only)."""
    c = _resolve_client(client)
    return _req(c, "GET", f"/api/admin/strategies/{strategy_id}/versions")


def equity(
    run_id: str,
    resample: str = "1d",
    as_df: bool = True,
    client: Optional[Client] = None,
) -> Any:
    """Fetch IS + OOS equity curve for any run_id (Admin only)."""
    c = _resolve_client(client)
    res = _req(c, "GET", f"/api/admin/runs/{run_id}/equity", params={"resample": resample})
    if not as_df:
        return res

    series = res.get("series") or []
    df = pd.DataFrame(series)
    if df.empty:
        return df
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
    df = df.sort_values("datetime").set_index("datetime")
    df["ret"] = df["value"].pct_change().fillna(0.0)
    df.attrs["run_id"] = res.get("run_id")
    df.attrs["strategy_id"] = res.get("strategy_id")
    df.attrs["strategy_name"] = res.get("strategy_name")
    df.attrs["setup"] = res.get("setup")
    df.attrs["metrics"] = res.get("metrics")
    return df


def status(run_id: str, client: Optional[Client] = None) -> Dict[str, Any]:
    """Check status and summary metrics of a backtest run (Admin only)."""
    c = _resolve_client(client)
    return _req(c, "GET", f"/api/admin/runs/{run_id}/status")


def backtest(
    strategy_id: str,
    start_date: Optional[str] = None,
    oos_start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    cash: Optional[float] = None,
    wait: bool = True,
    timeout: int = 600,
    poll_interval: float = 2.0,
    client: Optional[Client] = None,
) -> Dict[str, Any]:
    """Queue a backtest for any strategy with optional date/cash overrides (Admin only)."""
    c = _resolve_client(client)
    payload: Dict[str, Any] = {}
    if start_date:
        payload["start_date"] = start_date
    if oos_start_date:
        payload["oos_start_date"] = oos_start_date
    if end_date:
        payload["end_date"] = end_date
    if cash is not None:
        payload["cash"] = float(cash)

    resp = _req(c, "POST", f"/api/admin/strategies/{strategy_id}/backtest", json=payload)
    run_id = resp.get("run_id")
    if not wait or not run_id:
        return resp

    deadline = time.time() + timeout
    while time.time() < deadline:
        st = status(run_id, client=c)
        run_status = str(st.get("run_status") or "").lower()
        if run_status == "completed":
            return st
        if run_status in ("failed", "error", "cancelled"):
            raise AlphaNexusError(
                f"Backtest {run_id} ended with status '{run_status}': {st.get('error_message')}"
            )
        time.sleep(poll_interval)

    raise TimeoutError(f"Backtest {run_id} did not complete within {timeout}s")
