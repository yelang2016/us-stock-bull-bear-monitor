"""拐点层：牛熊区制与拐点识别。

1) 历史拐点（事后确认，用于画图标注）：Lunde-Timmermann ±20% 阈值法。
   - 从局部高点回落 20% -> 确认「牛转熊拐点」(peak)
   - 从局部低点反弹 20% -> 确认「熊转牛拐点」(trough)
2) 实时熊市概率（事前估计）：2 状态 Markov 区制转换（Hamilton），输出 P(熊市)。
3) 拐点临近度 = 0.5*P(熊市) + 0.5*综合分/100。

诚实说明：±20% 拐点必然滞后（要先跌够 20%）；Markov 会在震荡市 whipsaw。
真正的领先预警靠「综合分穿越 70 + 信号灯转红」，本模块用于佐证。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------- #
# 1) Lunde-Timmermann ±20% 拐点
# --------------------------------------------------------------------------- #
def detect_turning_points(prices: pd.Series, threshold: float = 0.20) -> list[dict]:
    """返回交替的 peak/trough 拐点列表。"""
    s = prices.dropna()
    if len(s) < 2:
        return []
    vals = s.values
    dates = s.index
    tps: list[dict] = []

    state = "bull"          # 初始暂设为牛市，跟踪最高点
    ext_i, ext_v = 0, float(vals[0])

    for i in range(1, len(vals)):
        v = float(vals[i])
        if state == "bull":
            if v > ext_v:
                ext_v, ext_i = v, i
            elif v <= ext_v * (1 - threshold):
                tps.append({"date": str(dates[ext_i].date()), "type": "peak",
                            "price": round(ext_v, 2)})
                state, ext_v, ext_i = "bear", v, i
        else:  # bear
            if v < ext_v:
                ext_v, ext_i = v, i
            elif v >= ext_v * (1 + threshold):
                tps.append({"date": str(dates[ext_i].date()), "type": "trough",
                            "price": round(ext_v, 2)})
                state, ext_v, ext_i = "bull", v, i
    return tps


def current_regime(prices: pd.Series, tps: list[dict]) -> dict:
    """根据最后一个拐点判断当前牛/熊及起始日。"""
    if not tps:
        return {"state": "bull", "since": str(prices.index[0].date())}
    last = tps[-1]
    # 最后一个是 peak -> 之后是熊市；trough -> 之后是牛市
    state = "bear" if last["type"] == "peak" else "bull"
    return {"state": state, "since": last["date"]}


def bear_shading(tps: list[dict], end_date: str) -> list[dict]:
    """把 peak->trough 之间的区间作为熊市阴影段。"""
    shades = []
    i = 0
    while i < len(tps):
        if tps[i]["type"] == "peak":
            start = tps[i]["date"]
            # 找下一个 trough
            if i + 1 < len(tps) and tps[i + 1]["type"] == "trough":
                shades.append({"from": start, "to": tps[i + 1]["date"]})
                i += 2
                continue
            else:
                shades.append({"from": start, "to": end_date})  # 仍在熊市中
        i += 1
    return shades


# --------------------------------------------------------------------------- #
# 2) Markov 区制转换：实时 P(熊市)
# --------------------------------------------------------------------------- #
def markov_bear_prob(prices: pd.Series) -> float:
    """2 状态 Markov 模型估计当前处于熊市状态的平滑概率。失败则用回撤代理。"""
    s = prices.dropna()
    monthly = s.resample("ME").last().dropna()
    rets = np.log(monthly).diff().dropna() * 100.0  # 月度对数收益(%)
    if len(rets) < 60:
        return _drawdown_proxy(s)
    try:
        from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression

        mod = MarkovRegression(rets.values, k_regimes=2, trend="c",
                               switching_variance=True)
        res = mod.fit(em_iter=20, search_reps=0, disp=False)
        means = res.params[[0, 1]]                 # 两个 regime 的均值
        bear = int(np.argmin(means))               # 均值更低的是熊市
        p = float(res.smoothed_marginal_probabilities[:, bear][-1])
        return round(p, 3)
    except Exception as exc:  # noqa: BLE001
        print(f"  [markov] 拟合失败({type(exc).__name__})，改用回撤代理")
        return _drawdown_proxy(s)


def _drawdown_proxy(s: pd.Series) -> float:
    """回撤代理：当前距 1 年高点的回撤映射到 0~1。"""
    win = s.iloc[-252:] if len(s) > 252 else s
    dd = s.iloc[-1] / win.max() - 1.0   # <=0
    return round(float(min(1.0, max(0.0, -dd / 0.20))), 3)


def turning_point_proximity(p_bear: float, composite_score: float) -> float:
    """拐点临近度 0~100。"""
    return round(0.5 * p_bear * 100 + 0.5 * composite_score, 1)
