import type { Indicator } from "../types/snapshot";

function pctColor(p: number): string {
  if (p >= 80) return "#ef4444";
  if (p >= 60) return "#eab308";
  if (p >= 40) return "#94a3b8";
  return "#22c55e";
}

export default function IndicatorTable({ rows }: { rows: Indicator[] }) {
  return (
    <div className="overflow-auto max-h-[420px]">
      <table className="w-full text-sm">
        <thead className="text-slate-400 text-xs sticky top-0 bg-panel">
          <tr className="text-left border-b border-edge">
            <th className="py-2 px-2">指标</th>
            <th className="px-2">维度</th>
            <th className="px-2 text-right">当前值</th>
            <th className="px-2 text-right">阈值</th>
            <th className="px-2 text-center">状态</th>
            <th className="px-2 text-right">danger分位</th>
            <th className="px-2">来源</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className="border-b border-edge/50 hover:bg-white/5">
              <td className="py-2 px-2 text-slate-200">{r.label}</td>
              <td className="px-2 text-slate-500 text-xs">{r.dim_label}</td>
              <td className="px-2 text-right tabular-nums">{r.value}</td>
              <td className="px-2 text-right tabular-nums text-slate-500">
                {r.threshold ?? "—"}
              </td>
              <td className="px-2 text-center">
                {r.triggered ? (
                  <span className="text-red-400 font-semibold">🔴 触发</span>
                ) : (
                  <span className="text-slate-500">正常</span>
                )}
              </td>
              <td
                className="px-2 text-right tabular-nums font-semibold"
                style={{ color: pctColor(r.percentile) }}
              >
                {r.percentile}
              </td>
              <td className="px-2 text-slate-600 text-xs">{r.source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
