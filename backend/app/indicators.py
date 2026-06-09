"""指标层：从原始序列计算每个指标的 当前值 / 历史百分位 / 是否触发。

每个指标返回一个 IndicatorResult；若所需数据缺失则返回 None，
上层评分会自动把它排除并重新归一化权重。

「危险方向」统一约定：danger 百分位越高 = 越偏熊/越危险（0~100）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
import pandas as pd

# 维度中文名
DIM_LABELS = {
    "valuation": "估值",
    "macro": "宏观/衰退",
    "sentiment": "情绪/仓位",
    "credit": "信用/流动性",
    "technical": "技术/广度",
}
# 维度权重（方案定稿）
DIM_WEIGHTS = {
    "macro": 0.25,
    "valuation": 0.20,
    "sentiment": 0.20,
    "technical": 0.20,
    "credit": 0.15,
}

PCT_WINDOW_YEARS = 20  # 百分位滚动窗口


@dataclass
class IndicatorResult:
    key: str
    label: str
    dim: str
    value: float
    threshold: Optional[float]
    triggered: bool
    percentile: float  # danger 百分位 0~100（越高越危险）
    source: str


def _danger_percentile(series: pd.Series, higher_is_dangerous: bool,
                       window_years: int = PCT_WINDOW_YEARS) -> float:
    """最新值在「滚动窗口」内的危险百分位（0~100）。

    数据≥window 用滚动窗口；不足则用全样本（expanding）。
    """
    s = series.dropna()
    if len(s) < 5:
        return float("nan")
    # 日频约 252 条/年；非日频就用全样本
    approx_per_year = 252 if _looks_daily(s) else 12
    win = window_years * approx_per_year
    window = s.iloc[-win:] if len(s) > win else s
    latest = window.iloc[-1]
    pct = float((window <= latest).mean() * 100.0)  # latest 在窗口内的分位
    return pct if higher_is_dangerous else (100.0 - pct)


def _looks_daily(s: pd.Series) -> bool:
    if len(s) < 3:
        return False
    med = pd.Series(s.index).diff().dt.days.median()
    return bool(med is not None and med <= 4)


def _ma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


# --------------------------------------------------------------------------- #
# 指标定义：每个 compute(bundle) -> IndicatorResult | None
# --------------------------------------------------------------------------- #
@dataclass
class IndicatorSpec:
    key: str
    label: str
    dim: str
    source: str
    compute: Callable[[dict], Optional[IndicatorResult]]


def _mk(key, label, dim, source, value, threshold, triggered, danger_series, higher_is_dangerous):
    return IndicatorResult(
        key=key, label=label, dim=dim, source=source,
        value=round(float(value), 4),
        threshold=threshold,
        triggered=bool(triggered),
        percentile=round(_danger_percentile(danger_series, higher_is_dangerous), 1),
    )


# ---- 宏观 ----
def _curve_10y3m(b):
    if "tnx" not in b or "irx" not in b:
        return None
    spread = (b["tnx"] - b["irx"]).dropna()          # 10年 - 3月（百分点）
    val = spread.iloc[-1]
    return _mk("curve_10y3m", "收益率曲线 10Y-3M", "macro", "yahoo",
               val, 0.0, val < 0, spread, higher_is_dangerous=False)


def _sahm(b):
    if "sahm" not in b:
        return None
    s = b["sahm"]; val = s.iloc[-1]
    return _mk("sahm", "Sahm 衰退规则", "macro", "fred",
               val, 0.5, val >= 0.5, s, higher_is_dangerous=True)


def _nyfed(b):
    if "nyfed_recprob" not in b:
        return None
    s = b["nyfed_recprob"]; val = s.iloc[-1]
    return _mk("nyfed_recprob", "NY Fed 衰退概率", "macro", "fred",
               val, 30.0, val > 30, s, higher_is_dangerous=True)


def _unrate_trend(b):
    if "unrate" not in b:
        return None
    s = b["unrate"]; ma = _ma(s, 12)
    val = s.iloc[-1]
    return _mk("unrate_trend", "失业率 vs 12月均线", "macro", "fred",
               val - ma.iloc[-1], 0.0, val > ma.iloc[-1], s, higher_is_dangerous=True)


def _ism_proxy(b):
    if "ipman" not in b:
        return None
    yoy = (b["ipman"].pct_change(12) * 100).dropna()
    val = yoy.iloc[-1]
    return _mk("ism_proxy", "工业产出同比(ISM代理)", "macro", "fred",
               val, 0.0, val < 0, yoy, higher_is_dangerous=False)


# ---- 估值 ----
def _cape(b):
    if "cape" not in b:
        return None
    s = b["cape"].dropna()
    val = s.iloc[-1]
    thr = float(s.iloc[-12 * 20:].quantile(0.80)) if len(s) > 60 else 30.0
    return _mk("cape", "Shiller CAPE", "valuation", "multpl",
               val, round(thr, 1), val > thr, s, higher_is_dangerous=True)


def _rule20(b):
    """Rule of 20：标普 trailing PE + CPI 同比 > 20 即触发。"""
    if "sp500_pe" not in b or "cpi" not in b:
        return None
    pe = b["sp500_pe"].dropna()
    cpi_yoy = (b["cpi"].pct_change(12) * 100).dropna()
    # 月对齐
    df = pd.concat([pe.rename("pe"), cpi_yoy.rename("cpi")], axis=1).dropna()
    rule = (df["pe"] + df["cpi"]).dropna()
    if rule.empty:
        return None
    val = rule.iloc[-1]
    return _mk("rule20", "Rule of 20 (PE+CPI)", "valuation", "multpl+fred",
               val, 20.0, val > 20, rule, higher_is_dangerous=True)


def _erp(b):
    """股权风险溢价 = 盈利收益率(100/PE) - 10年期收益率。越低=股票相对债券越贵。"""
    if "sp500_pe" not in b or "tnx" not in b:
        return None
    ey = (100.0 / b["sp500_pe"].dropna())
    ey.index = ey.index.to_period("M")
    ey = ey.groupby(level=0).last()
    tnx_m = b["tnx"].resample("ME").last()
    tnx_m.index = tnx_m.index.to_period("M")
    df = pd.concat([ey.rename("ey"), tnx_m.rename("tnx")], axis=1).dropna()
    erp = (df["ey"] - df["tnx"]).dropna()
    if erp.empty:
        return None
    erp.index = erp.index.to_timestamp()  # 还原为时间戳，供百分位计算识别频率
    val = erp.iloc[-1]
    return _mk("erp", "股权风险溢价 ERP", "valuation", "multpl+yahoo",
               val, 1.0, val < 1.0, erp, higher_is_dangerous=False)


# ---- 信用（FRED）----
def _nfci(b):
    if "nfci" not in b:
        return None
    s = b["nfci"].dropna(); val = s.iloc[-1]
    return _mk("nfci", "金融条件指数 NFCI", "credit", "fred",
               val, 0.0, val > 0, s, higher_is_dangerous=True)


def _hy_oas(b):
    if "hy_oas" not in b:
        return None
    s = b["hy_oas"].dropna(); ma = _ma(s, 252)
    val = s.iloc[-1]
    return _mk("hy_oas", "高收益债利差 OAS", "credit", "fred",
               val, round(float(ma.iloc[-1]), 2), val > ma.iloc[-1], s,
               higher_is_dangerous=True)


# ---- 宏观（FRED）----
def _sloos(b):
    if "sloos" not in b:
        return None
    s = b["sloos"].dropna(); val = s.iloc[-1]
    return _mk("sloos", "SLOOS 信贷收紧", "macro", "fred",
               val, 0.0, val > 0, s, higher_is_dangerous=True)


# ---- 情绪 ----
def _vix(b):
    if "vix" not in b:
        return None
    s = b["vix"]; val = s.iloc[-1]
    thr = float(s.iloc[-252 * 20:].quantile(0.80)) if len(s) > 100 else 25.0
    return _mk("vix", "VIX 波动率", "sentiment", "yahoo",
               val, round(thr, 1), val > thr, s, higher_is_dangerous=True)


def _vix_term(b):
    """VIX 期限结构 VIX/VIX3M。>1 为倒挂(backwardation)=急性恐慌。"""
    if "vix" not in b or "vix3m" not in b:
        return None
    ratio = (b["vix"] / b["vix3m"]).dropna()
    val = ratio.iloc[-1]
    return _mk("vix_term", "VIX 期限结构 VIX/VIX3M", "sentiment", "yahoo",
               val, 1.0, val > 1.0, ratio, higher_is_dangerous=True)


def _skew(b):
    """CBOE SKEW：尾部对冲(崩盘保护)需求，越高=越担心尾部风险。"""
    if "skew" not in b:
        return None
    s = b["skew"].dropna(); val = s.iloc[-1]
    thr = float(s.iloc[-252 * 20:].quantile(0.80)) if len(s) > 100 else 140.0
    return _mk("skew", "CBOE SKEW 尾部风险", "sentiment", "yahoo",
               val, round(thr, 1), val > thr, s, higher_is_dangerous=True)


def _safe_haven(b):
    """避险需求(CNN式)：股票20日收益 - 长债20日收益。<0=资金涌向债券避险。"""
    if "spx" not in b or "tlt" not in b:
        return None
    spread = ((b["spx"].pct_change(20) - b["tlt"].pct_change(20)) * 100).dropna()
    val = spread.iloc[-1]
    return _mk("safe_haven", "避险需求 股债20日差(%)", "sentiment", "yahoo",
               val, 0.0, val < 0, spread, higher_is_dangerous=False)


# ---- 信用 ----
def _credit_hyg(b):
    if "hyg" not in b or "ief" not in b:
        return None
    ratio = (b["hyg"] / b["ief"]).dropna()       # HY 相对国债强弱，越低=信用承压
    ma = _ma(ratio, 120)
    val = ratio.iloc[-1]
    return _mk("credit_hyg_ief", "高收益债相对强弱 HYG/IEF", "credit", "yahoo",
               val, round(float(ma.iloc[-1]), 4), val < ma.iloc[-1], ratio,
               higher_is_dangerous=False)


# ---- 技术 ----
def _spx_200ma(b):
    if "spx" not in b:
        return None
    s = b["spx"]; ma = _ma(s, 200)
    ratio = (s / ma).dropna()
    val = (s.iloc[-1] / ma.iloc[-1] - 1) * 100
    return _mk("spx_200ma", "标普 vs 200日均线(%)", "technical", "yahoo",
               val, 0.0, s.iloc[-1] < ma.iloc[-1], ratio, higher_is_dangerous=False)


def _spx_mom125(b):
    if "spx" not in b:
        return None
    s = b["spx"]; ma = _ma(s, 125)
    ratio = (s / ma).dropna()
    val = (s.iloc[-1] / ma.iloc[-1] - 1) * 100
    return _mk("spx_mom125", "标普 125日动量(%)", "technical", "yahoo",
               val, 0.0, s.iloc[-1] < ma.iloc[-1], ratio, higher_is_dangerous=False)


def _breadth(b):
    if "rsp" not in b or "spy" not in b:
        return None
    ratio = (b["rsp"] / b["spy"]).dropna()       # 等权/市值权，下降=广度变窄
    ma = _ma(ratio, 120)
    val = ratio.iloc[-1]
    return _mk("breadth_rsp_spy", "市场广度 RSP/SPY", "technical", "yahoo",
               val, round(float(ma.iloc[-1]), 4), val < ma.iloc[-1], ratio,
               higher_is_dangerous=False)


def _late_stage(b):
    if "spx" not in b:
        return None
    s = b["spx"]
    r12 = s.iloc[-1] / s.iloc[-252] - 1 if len(s) > 252 else np.nan
    r24 = s.iloc[-1] / s.iloc[-504] - 1 if len(s) > 504 else np.nan
    trig = (not np.isnan(r12) and r12 >= 0.11) and (not np.isnan(r24) and r24 >= 0.30)
    # danger 百分位用 12 月滚动收益分布
    roll = (s / s.shift(252) - 1).dropna()
    return _mk("late_stage", "牛市末段回报规则(BofA)", "technical", "yahoo",
               (r12 or 0) * 100, 11.0, trig, roll, higher_is_dangerous=True)


SPECS: list[IndicatorSpec] = [
    # 宏观
    IndicatorSpec("curve_10y3m", "收益率曲线 10Y-3M", "macro", "yahoo", _curve_10y3m),
    IndicatorSpec("sahm", "Sahm 衰退规则", "macro", "fred", _sahm),
    IndicatorSpec("nyfed_recprob", "NY Fed 衰退概率", "macro", "fred", _nyfed),
    IndicatorSpec("unrate_trend", "失业率趋势", "macro", "fred", _unrate_trend),
    IndicatorSpec("ism_proxy", "ISM 代理", "macro", "fred", _ism_proxy),
    IndicatorSpec("sloos", "SLOOS 信贷收紧", "macro", "fred", _sloos),
    # 估值
    IndicatorSpec("cape", "Shiller CAPE", "valuation", "multpl", _cape),
    IndicatorSpec("rule20", "Rule of 20", "valuation", "multpl+fred", _rule20),
    IndicatorSpec("erp", "股权风险溢价 ERP", "valuation", "multpl+yahoo", _erp),
    # 情绪
    IndicatorSpec("vix", "VIX", "sentiment", "yahoo", _vix),
    IndicatorSpec("vix_term", "VIX 期限结构", "sentiment", "yahoo", _vix_term),
    IndicatorSpec("skew", "CBOE SKEW", "sentiment", "yahoo", _skew),
    IndicatorSpec("safe_haven", "避险需求", "sentiment", "yahoo", _safe_haven),
    # 信用
    IndicatorSpec("credit_hyg_ief", "信用利差代理", "credit", "yahoo", _credit_hyg),
    IndicatorSpec("nfci", "金融条件 NFCI", "credit", "fred", _nfci),
    IndicatorSpec("hy_oas", "高收益债 OAS", "credit", "fred", _hy_oas),
    # 技术
    IndicatorSpec("spx_200ma", "标普vs200MA", "technical", "yahoo", _spx_200ma),
    IndicatorSpec("spx_mom125", "125日动量", "technical", "yahoo", _spx_mom125),
    IndicatorSpec("breadth_rsp_spy", "广度", "technical", "yahoo", _breadth),
    IndicatorSpec("late_stage", "牛市末段规则", "technical", "yahoo", _late_stage),
]


def compute_all(bundle: dict) -> list[IndicatorResult]:
    out: list[IndicatorResult] = []
    for spec in SPECS:
        try:
            res = spec.compute(bundle)
        except Exception as exc:  # noqa: BLE001
            print(f"  [indicator] {spec.key} 计算异常：{exc}")
            res = None
        if res is not None and not np.isnan(res.percentile):
            out.append(res)
    return out
