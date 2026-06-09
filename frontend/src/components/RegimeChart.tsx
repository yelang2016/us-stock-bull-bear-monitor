import ReactECharts from "echarts-for-react";
import type { History } from "../types/snapshot";

export default function RegimeChart({ history }: { history: History }) {
  const dates = history.series.map((p) => p.date);
  const spx = history.series.map((p) => p.spx);
  const comp = history.series.map((p) => p.composite);

  // 拐点标注：peak=牛转熊(红倒三角)，trough=熊转牛(绿正三角)
  const markData = history.turning_points.map((t) => ({
    name: t.type === "peak" ? "牛转熊" : "熊转牛",
    coord: [t.date, t.price],
    symbol: t.type === "peak" ? "triangle" : "triangle",
    symbolRotate: t.type === "peak" ? 180 : 0,
    symbolSize: 12,
    itemStyle: { color: t.type === "peak" ? "#ef4444" : "#22c55e" },
    label: {
      show: true,
      formatter: t.type === "peak" ? "顶" : "底",
      color: t.type === "peak" ? "#fca5a5" : "#86efac",
      fontSize: 10,
      position: t.type === "peak" ? "top" : "bottom",
    },
  }));

  // 熊市阴影
  const markAreas = history.bear_shading.map((b) => [
    { xAxis: b.from, itemStyle: { color: "rgba(239,68,68,0.10)" } },
    { xAxis: b.to },
  ]);

  const option: any = {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    legend: {
      data: ["标普500", "综合分"],
      textStyle: { color: "#94a3b8" },
      top: 0,
    },
    grid: { left: 56, right: 56, top: 36, bottom: 40 },
    xAxis: {
      type: "category",
      data: dates,
      axisLine: { lineStyle: { color: "#2b3850" } },
      axisLabel: { color: "#7d8aa0" },
    },
    yAxis: [
      {
        type: "log",
        name: "标普(对数)",
        nameTextStyle: { color: "#7d8aa0" },
        axisLabel: { color: "#7d8aa0" },
        splitLine: { lineStyle: { color: "#1a2436" } },
      },
      {
        type: "value",
        name: "综合分",
        min: 0,
        max: 100,
        position: "right",
        nameTextStyle: { color: "#7d8aa0" },
        axisLabel: { color: "#7d8aa0" },
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      { type: "inside", start: 40, end: 100 },
      { type: "slider", start: 40, end: 100, height: 16, bottom: 12 },
    ],
    series: [
      {
        name: "标普500",
        type: "line",
        data: spx,
        yAxisIndex: 0,
        showSymbol: false,
        lineStyle: { color: "#60a5fa", width: 1.5 },
        markPoint: { data: markData },
        markArea: { silent: true, data: markAreas },
      },
      {
        name: "综合分",
        type: "line",
        data: comp,
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { color: "#f59e0b", width: 1, opacity: 0.7 },
        areaStyle: { color: "rgba(245,158,11,0.08)" },
      },
    ],
  };
  return <ReactECharts option={option} style={{ height: 460 }} />;
}
