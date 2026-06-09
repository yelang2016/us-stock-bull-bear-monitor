import ReactECharts from "echarts-for-react";
import type { Dimension } from "../types/snapshot";

// 固定 5 维顺序，缺失维度显示为 0 并标注「待接入」
const ALL_DIMS = [
  { key: "macro", label: "宏观/衰退" },
  { key: "valuation", label: "估值" },
  { key: "sentiment", label: "情绪/仓位" },
  { key: "technical", label: "技术/广度" },
  { key: "credit", label: "信用/流动性" },
];

export default function DimensionRadar({ dims }: { dims: Dimension[] }) {
  const map = new Map(dims.map((d) => [d.key, d]));
  const indicator = ALL_DIMS.map((d) => {
    const hit = map.get(d.key);
    return { name: hit ? `${d.label}` : `${d.label}(待接入)`, max: 100 };
  });
  const values = ALL_DIMS.map((d) => map.get(d.key)?.score ?? 0);

  const option: any = {
    tooltip: {},
    radar: {
      indicator,
      radius: "65%",
      axisName: { color: "#94a3b8", fontSize: 11 },
      splitLine: { lineStyle: { color: "#243048" } },
      splitArea: { areaStyle: { color: ["rgba(20,27,39,0.5)", "transparent"] } },
      axisLine: { lineStyle: { color: "#243048" } },
    },
    series: [
      {
        type: "radar",
        data: [
          {
            value: values,
            name: "danger 子分",
            areaStyle: { color: "rgba(239,68,68,0.25)" },
            lineStyle: { color: "#ef4444" },
            itemStyle: { color: "#ef4444" },
          },
        ],
      },
    ],
  };
  return <ReactECharts option={option} style={{ height: 260 }} />;
}
