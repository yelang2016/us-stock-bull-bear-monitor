"""快照层：把所有计算结果组装成前端契约 latest.json / history.json，
并对历史熊市做一次回测校验。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import indicators as ind_mod
from . import regime as reg_mod
from . import scoring as score_mod

# 已知历史熊市（顶 -> 底），用于回测校验
KNOWN_BEARS = [
    ("互联网泡沫", "2000-03-24", "2002-10-09"),
    ("金融危机", "2007-10-09", "2009-03-09"),
    ("新冠", "2020-02-19", "2020-03-23"),
    ("加息熊", "2022-01-03", "2022-10-12"),
]


# --------------------------------------------------------------------------- #
# 历史综合分曲线（月频）
# --------------------------------------------------------------------------- #
def _roll_pct(monthly: pd.Series, higher_dangerous: bool, win: int = 240,
              minp: int = 36) -> pd.Series:
    directed = monthly if higher_dangerous else -monthly
    return directed.rolling(win, min_periods=minp).apply(
        lambda x: float((x <= x[-1]).mean() * 100.0), raw=True)


def _composite_history(bundle: dict) -> pd.Series:
    """用长历史、价格类指标合成月频综合分（等权可得项）。"""
    cols = {}
    def m(name):  # 月末值
        return bundle[name].resample("ME").last() if name in bundle else None

    spx = m("spx")
    if spx is not None:
        cols["mom"] = _roll_pct(spx / spx.rolling(10).mean(), higher_dangerous=False)
    if "tnx" in bundle and "irx" in bundle:
        spread = (bundle["tnx"] - bundle["irx"]).resample("ME").last()
        cols["curve"] = _roll_pct(spread, higher_dangerous=False)
    vix = m("vix")
    if vix is not None:
        cols["vix"] = _roll_pct(vix, higher_dangerous=True)
    if "rsp" in bundle and "spy" in bundle:
        br = (bundle["rsp"] / bundle["spy"]).resample("ME").last()
        cols["breadth"] = _roll_pct(br, higher_dangerous=False)
    if "hyg" in bundle and "ief" in bundle:
        cr = (bundle["hyg"] / bundle["ief"]).resample("ME").last()
        cols["credit"] = _roll_pct(cr, higher_dangerous=False)
    if not cols:
        return pd.Series(dtype=float)
    df = pd.DataFrame(cols)
    return df.mean(axis=1, skipna=True).dropna()


def _regime_at(month: pd.Timestamp, tps: list[dict]) -> str:
    state = "bull"
    for tp in tps:
        if pd.Timestamp(tp["date"]) <= month:
            state = "bear" if tp["type"] == "peak" else "bull"
        else:
            break
    return state


# --------------------------------------------------------------------------- #
# 回测校验
# --------------------------------------------------------------------------- #
def backtest(spx: pd.Series, tps: list[dict]) -> list[dict]:
    out = []
    peaks = [pd.Timestamp(t["date"]) for t in tps if t["type"] == "peak"]
    for name, top, _bot in KNOWN_BEARS:
        top_ts = pd.Timestamp(top)
        if peaks:
            nearest = min(peaks, key=lambda p: abs((p - top_ts).days))
            lag = (nearest - top_ts).days
            hit = abs(lag) <= 90
        else:
            nearest, lag, hit = None, None, False
        out.append({
            "event": name, "actual_top": top,
            "detected_peak": str(nearest.date()) if nearest is not None else None,
            "lag_days": lag, "hit": hit,
        })
    return out


# --------------------------------------------------------------------------- #
# 组装
# --------------------------------------------------------------------------- #
def build(bundle: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    spx = bundle.get("spx")
    if spx is None:
        raise RuntimeError("缺少标普(spx)价格，无法生成快照")

    # 指标 + 评分
    indicators = ind_mod.compute_all(bundle)
    scores = score_mod.score_all(indicators)

    # 拐点
    tps = reg_mod.detect_turning_points(spx, threshold=0.20)
    regime = reg_mod.current_regime(spx, tps)
    p_bear = reg_mod.markov_bear_prob(spx)
    regime["p_bear"] = p_bear
    proximity = reg_mod.turning_point_proximity(p_bear, scores["composite_score"])

    as_of = str(spx.index[-1].date())

    latest = {
        "as_of": as_of,
        "spx": round(float(spx.iloc[-1]), 2),
        "composite_score": scores["composite_score"],
        "composite_band": scores["composite_band"],
        "signal_pct": scores["signal_pct"],
        "signal_light": scores["signal_light"],
        "triggered": scores["triggered"],
        "total_indicators": scores["total"],
        "regime": regime,
        "turning_point_proximity": proximity,
        "dimensions": scores["dimensions"],
        "indicators": [
            {
                "key": i.key, "label": i.label, "dim": i.dim,
                "dim_label": ind_mod.DIM_LABELS[i.dim],
                "value": i.value, "threshold": i.threshold,
                "triggered": i.triggered, "percentile": i.percentile,
                "source": i.source,
            }
            for i in indicators
        ],
        "backtest": backtest(spx, tps),
        "disclaimer": "风险温度计，非择时交易信号。±20%拐点为事后确认，必然滞后。",
    }

    # 历史曲线（月频）
    comp_hist = _composite_history(bundle)
    spx_m = spx.resample("ME").last()
    series = []
    for dt, px in spx_m.items():
        if pd.isna(px):
            continue
        series.append({
            "date": str(dt.date()),
            "spx": round(float(px), 2),
            "composite": (round(float(comp_hist.get(dt)), 1)
                          if dt in comp_hist.index and not pd.isna(comp_hist.get(dt)) else None),
            "regime": _regime_at(dt, tps),
        })

    history = {
        "series": series,
        "turning_points": tps,
        "bear_shading": reg_mod.bear_shading(tps, as_of),
    }

    (out_dir / "latest.json").write_text(json.dumps(latest, ensure_ascii=False, indent=2))
    (out_dir / "history.json").write_text(json.dumps(history, ensure_ascii=False, indent=2))
    return {"latest": latest, "history": history}
