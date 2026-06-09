"""评分层：双引擎合成。

引擎 A（BofA 式）：熊市信号触发占比 -> 信号灯。
引擎 B（Goldman/CNN 式）：各指标 danger 百分位 -> 维度分 -> 0~100 综合分。

两引擎都只对「当前可得」的指标计算，权重自动重新归一化。
"""
from __future__ import annotations

from .indicators import DIM_LABELS, DIM_WEIGHTS, IndicatorResult


def signal_light(pct: float) -> str:
    """引擎A 触发占比 -> 红黄绿。<50 绿 / 50-80 黄 / >80 红。"""
    if pct < 50:
        return "green"
    if pct <= 80:
        return "yellow"
    return "red"


def engine_a(indicators: list[IndicatorResult]) -> dict:
    """触发占比。"""
    n = len(indicators)
    fired = sum(1 for i in indicators if i.triggered)
    pct = (fired / n * 100.0) if n else 0.0
    return {
        "triggered": fired,
        "total": n,
        "signal_pct": round(pct, 1),
        "signal_light": signal_light(pct),
    }


def engine_b(indicators: list[IndicatorResult]) -> dict:
    """百分位综合分 + 各维度子分。"""
    dims: dict[str, list[float]] = {}
    for ind in indicators:
        dims.setdefault(ind.dim, []).append(ind.percentile)

    dim_scores = {d: sum(v) / len(v) for d, v in dims.items()}  # 维度内等权

    # 维度加权，只对有数据的维度归一化
    active_w = {d: DIM_WEIGHTS[d] for d in dim_scores}
    wsum = sum(active_w.values()) or 1.0
    composite = sum(dim_scores[d] * active_w[d] for d in dim_scores) / wsum

    dim_payload = [
        {
            "key": d,
            "label": DIM_LABELS[d],
            "score": round(dim_scores[d], 1),
            "weight": round(active_w[d] / wsum, 3),
            "n": len(dims[d]),
        }
        for d in sorted(dim_scores, key=lambda x: -DIM_WEIGHTS[x])
    ]
    return {"composite_score": round(composite, 1), "dimensions": dim_payload}


def composite_band(score: float) -> str:
    """综合分解读：<40 偏牛 / 40-70 中性 / >70 高风险。"""
    if score < 40:
        return "bullish"
    if score <= 70:
        return "neutral"
    return "risk"


def score_all(indicators: list[IndicatorResult]) -> dict:
    a = engine_a(indicators)
    b = engine_b(indicators)
    return {**a, **b, "composite_band": composite_band(b["composite_score"])}
