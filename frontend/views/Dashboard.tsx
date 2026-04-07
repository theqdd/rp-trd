"use client";
import { useState } from "react";
import dynamic from "next/dynamic";
import useSWR from "swr";
import WsProvider from "@/components/WsProvider";
import BalanceCard from "@/components/BalanceCard";
import AgentFeed from "@/components/AgentFeed";
import PositionRow from "@/components/PositionRow";
import RegimeBadge from "@/components/RegimeBadge";
import DailyProgress from "@/components/DailyProgress";
import { endpoints, apiFetch } from "@/lib/api";
import { useStore } from "@/lib/store";

const TradingChart = dynamic(() => import("@/components/TradingChart"), { ssr: false });

const PAIRS = ["ETHUSDT", "TONUSDT"];
const INTERVALS = ["1m", "5m", "15m", "1h"];

function SymbolTab({ symbol, active, onClick }: { symbol: string; active: boolean; onClick: () => void }) {
  const tickers = useStore((s) => s.tickers);
  const price = tickers[`bybit:${symbol}`]?.last || 0;
  return (
    <button
      onClick={onClick}
      style={{
        background: "transparent",
        border: "none",
        borderBottom: active ? "2px solid #00FF85" : "2px solid transparent",
        padding: "8px 16px",
        cursor: "pointer",
        display: "flex", flexDirection: "column", alignItems: "flex-start", gap: 2,
        borderRadius: "4px 4px 0 0",
      }}
    >
      <span style={{ fontSize: 12, fontWeight: 600, color: active ? "#f0f0f0" : "#555", fontFamily: "monospace", letterSpacing: 0.5 }}>
        {symbol.replace("USDT", "")}/USDT
      </span>
      {price > 0 && (
        <span style={{ fontSize: 11, color: active ? "#00FF85" : "#333", fontFamily: "monospace" }}>
          ${price.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 })}
        </span>
      )}
    </button>
  );
}

