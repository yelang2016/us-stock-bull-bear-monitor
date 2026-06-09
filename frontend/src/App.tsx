import { useData } from "./api";
import ScoreGauge from "./components/ScoreGauge";
import SignalLight from "./components/SignalLight";
import TurningPointGauge from "./components/TurningPointGauge";
import DimensionRadar from "./components/DimensionRadar";
import IndicatorTable from "./components/IndicatorTable";
import RegimeChart from "./components/RegimeChart";

function Panel({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`bg-panel border border-edge rounded-xl p-4 ${className}`}
    >
      {title && (
        <h2 className="text-sm font-semibold text-slate-300 mb-2">{title}</h2>
      )}
      {children}
    </div>
  );
}

export default function App() {
  const { latest, history, error, loading } = useData();

  if (loading)
    return <div className="p-10 text-slate-400">加载数据中 …</div>;
  if (error || !latest || !history)
    return (
      <div className="p-10 text-red-400">
        数据读取失败：{error}
        <div className="text-slate-500 text-sm mt-2">
          请先在 backend 目录运行 <code>python run_daily.py</code> 生成 JSON。
        </div>
      </div>
    );

  return (
    <div className="min-h-full p-6 max-w-[1400px] mx-auto">
      {/* 顶部标题 */}
      <header className="flex items-baseline justify-between mb-5">
        <div>
          <h1 className="text-2xl font-bold">美股牛熊监控仪表盘</h1>
          <p className="text-slate-500 text-sm mt-1">
            截至 {latest.as_of} · 标普500 {latest.spx} · 融合 BofA/Goldman/CNN
            方法 · 公开免费数据
          </p>
        </div>
      </header>

      {/* 第一行：综合分 / 信号灯 / 拐点临近度 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
        <Panel title="综合牛熊评分（引擎B · 百分位）">
          <ScoreGauge score={latest.composite_score} band={latest.composite_band} />
        </Panel>
        <Panel title="熊市信号灯（引擎A · 触发占比）">
          <SignalLight
            light={latest.signal_light}
            pct={latest.signal_pct}
            triggered={latest.triggered}
            total={latest.total_indicators}
          />
        </Panel>
        <Panel title="拐点临近度（Markov + 综合分）">
          <TurningPointGauge
            proximity={latest.turning_point_proximity}
            pBear={latest.regime.p_bear}
            regime={latest.regime.state}
            since={latest.regime.since}
          />
        </Panel>
      </div>

      {/* 第二行：拐点历史图（核心） */}
      <Panel
        title="牛熊历史 · 拐点标注（▼红=牛转熊顶  ▲绿=熊转牛底  红区=熊市）"
        className="mb-4"
      >
        <RegimeChart history={history} />
      </Panel>

      {/* 第三行：维度雷达 + 指标明细 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-4">
        <Panel title="5 维度子分（danger 越高越偏熊）">
          <DimensionRadar dims={latest.dimensions} />
        </Panel>
        <Panel title="指标明细" className="lg:col-span-2">
          <IndicatorTable rows={latest.indicators} />
        </Panel>
      </div>

      {/* 第四行：回测校验 */}
      <Panel title="回测校验 · 拐点 vs 历史熊市顶部">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {latest.backtest.map((b) => (
            <div
              key={b.event}
              className="bg-ink rounded-lg p-3 border border-edge"
            >
              <div className="text-slate-300 text-sm font-semibold">
                {b.hit ? "✓" : "✗"} {b.event}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                实际顶 {b.actual_top}
              </div>
              <div className="text-xs text-slate-500">
                检出 {b.detected_peak ?? "—"}（偏差 {b.lag_days ?? "—"} 天）
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <p className="text-xs text-slate-600 mt-4">⚠️ {latest.disclaimer}</p>
    </div>
  );
}
