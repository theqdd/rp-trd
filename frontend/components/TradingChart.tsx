"use client";
import { useEffect, useRef } from "react";
import { endpoints } from "@/lib/api";

interface Props {
  exchange?: string;
  symbol: string;
  interval?: string;
}

export default function TradingChart({ exchange = "bybit", symbol, interval = "5m" }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<any>(null);
  const seriesRef = useRef<any>(null);

  useEffect(() => {
    if (!containerRef.current || typeof window === "undefined") return;

    let chart: any;
    let series: any;

    async function init() {
      const { createChart, CrosshairMode, LineStyle } = await import("lightweight-charts");

      if (!containerRef.current) return;

      chart = createChart(containerRef.current, {
        width: containerRef.current.clientWidth,
        height: containerRef.current.clientHeight,
        layout: {
          background: { color: "#111" },
          textColor: "#555",
        },
        grid: {
          vertLines: { color: "#151515" },
          horzLines: { color: "#151515" },
        },
        crosshair: {
          mode: CrosshairMode.Normal,
          vertLine: { color: "#333", style: LineStyle.Dashed },
          horzLine: { color: "#333", style: LineStyle.Dashed },
        },
        rightPriceScale: {
          borderColor: "#1a1a1a",
          textColor: "#555",
        },
        timeScale: {
          borderColor: "#1a1a1a",
          timeVisible: true,
          secondsVisible: false,
        },
        handleScroll: true,
        handleScale: true,
      });

      series = chart.addCandlestickSeries({
        upColor: "#00FF85",
        downColor: "#FF3B5C",
        borderUpColor: "#00FF85",
        borderDownColor: "#FF3B5C",
        wickUpColor: "#00FF85",
        wickDownColor: "#FF3B5C",
      });

      chartRef.current = chart;
      seriesRef.current = series;

      // Load data
      try {
        const r = await fetch(endpoints.candles(exchange, symbol, interval));
        if (r.ok) {
          const data: Array<{ time: number; open: number; high: number; low: number; close: number }> = await r.json();
          const formatted = data.map((c) => ({
            time: Math.floor(c.time / 1000) as any,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
          }));
          series.setData(formatted);
          chart.timeScale().fitContent();
        }
      } catch {}

      // Resize observer
      const ro = new ResizeObserver(() => {
        if (containerRef.current) {
          chart.resize(containerRef.current.clientWidth, containerRef.current.clientHeight);
        }
      });
      if (containerRef.current) ro.observe(containerRef.current);
    }

    init();

    return () => {
      chart?.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, [exchange, symbol, interval]);

  return <div ref={containerRef} style={{ width: "100%", height: "100%" }} />;
}
