"""数据源层：从 Yahoo Finance / FRED 取数，本地 parquet 缓存。

设计原则（对新手友好）：
- Yahoo 用原生 chart API（不依赖 yfinance，更稳）。本网络已验证可用。
- FRED 用免费 CSV 端点，无需 API key。若网络不可达（如被墙），自动返回 None，
  上层会优雅降级（该指标标记为「数据缺失」，综合评分自动重新归一化）。
- 所有序列落地缓存到 data/cache/*.parquet，默认 1 天内不重复请求。
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import pandas as pd
import requests

# 缓存目录：backend/data/cache
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CACHE_DIR = DATA_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

CACHE_TTL_SECONDS = 24 * 3600  # 缓存有效期 1 天
_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def _cache_path(key: str) -> Path:
    safe = key.replace("^", "_").replace("/", "_").replace(":", "_")
    return CACHE_DIR / f"{safe}.parquet"


def _fresh(path: Path) -> bool:
    return path.exists() and (time.time() - path.stat().st_mtime) < CACHE_TTL_SECONDS


def _read_cache(key: str) -> Optional[pd.Series]:
    p = _cache_path(key)
    if p.exists():
        try:
            df = pd.read_parquet(p)
            return df["value"]
        except Exception:
            return None
    return None


def _write_cache(key: str, s: pd.Series) -> None:
    try:
        s.to_frame("value").to_parquet(_cache_path(key))
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Yahoo Finance
# --------------------------------------------------------------------------- #
def fetch_yahoo(symbol: str, *, force: bool = False) -> Optional[pd.Series]:
    """取 Yahoo 某标的的每日收盘价（全历史），返回 date->close 的 Series。"""
    key = f"yahoo:{symbol}"
    if not force and _fresh(_cache_path(key)):
        cached = _read_cache(key)
        if cached is not None:
            return cached

    period2 = int(time.time())
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?period1=0&period2={period2}&interval=1d"
    )
    try:
        r = requests.get(url, headers=_HEADERS, timeout=20)
        r.raise_for_status()
        result = r.json()["chart"]["result"][0]
        ts = result["timestamp"]
        quote = result["indicators"]["quote"][0]
        close = quote["close"]
        idx = pd.to_datetime(ts, unit="s").normalize()
        s = pd.Series(close, index=idx, name=symbol).dropna()
        s = s[~s.index.duplicated(keep="last")].sort_index()
        _write_cache(key, s)
        return s
    except Exception as exc:  # noqa: BLE001
        print(f"  [yahoo] {symbol} 取数失败：{exc}；尝试用缓存")
        return _read_cache(key)


# --------------------------------------------------------------------------- #
# FRED（免费 CSV 端点，无需 key；被墙时自动失败 -> None）
# --------------------------------------------------------------------------- #
def fetch_fred(series_id: str, *, force: bool = False) -> Optional[pd.Series]:
    """取 FRED 序列。网络不可达时返回缓存或 None（不抛异常）。"""
    key = f"fred:{series_id}"
    if not force and _fresh(_cache_path(key)):
        cached = _read_cache(key)
        if cached is not None:
            return cached

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = requests.get(url, headers=_HEADERS, timeout=15)
        r.raise_for_status()
        from io import StringIO

        df = pd.read_csv(StringIO(r.text))
        df.columns = ["date", "value"]
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        s = df.dropna().set_index("date")["value"].rename(series_id)
        _write_cache(key, s)
        return s
    except Exception as exc:  # noqa: BLE001
        print(f"  [fred] {series_id} 不可达（{type(exc).__name__}）；该指标将降级跳过")
        return _read_cache(key)


# --------------------------------------------------------------------------- #
# multpl.com（估值：Shiller CAPE / 标普 PE，月度长历史，免费可达）
# --------------------------------------------------------------------------- #
import re as _re

_MULTPL_URLS = {
    "cape": "https://www.multpl.com/shiller-pe/table/by-month",
    "sp500_pe": "https://www.multpl.com/s-p-500-pe-ratio/table/by-month",
}
_MULTPL_ROW = _re.compile(
    r"<td>([A-Z][a-z]{2} \d{1,2}, \d{4})</td>\s*<td>\s*(?:&#x2002;)?\s*([\d.]+)")


def fetch_multpl(metric: str, *, force: bool = False) -> Optional[pd.Series]:
    key = f"multpl:{metric}"
    if not force and _fresh(_cache_path(key)):
        cached = _read_cache(key)
        if cached is not None:
            return cached
    try:
        r = requests.get(_MULTPL_URLS[metric], headers=_HEADERS, timeout=15)
        r.raise_for_status()
        rows = _MULTPL_ROW.findall(r.text)
        if not rows:
            return _read_cache(key)
        dates = pd.to_datetime([d for d, _ in rows])
        vals = [float(v) for _, v in rows]
        s = pd.Series(vals, index=dates, name=metric).sort_index()
        s = s[~s.index.duplicated(keep="last")]
        _write_cache(key, s)
        return s
    except Exception as exc:  # noqa: BLE001
        print(f"  [multpl] {metric} 取数失败：{exc}；该指标降级跳过")
        return _read_cache(key)


# --------------------------------------------------------------------------- #
# 统一取数：一次性拉取所有需要的原始序列，组成 bundle
# --------------------------------------------------------------------------- #
# Yahoo 标的
YAHOO_TICKERS = {
    "spx": "^GSPC",   # 标普500
    "vix": "^VIX",    # 波动率
    "tnx": "^TNX",    # 10年期国债收益率(%)
    "irx": "^IRX",    # 13周(3月)国债收益率(%)
    "hyg": "HYG",     # 高收益债 ETF
    "ief": "IEF",     # 7-10年国债 ETF
    "lqd": "LQD",     # 投资级债 ETF
    "rsp": "RSP",     # 标普等权 ETF（广度代理）
    "spy": "SPY",     # 标普市值加权 ETF
    "vix3m": "^VIX3M",  # 3个月 VIX（期限结构）
    "skew": "^SKEW",    # CBOE SKEW 尾部风险
    "tlt": "TLT",       # 20年+ 国债 ETF（避险需求）
}
# FRED 序列（被墙时自动缺失）
FRED_SERIES = {
    "cpi": "CPIAUCSL",
    "unrate": "UNRATE",
    "sahm": "SAHMCURRENT",
    "nyfed_recprob": "RECPROUSM156N",
    "nfci": "NFCI",
    "hy_oas": "BAMLH0A0HYM2",
    "ig_oas": "BAMLC0A0CM",
    "sloos": "DRTSCILM",
    "ipman": "IPMAN",
}


def get_bundle(force: bool = False) -> dict[str, pd.Series]:
    """拉取所有原始序列。缺失的键不会出现在返回 dict 中。"""
    bundle: dict[str, pd.Series] = {}
    print("拉取 Yahoo 数据 ...")
    for name, sym in YAHOO_TICKERS.items():
        s = fetch_yahoo(sym, force=force)
        if s is not None and len(s) > 0:
            bundle[name] = s
            print(f"  ✓ {name:6s} {sym:7s} {len(s):>6} 条  最新 {s.index[-1].date()} = {s.iloc[-1]:.2f}")
        else:
            print(f"  ✗ {name:6s} {sym:7s} 缺失")
    print("拉取 FRED 数据（被墙则自动跳过）...")
    for name, sid in FRED_SERIES.items():
        s = fetch_fred(sid, force=force)
        if s is not None and len(s) > 0:
            bundle[name] = s
            print(f"  ✓ {name:14s} {sid:14s} {len(s):>5} 条")
    print("拉取 multpl 估值数据 ...")
    for name in _MULTPL_URLS:
        s = fetch_multpl(name, force=force)
        if s is not None and len(s) > 0:
            bundle[name] = s
            print(f"  ✓ {name:14s} {len(s):>5} 条  最新 {s.index[-1].date()} = {s.iloc[-1]}")
    return bundle
