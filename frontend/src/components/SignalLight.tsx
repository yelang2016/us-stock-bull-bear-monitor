import { LIGHT_COLOR } from "../api";
import type { SignalLight as Light } from "../types/snapshot";

const LIGHT_TEXT: Record<Light, string> = {
  green: "绿灯 · 平静",
  yellow: "黄灯 · 警惕",
  red: "红灯 · 危险",
};

export default function SignalLight({
  light,
  pct,
  triggered,
  total,
}: {
  light: Light;
  pct: number;
  triggered: number;
  total: number;
}) {
  return (
    <div className="flex flex-col items-center justify-center h-full gap-3">
      <div className="flex gap-3">
        {(["green", "yellow", "red"] as Light[]).map((c) => (
          <div
            key={c}
            className="w-9 h-9 rounded-full transition-all"
            style={{
              background: LIGHT_COLOR[c],
              opacity: c === light ? 1 : 0.18,
              boxShadow: c === light ? `0 0 18px ${LIGHT_COLOR[c]}` : "none",
            }}
          />
        ))}
      </div>
      <div className="text-2xl font-bold" style={{ color: LIGHT_COLOR[light] }}>
        {pct}%
      </div>
      <div className="text-sm text-slate-400">{LIGHT_TEXT[light]}</div>
      <div className="text-xs text-slate-500">
        {triggered}/{total} 项熊市信号触发
      </div>
    </div>
  );
}
