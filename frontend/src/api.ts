import { useEffect, useState } from "react";
import type { History, Latest } from "./types/snapshot";

interface DataState {
  latest: Latest | null;
  history: History | null;
  error: string | null;
  loading: boolean;
}

// 读取后端写出的静态 JSON（位于 public/data/）
export function useData(): DataState {
  const [state, setState] = useState<DataState>({
    latest: null,
    history: null,
    error: null,
    loading: true,
  });

  useEffect(() => {
    Promise.all([
      fetch("data/latest.json").then((r) => r.json()),
      fetch("data/history.json").then((r) => r.json()),
    ])
      .then(([latest, history]) =>
        setState({ latest, history, error: null, loading: false })
      )
      .catch((e) =>
        setState({
          latest: null,
          history: null,
          error: String(e),
          loading: false,
        })
      );
  }, []);

  return state;
}

export const LIGHT_COLOR: Record<string, string> = {
  green: "#22c55e",
  yellow: "#eab308",
  red: "#ef4444",
};

export const BAND_LABEL: Record<string, string> = {
  bullish: "偏牛",
  neutral: "中性",
  risk: "高风险",
};
