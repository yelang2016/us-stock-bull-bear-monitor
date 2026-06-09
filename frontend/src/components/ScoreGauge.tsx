import ReactECharts from "echarts-for-react";
import { BAND_LABEL } from "../api";
import type { CompositeBand } from "../types/snapshot";

export default function ScoreGauge({
  score,
  band,
}: {
  score: number;
  band: CompositeBand;
}) {
  const option: any = {
    series: [
      {
        type: "gauge",
        startAngle: 210,
        endAngle: -30,
        min: 0,
        max: 100,
        progress: { show: true, width: 14 },
        axisLine: {
          lineStyle: {
            width: 14,
            color: [
              [0.4, "#22c55e"],
              [0.7, "#eab308"],
              [1, "#ef4444"],
            ],
          },
        },
        pointer: { width: 5, length: "62%" },
        axisTick: { show: false },
        splitLine: { length: 12, lineStyle: { color: "#2b3850" } },
        axisLabel: { color: "#7d8aa0", fontSize: 10, distance: 16 },
        anchor: { show: true, size: 14, itemStyle: { color: "#94a3b8" } },
        detail: {
          valueAnimation: true,
          fontSize: 40,
          fontWeight: "bold",
          offsetCenter: [0, "38%"],
          color: "#e6edf6",
          formatter: "{value}",
        },
        title: { offsetCenter: [0, "68%"], color: "#94a3b8", fontSize: 13 },
        data: [{ value: score, name: `综合分 · ${BAND_LABEL[band]}` }],
      },
    ],
  };
  return <ReactECharts option={option} style={{ height: 240 }} />;
}
