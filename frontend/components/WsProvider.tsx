"use client";
import { useEffect } from "react";
import { useWebSocket } from "@/lib/ws";
import { useStore } from "@/lib/store";

let idCounter = 0;
const uid = () => String(++idCounter);

export default function WsProvider({ children }: { children: React.ReactNode }) {
  const { setTicker, addAgentLog, addSpreadAlert, addSignal, setConnected } = useStore();

  useWebSocket({
    ticker: (d: any) => {
      setTicker({ exchange: d.exchange, symbol: d.symbol, bid: d.bid, ask: d.ask, last: d.last });
      setConnected(true);
    },
    agent_log: (d: any) => {
      addAgentLog({
        id: uid(),
        ts: Date.now(),
        symbol: d.symbol,
        regime: d.regime || "",
        action: d.action,
        reasoning: d.reasoning,
        setup: d.setup,
      });
    },
    spread_alert: (d: any) => {
      addSpreadAlert({
        symbol: d.symbol,
        exchange_a: d.exchange_a,
        exchange_b: d.exchange_b,
        price_a: d.price_a,
        price_b: d.price_b,
        spread_pct: d.spread_pct,
        urgent: d.urgent,
        label: d.label,
        ts: Date.now(),
      });
    },
    trade_opened: (d: any) => {
      // If it's a signal for manual exchanges, add to signals
      if (d.exchange !== "bybit") {
        addSignal({
          id: uid(),
          ts: Date.now(),
          exchange: d.exchange,
          symbol: d.symbol,
          side: d.side,
          strategy: d.strategy,
          regime: d.regime || "",
          entry: d.entry_price,
          sl: d.sl_price,
          tp: d.tp_price,
          rr: d.rr || 0,
          size_usdt: d.size_usdt,
          status: "pending",
          reasoning: d.reasoning,
        });
      }
    },
    heartbeat: () => setConnected(true),
    pong: () => setConnected(true),
  });

  return <>{children}</>;
}
