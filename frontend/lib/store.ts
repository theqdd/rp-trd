"use client";
import { create } from "zustand";

export interface AgentLog {
  id: string;
  ts: number;
  symbol: string;
  regime: string;
  action: "CONFIRM" | "REJECT" | "SKIP" | "ERROR";
  reasoning: string;
  setup?: {
    side: string;
    entry: number;
    sl: number;
    tp: number;
    rr: number;
    size_usdt: number;
  };
}

export interface LiveTicker {
  exchange: string;
  symbol: string;
  bid: number;
  ask: number;
  last: number;
}

export interface SpreadAlert {
  symbol: string;
  exchange_a: string;
  exchange_b: string;
  price_a: number;
  price_b: number;
  spread_pct: number;
  urgent: boolean;
  label: string;
  ts: number;
}

export interface Signal {
  id: string;
  ts: number;
  exchange: string;
  symbol: string;
  side: string;
  strategy: string;
  regime: string;
  entry: number;
  sl: number;
  tp: number;
  rr: number;
  size_usdt: number;
  status: "pending" | "executed" | "rejected";
  reasoning: string;
}

interface Store {
  // Live tickers
  tickers: Record<string, LiveTicker>;
  setTicker: (t: LiveTicker) => void;

  // Agent logs
  agentLogs: AgentLog[];
  addAgentLog: (log: AgentLog) => void;

  // Spread alerts
  spreadAlerts: SpreadAlert[];
  addSpreadAlert: (a: SpreadAlert) => void;

  // Pending signals (for manual execution)
  signals: Signal[];
  addSignal: (s: Signal) => void;
  dismissSignal: (id: string) => void;

  // Connection status
  connected: boolean;
  setConnected: (v: boolean) => void;
}

export const useStore = create<Store>((set) => ({
  tickers: {},
  setTicker: (t) =>
    set((s) => ({ tickers: { ...s.tickers, [`${t.exchange}:${t.symbol}`]: t } })),

  agentLogs: [],
  addAgentLog: (log) =>
    set((s) => ({ agentLogs: [log, ...s.agentLogs].slice(0, 100) })),

  spreadAlerts: [],
  addSpreadAlert: (a) =>
    set((s) => ({ spreadAlerts: [a, ...s.spreadAlerts].slice(0, 50) })),

  signals: [],
  addSignal: (sig) =>
    set((s) => ({ signals: [sig, ...s.signals].slice(0, 30) })),
  dismissSignal: (id) =>
    set((s) => ({ signals: s.signals.filter((x) => x.id !== id) })),

  connected: false,
  setConnected: (v) => set({ connected: v }),
}));
