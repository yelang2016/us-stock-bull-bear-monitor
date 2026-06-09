#!/usr/bin/env python3
"""每日运行入口：取数 -> 算指标 -> 双引擎评分 -> 拐点 -> 写 JSON -> 告警。

用法：
    cd backend
    python run_daily.py            # 正常运行（带 1 天缓存）
    python run_daily.py --force    # 强制重新拉取数据
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from app import snapshot
from app.alert import load_env_file, maybe_alert
from app.sources import get_bundle

BACKEND = Path(__file__).resolve().parent
SNAP_DIR = BACKEND / "data" / "snapshot"
# 同时拷贝到前端 public/data，让前端可直接读取
FRONT_DATA = BACKEND.parent / "frontend" / "public" / "data"


def main() -> int:
    load_env_file()  # 读取 backend/.env 里的推送密钥/开关
    force = "--force" in sys.argv
    print("=" * 60)
    print("美股牛熊监控 · 每日运行")
    print("=" * 60)
    bundle = get_bundle(force=force)
    if "spx" not in bundle:
        print("✗ 致命：无法获取标普价格，终止。")
        return 1

    result = snapshot.build(bundle, SNAP_DIR)
    latest = result["latest"]

    # 拷贝到前端
    if FRONT_DATA.parent.parent.exists():
        FRONT_DATA.mkdir(parents=True, exist_ok=True)
        for f in ("latest.json", "history.json"):
            shutil.copy(SNAP_DIR / f, FRONT_DATA / f)

    print("-" * 60)
    print(f"日期      {latest['as_of']}   标普 {latest['spx']}")
    print(f"综合分    {latest['composite_score']}  ({latest['composite_band']})")
    print(f"信号触发  {latest['signal_pct']}%  -> {latest['signal_light'].upper()} "
          f"({latest['triggered']}/{latest['total_indicators']})")
    print(f"当前区制  {latest['regime']['state']}  自 {latest['regime']['since']}  "
          f"P(熊市)={latest['regime']['p_bear']}")
    print(f"拐点临近度 {latest['turning_point_proximity']}")
    print("-" * 60)
    print("各维度子分：")
    for d in latest["dimensions"]:
        print(f"  {d['label']:10s} {d['score']:5.1f}  (权重 {d['weight']}, {d['n']} 项)")
    print("指标明细：")
    for i in latest["indicators"]:
        flag = "🔴触发" if i["triggered"] else "  正常"
        print(f"  {flag} {i['label']:22s} 值={i['value']:>9}  "
              f"danger分位={i['percentile']:>5}  [{i['source']}]")
    print("回测校验（拐点 vs 历史熊市顶部）：")
    for b in latest["backtest"]:
        mark = "✓" if b["hit"] else "✗"
        print(f"  {mark} {b['event']:8s} 实际顶 {b['actual_top']}  "
              f"检出峰 {b['detected_peak']}  偏差 {b['lag_days']} 天")
    print("=" * 60)
    print(f"已写出：{SNAP_DIR/'latest.json'}")
    print(f"        {SNAP_DIR/'history.json'}")

    maybe_alert(latest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
