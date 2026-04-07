"use client";
import useSWR from "swr";
import WsProvider from "@/components/WsProvider";
import { useStore } from "@/lib/store";
import { endpoints, apiFetch } from "@/lib/api";
import Num from "@/components/Num";

const EXCHANGE_LABEL: Record<string, string> = {
  bybit: "BYBIT", mexc: "MEXC", tg_wallet: "TG WALLET",
};

function SpreadBar({ pct, max = 0.5 }: { pct: number; max?: number }) {
  const w = Math.min((pct / max) * 100, 100);
  const color = pct >= 0.3 ? "#00FF85" : pct >= 0.15 ? "#FFB800" : "#333";
  return (
    <div style={{ height: 3, background: "#1a1a1a", borderRadius: 2, width: 80 }}>
      <div style={{ height: "100%", width: `${w}%`, background: color, borderRadius: 2, transition: "width 0.4s" }} />
    </div>
  );
}

function TickerRow({ exchange, symbol, bid, ask, mid }: any) {
  return (
    <div style={{
      display: "grid",
      gridTemplateColumns: "100px 120px 120px 120px",
      gap: 0,
      padding: "8px 16px",
      borderBottom: "1px solid #111",
      alignItems: "center",
      fontSize: 12,
      fontFamily: "monospace",
    }}>
      <span style={{ color: "#555", fontSize: 10, letterSpacing: 1 }}>{EXCHANGE_LABEL[exchange] || exchange}</span>
      <Num value={bid} decimals={4} className="text-[#888]" />
      <Num value={ask} decimals={4} className="text-[#888]" />
      <Num value={mid} decimals={4} className="text-[#f0f0f0]" />
    </div>
  );
}

export default function SpreadsPage() {
  const { data: snapshot } = useSWR(endpoints.spreads, (u: string) => apiFetch<any>(u), { refreshInterval: 3000 });
  const { data: alerts } = useSWR(endpoints.spreadAlerts, (u: string) => apiFetch<any>(u), { refreshInterval: 3000 });
  const spreadAlerts = useStore((s) => s.spreadAlerts);

  const symbols = snapshot ? Object.keys(snapshot) : ["ETHUSDT", "TONUSDT"];

  return (
    <WsProvider>
      <div style={{ height: "100vh", display: "flex", flexDirection: "column", overflow: "hidden" }}>
        <div style={{ padding: "14px 16px", borderBottom: "1px solid #1a1a1a", flexShrink: 0 }}>
          <span style={{ fontSize: 11, color: "#555", letterSpacing: 2 }}>МОНИТОРИНГ СПРЕДОВ</span>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 20 }}>

          {/* Per-symbol tables */}
          {symbols.map((symbol) => {
            const exchanges = snapshot?.[symbol] || {};
            const symAlerts = alerts?.[symbol] || [];

            return (
              <div key={symbol} style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, overflow: "hidden" }}>
                {/* Symbol header */}
                <div style={{ padding: "10px 16px", borderBottom: "1px solid #1a1a1a", display: "flex", alignItems: "center", gap: 12 }}>
                  <span style={{ fontFamily: "monospace", fontWeight: 600, color: "#f0f0f0" }}>
                    {symbol.replace("USDT", "")}/USDT
                  </span>
                  {symAlerts.map((a: any, i: number) => (
                    <span key={i} style={{
                      fontSize: 10, fontFamily: "monospace",
                      color: a.urgent ? "#00FF85" : "#FFB800",
                      background: a.urgent ? "rgba(0,255,133,0.1)" : "rgba(255,184,0,0.1)",
                      padding: "2px 8px", borderRadius: 4,
                    }}>
                      {a.exchange_a.toUpperCase()} ↔ {a.exchange_b.toUpperCase()}: {a.spread_pct.toFixed(3)}%
                      {a.urgent && " 🎯"}
                    </span>
                  ))}
                </div>

                {/* Table header */}
                <div style={{
                  display: "grid", gridTemplateColumns: "100px 120px 120px 120px",
                  padding: "6px 16px", fontSize: 9, color: "#333", letterSpacing: 1,
                }}>
                  <span>БИРЖА</span><span>BID</span><span>ASK</span><span>MID</span>
                </div>

                {/* Ticker rows */}
                {Object.entries(exchanges).map(([ex, t]: any) => (
                  <TickerRow key={ex} exchange={ex} symbol={symbol} bid={t.bid} ask={t.ask} mid={t.mid} />
                ))}

                {/* Spread matrix */}
                {symAlerts.length > 0 && (
                  <div style={{ padding: "10px 16px", borderTop: "1px solid #111", display: "flex", flexDirection: "column", gap: 6 }}>
                    {symAlerts.map((a: any, i: number) => (
                      <div key={i} style={{ display: "flex", alignItems: "center", gap: 12 }}>
                        <span style={{ fontSize: 10, color: "#555", fontFamily: "monospace", minWidth: 160 }}>
                          {EXCHANGE_LABEL[a.exchange_a]} → {EXCHANGE_LABEL[a.exchange_b]}
                        </span>
                        <SpreadBar pct={a.spread_pct} />
                        <span style={{
                          fontSize: 11, fontFamily: "monospace",
                          color: a.spread_pct >= 0.3 ? "#00FF85" : a.spread_pct >= 0.15 ? "#FFB800" : "#555",
                          fontWeight: a.urgent ? 700 : 400,
                        }}>
                          {a.spread_pct.toFixed(4)}%
                        </span>
                        {a.spread_pct >= 0.15 && (
                          <span style={{ fontSize: 10, color: "#555" }}>{a.label}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}

          {/* Live alert feed */}
          <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, overflow: "hidden" }}>
            <div style={{ padding: "10px 16px", borderBottom: "1px solid #1a1a1a" }}>
              <span style={{ fontSize: 10, color: "#555", letterSpacing: 2 }}>ИСТОРИЯ АЛЕРТОВ</span>
            </div>
            <div style={{ maxHeight: 200, overflowY: "auto" }}>
              {spreadAlerts.length === 0 ? (
                <div style={{ padding: "16px", color: "#2a2a2a", fontSize: 12, fontFamily: "monospace" }}>нет алертов</div>
              ) : (
                spreadAlerts.map((a, i) => (
                  <div key={i} style={{
                    padding: "6px 16px", borderBottom: "1px solid #111",
                    display: "flex", gap: 12, alignItems: "center", fontSize: 11, fontFamily: "monospace",
                  }}>
                    <span style={{ color: "#444" }}>{new Date(a.ts).toLocaleTimeString("ru-RU")}</span>
                    <span style={{ color: "#f0f0f0" }}>{a.symbol.replace("USDT", "")}</span>
                    <span style={{ color: a.urgent ? "#00FF85" : "#FFB800" }}>{a.spread_pct.toFixed(3)}%</span>
                    <span style={{ color: "#555", flex: 1 }}>{a.label}</span>
                    {a.urgent && <span style={{ color: "#00FF85", fontSize: 9, letterSpacing: 1 }}>ARB</span>}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </WsProvider>
  );
}