export default function Dashboard() {
  const [sym, setSym] = useState(PAIRS[0]);
  const [iv, setIv] = useState("5m");
  const connected = useStore((s) => s.connected);

  const { data: summary } = useSWR(endpoints.summary, (u: string) => apiFetch<any>(u), { refreshInterval: 8000 });
  const { data: positions } = useSWR(endpoints.positions, (u: string) => apiFetch<any>(u), { refreshInterval: 5000 });
  const { data: regime } = useSWR(endpoints.regime(sym), (u: string) => apiFetch<any>(u), { refreshInterval: 30000 });

  const allPositions: Array<{ pos: any; exchange: string }> = [];
  if (positions) {
    for (const [ex, list] of Object.entries(positions)) {
      for (const p of list as any[]) allPositions.push({ pos: p, exchange: ex });
    }
  }

  const totalBalance = summary?.total?.balance_usdt || 0;
  const totalPnl = summary?.total?.unrealized_pnl || 0;

  return (
    <WsProvider>
      <div style={{ height: "100vh", display: "flex", flexDirection: "column", overflow: "hidden" }}>

        {/* ── TOP: Balances + Progress ── */}
        <div style={{ display: "flex", gap: 8, padding: "10px 12px", borderBottom: "1px solid #1a1a1a", flexShrink: 0 }}>
          {["bybit", "mexc", "tg_wallet", "total"].map((ex) => {
            const d = summary?.[ex] || { balance_usdt: 0, unrealized_pnl: 0, open_positions: 0 };
            return (
              <div key={ex} style={{ flex: 1, minWidth: 140 }}>
                <BalanceCard
                  exchange={ex}
                  balance={d.balance_usdt}
                  pnl={d.unrealized_pnl}
                  positions={d.open_positions}
                  manual={ex === "mexc" || ex === "tg_wallet"}
                />
              </div>
            );
          })}
          <div style={{ minWidth: 220, padding: "0 0 0 12px", borderLeft: "1px solid #1a1a1a", display: "flex", alignItems: "center" }}>
            <DailyProgress pnlUsdt={totalPnl} pnlPct={totalPnl / Math.max(totalBalance, 1)} />
          </div>
        </div>

        {/* ── MIDDLE: Chart + Sidebar ── */}
        <div style={{ flex: 1, display: "flex", minHeight: 0, overflow: "hidden" }}>

          {/* Chart column */}
          <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden", borderRight: "1px solid #1a1a1a" }}>

            {/* Chart toolbar */}
            <div style={{ display: "flex", alignItems: "center", height: 40, padding: "0 12px", borderBottom: "1px solid #1a1a1a", flexShrink: 0, gap: 0 }}>
              {PAIRS.map((s) => <SymbolTab key={s} symbol={s} active={sym === s} onClick={() => setSym(s)} />)}
              <div style={{ flex: 1 }} />
              <div style={{ display: "flex", gap: 2, marginRight: 12 }}>
                {INTERVALS.map((i) => (
                  <button key={i} onClick={() => setIv(i)} style={{
                    padding: "3px 7px", fontSize: 11, fontFamily: "monospace",
                    background: iv === i ? "#1a1a1a" : "transparent",
                    color: iv === i ? "#00FF85" : "#555",
                    border: "none", borderRadius: 3, cursor: "pointer",
                  }}>{i}</button>
                ))}
              </div>
              {regime && <RegimeBadge regime={regime.regime} confidence={regime.confidence} compact />}
              <div style={{ width: 6, height: 6, borderRadius: "50%", background: connected ? "#00FF85" : "#333", marginLeft: 10 }} className={connected ? "blink" : ""} />
            </div>

            {/* Chart */}
            <div style={{ flex: 1, minHeight: 0 }}>
              <TradingChart exchange="bybit" symbol={sym} interval={iv} />
            </div>

            {/* Positions */}
            <div style={{ maxHeight: 160, borderTop: "1px solid #1a1a1a", overflow: "hidden", display: "flex", flexDirection: "column", flexShrink: 0 }}>
              <div style={{ padding: "6px 12px", borderBottom: "1px solid #141414", display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                <span style={{ fontSize: 10, color: "#555", letterSpacing: 1.5 }}>ПОЗИЦИИ</span>
                {allPositions.length > 0 && (
                  <span style={{ fontSize: 9, color: "#00FF85", background: "rgba(0,255,133,0.1)", padding: "1px 5px", borderRadius: 3, fontFamily: "monospace" }}>
                    {allPositions.length}
                  </span>
                )}
              </div>
              <div style={{ overflowY: "auto", flex: 1 }}>
                {allPositions.length === 0 ? (
                  <div style={{ padding: "16px 12px", color: "#2a2a2a", fontSize: 12, fontFamily: "monospace" }}>нет открытых позиций</div>
                ) : (
                  allPositions.map(({ pos, exchange }, i) => <PositionRow key={i} position={pos} exchange={exchange} />)
                )}
              </div>
            </div>
          </div>

          {/* Right sidebar */}
          <div style={{ width: 300, display: "flex", flexDirection: "column", overflow: "hidden", flexShrink: 0 }}>
            {/* Regime */}
            <div style={{ padding: 12, borderBottom: "1px solid #1a1a1a", flexShrink: 0 }}>
              {regime ? (
                <>
                  <RegimeBadge regime={regime.regime} confidence={regime.confidence} description={regime.description} />
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 4, marginTop: 8 }}>
                    {[
                      ["ADX", regime.adx?.toFixed(1)],
                      ["ATR%", (regime.atr_pct ?? 0).toFixed(3) + "%"],
                      ["BB W", (regime.bb_width_pct ?? 0).toFixed(2) + "%"],
                      ["Trend", regime.trend_direction > 0 ? "↑ Up" : regime.trend_direction < 0 ? "↓ Down" : "— Flat"],
                    ].map(([k, v]) => (
                      <div key={k as string} style={{ display: "flex", justifyContent: "space-between", padding: "3px 7px", background: "#0d0d0d", borderRadius: 3 }}>
                        <span style={{ fontSize: 10, color: "#444" }}>{k}</span>
                        <span style={{ fontSize: 10, color: "#777", fontFamily: "monospace" }}>{v}</span>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div style={{ color: "#333", fontSize: 11, fontFamily: "monospace" }}>загрузка режима...</div>
              )}
            </div>

            {/* Agent feed */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "8px 12px", borderBottom: "1px solid #1a1a1a", flexShrink: 0 }}>
              <span style={{ fontSize: 10, color: "#555", letterSpacing: 1.5 }}>АГЕНТ</span>
              <div style={{ width: 5, height: 5, borderRadius: "50%", background: "#00FF85" }} className="blink" />
            </div>
            <div style={{ flex: 1, overflowY: "auto", padding: "4px 8px" }}>
              <AgentFeed />
            </div>
          </div>
        </div>
      </div>
    </WsProvider>
  );
}
