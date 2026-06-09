import ReactECharts from "echarts-for-react";
import type { RegimeState } from "../types/snapshot";

export default function TurningPointGauge({
  proximity,
  pBear,
  regime,
  since,
}: {
  proximity: number;
  pBear: number;
  regime: RegimeState;
  since: string;
}) {
  const option: any = {
    series: [
      {
        type: "gauge",
        startAngle: 200,
        endAngle: -20,
        min: 0,
        max: 100,
        axisLine: {
          lineStyle: {
            width: 12,
            color: [
              [0.5, "#3b82f6"],
              [0.75, "#eab308"],
              [1, "#ef4444"],
            ],
          },
        },
        progress: { show: true, width: 12 },
        pointer: { width: 4, length: "60%" },
        axisTick: { show: false },
        splitLine: { length: 10, lineStyle: { color: "#2b3850" } },
        axisLabel: { color: "#7d8aa0", fontSize: 9, distance: 14 },
        detail: {
          fontSize: 30,
          fontWeight: "bold",
          offsetCenter: [0, "40%"],
          color: "#e6edf6",
          formatter: "{value}",
        },
        title: { offsetCenter: [0, "72%"], color: "#94a3b8", fontSize: 12 },
        data: [{ value: proximity, name: "拐点临近度" }],
      },
    ],
  };
  return (
    <div className="flex flex-col h-full">
      <ReactECharts option={option} style={{ height: 200 }} />
      <div className="text-center -mt-2 text-sm">
        <span
          className="px-2 py-0.5 rounded text-xs font-semibold"
          style={{
            background: regime === "bull" ? "#14361f" : "#3a1414",
            color: regime === "bull" ? "#4ade80" : "#f87171",
          }}
        >
          当前 {regime === "bull" ? "牛市" : "熊市"}
        </span>
        <span className="text-slate-500 text-xs ml-2">自 {since}</span>
        <div className="text-xs text-slate-500 mt-1">
          Markov P(熊市) = {pBear}
        </div>
      </div>
    </div>
  );
}
