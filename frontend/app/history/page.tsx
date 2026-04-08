"use client";
import useSWR from "swr";
import WsProvider from "@/components/WsProvider";
import { useStore } from "@/lib/store";
import { endpoints, apiFetch } from "@/lib/api";
import Num from "@/components/Num";

function StatCard({ label, value, sub, color = "#888" }: { label: string; value: string | number; sub?: string; color?: string }) {
  return (
    <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, padding: "14px 16px" }}>
      <div style={{ fontSize: 9, color: "#444", letterSpacing: 1.5, marginBottom: 8 }}>{label}</div>
      <div style={{ fontSize: 22, fontFamily: "monospace", fontWeight: 600, color }}>{value}</div>
      {sub && <div style={{ fontSize: 10, color: "#333", marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

const ACTION_COLOR: Record<string, string> = {
  CONFIRM: "#00FF85", REJECT: "#FF3B5C", SKIP: "#333", ERROR: "#FFB800",
};
const ACTION_LABEL: Record<string, string> = {
  CONFIRM: "ОТКРЫТ", REJECT: "ОТКЛОНЁН", SKIP: "ПРОПУСК", ERROR: "ОШИБКА",
};

export default function HistoryPage() {
  const { data: stats } = useSWR(endpoints.tradeStats, (u: string) => apiFetch<any>(u), { refreshInterval: 10000 });
  const { data: overview } = useSWR(`${endpoints.tradeOverview}?days=7`, (u: string) => apiFetch<any>(u), { refreshInterval: 30000 });
  const { data: dbLogs } = useSWR(`${endpoints.agentLogs}?limit=100`, (u: string) => apiFetch<any>(u), { refreshInterval: 15000 });
  const { data: trades } = useSWR(`${endpoints.trades}?limit=50`, (u: string) => apiFetch<any>(u), { refreshInterval: 10000 });

  // Fall back to in-memory WS logs if DB not available yet
  const wsLogs = useStore((s) => s.agentLogs);
  const logs = dbLogs?.length > 0 ? dbLogs : wsLogs;

  const confirms = logs.filter((l: any) => l.action === "CONFIRM").length;
  const rejects  = logs.filter((l: any) => l.action === "REJECT").length;
  const skips    = logs.filter((l: any) => l.action === "SKIP").length;
  const total    = logs.length || 1;

  const pnl = stats?.pnl_usdt || 0;
  const winrate = stats?.winrate_pct || 0;

  return (
    <WsProvider>
      <div style={{ height: "100vh", overflowY: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 14 }}>

        {/* Today stats */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 8 }}>
          <StatCard label="СДЕЛОК СЕГОДНЯ" value={stats?.trades_closed ?? "—"} sub={`из ${stats?.trades_total ?? 0} всего`} color="#888" />
          <StatCard label="ВИНРЕЙТ" value={winrate ? `${winrate.toFixed(1)}%` : "—"} sub={`${stats?.wins ?? 0}W / ${stats?.losses ?? 0}L`} color={winrate >= 60 ? "#00FF85" : winrate >= 40 ? "#FFB800" : "#FF3B5C"} />
          <StatCard label="P&L СЕГОДНЯ" value={`${pnl >= 0 ? "+" : ""}$${pnl.toFixed(2)}`} color={pnl > 0 ? "#00FF85" : pnl < 0 ? "#FF3B5C" : "#888"} />
          <StatCard label="ЛУЧШАЯ СДЕЛКА" value={`+$${(stats?.best_trade ?? 0).toFixed(2)}`} color="#00FF85" />
          <StatCard label="ХУДШАЯ СДЕЛКА" value={`-$${Math.abs(stats?.worst_trade ?? 0).toFixed(2)}`} color="#FF3B5C" />
          <StatCard label="СЕРИЯ УБЫТКОВ" value={stats?.consecutive_losses ?? 0} sub="подряд" color={stats?.consecutive_losses >= 3 ? "#FF3B5C" : "#888"} />
        </div>

        {/* 7-day overview by strategy */}
        {overview?.by_strategy && (
          <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, padding: 14 }}>
            <div style={{ fontSize: 9, color: "#444", letterSpacing: 1.5, marginBottom: 12 }}>ЗА 7 ДНЕЙ — ПО СТРАТЕГИЯМ</div>
            <div style={{ display: "flex", gap: 8 }}>
              {Object.entries(overview.by_strategy).map(([strat, d]: any) => (
                <div key={strat} style={{ flex: 1, background: "#0d0d0d", borderRadius: 6, padding: "10px 12px" }}>
                  <div style={{ fontSize: 10, color: "#555", marginBottom: 6, fontFamily: "monospace" }}>{strat}</div>
                  <div style={{ fontSize: 16, fontFamily: "monospace", fontWeight: 600, color: d.pnl >= 0 ? "#00FF85" : "#FF3B5C" }}>
                    {d.pnl >= 0 ? "+" : ""}${d.pnl.toFixed(1)}
                  </div>
                  <div style={{ fontSize: 10, color: "#444", marginTop: 4 }}>{d.count} сделок · {d.winrate}% win</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Agent activity bar */}
        <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, padding: "12px 16px", display: "flex", gap: 20, alignItems: "center" }}>
          <span style={{ fontSize: 9, color: "#444", letterSpacing: 1.5, minWidth: 70 }}>АГЕНТ СЕЙЧАС</span>
          {[
            { label: "Открыл", value: confirms, color: "#00FF85" },
            { label: "Отклонил", value: rejects, color: "#FF3B5C" },
            { label: "Пропустил", value: skips, color: "#333" },
          ].map(({ label, value, color }) => (
            <div key={label} style={{ display: "flex", gap: 6, alignItems: "baseline" }}>
              <span style={{ fontSize: 20, fontFamily: "monospace", fontWeight: 600, color }}>{value}</span>
              <span style={{ fontSize: 10, color: "#444" }}>{label}</span>
            </div>
          ))}
          <div style={{ flex: 1, height: 4, background: "#1a1a1a", borderRadius: 2, overflow: "hidden", display: "flex" }}>
            <div style={{ height: "100%", width: `${(confirms / total) * 100}%`, background: "#00FF85", transition: "width 0.5s" }} />
            <div style={{ height: "100%", width: `${(rejects / total) * 100}%`, background: "#FF3B5C", transition: "width 0.5s" }} />
            <div style={{ height: "100%", flex: 1, background: "#1a1a1a" }} />
          </div>
        </div>

        {/* Trades table */}
        {trades?.length > 0 && (
          <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, overflow: "hidden" }}>
            <div style={{ padding: "10px 16px", borderBottom: "1px solid #1a1a1a" }}>
              <span style={{ fontSize: 9, color: "#444", letterSpacing: 1.5 }}>СДЕЛКИ</span>
            </div>
            <div style={{ overflowX: "auto" }}>
              <div style={{ display: "grid", gridTemplateColumns: "50px 90px 60px 80px 90px 90px 80px 80px 1fr", padding: "6px 16px", fontSize: 9, color: "#333", letterSpacing: 0.5, borderBottom: "1px solid #111", minWidth: 700 }}>
                <span>#</span><span>ВРЕМЯ</span><span>ПАРА</span><span>СТОРОНА</span><span>ВХОД</span><span>ВЫХОД</span><span>P&L $</span><span>P&L %</span><span>СТРАТЕГИЯ</span>
              </div>
              {trades.slice(0, 30).map((t: any) => {
                const isWin = (t.pnl_usdt || 0) > 0;
                return (
                  <div key={t.id} style={{ display: "grid", gridTemplateColumns: "50px 90px 60px 80px 90px 90px 80px 80px 1fr", padding: "7px 16px", borderBottom: "1px solid #0d0d0d", fontSize: 11, fontFamily: "monospace", alignItems: "center", minWidth: 700 }}>
                    <span style={{ color: "#333" }}>{t.id}</span>
                    <span style={{ color: "#444" }}>{new Date(t.created_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</span>
                    <span style={{ color: "#888" }}>{t.symbol?.replace("USDT", "")}</span>
                    <span style={{ color: t.side === "long" ? "#00FF85" : "#FF3B5C", fontWeight: 600, fontSize: 10 }}>{t.side?.toUpperCase()}</span>
                    <span style={{ color: "#666" }}>{t.entry_price?.toFixed(4)}</span>
                    <span style={{ color: t.exit_price ? "#888" : "#333" }}>{t.exit_price?.toFixed(4) || "—"}</span>
                    <span style={{ color: isWin ? "#00FF85" : t.pnl_usdt ? "#FF3B5C" : "#333", fontWeight: 600 }}>
                      {t.pnl_usdt != null ? `${t.pnl_usdt >= 0 ? "+" : ""}$${t.pnl_usdt.toFixed(2)}` : "—"}
                    </span>
                    <span style={{ color: isWin ? "#00FF85" : t.pnl_pct ? "#FF3B5C" : "#333" }}>
                      {t.pnl_pct != null ? `${t.pnl_pct >= 0 ? "+" : ""}${t.pnl_pct.toFixed(2)}%` : "—"}
                    </span>
                    <span style={{ color: "#444", fontSize: 10 }}>{t.strategy}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Agent log table */}
        <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, overflow: "hidden" }}>
          <div style={{ padding: "10px 16px", borderBottom: "1px solid #1a1a1a" }}>
            <span style={{ fontSize: 9, color: "#444", letterSpacing: 1.5 }}>ЛОГ АГЕНТА</span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "60px 70px 80px 70px 1fr", padding: "6px 16px", fontSize: 9, color: "#333", letterSpacing: 0.5, borderBottom: "1px solid #111" }}>
            <span>ВРЕМЯ</span><span>СИМВОЛ</span><span>ДЕЙСТВИЕ</span><span>РЕЖИМ</span><span>ОБОСНОВАНИЕ</span>
          </div>
          <div style={{ maxHeight: 300, overflowY: "auto" }}>
            {logs.length === 0 ? (
              <div style={{ padding: "20px 16px", color: "#2a2a2a", fontSize: 12, fontFamily: "monospace" }}>агент ещё не запускался</div>
            ) : (
              logs.map((l: any, i: number) => (
                <div key={l.id || i} style={{ display: "grid", gridTemplateColumns: "60px 70px 80px 70px 1fr", padding: "7px 16px", borderBottom: "1px solid #0d0d0d", fontSize: 11, fontFamily: "monospace", alignItems: "start" }}>
                  <span style={{ color: "#333" }}>{new Date(l.ts || l.created_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</span>
                  <span style={{ color: "#777" }}>{l.symbol?.replace("USDT", "")}</span>
                  <span style={{ color: ACTION_COLOR[l.action] || "#555", fontWeight: 600, fontSize: 10 }}>{ACTION_LABEL[l.action] || l.action}</span>
                  <span style={{ color: "#444", fontSize: 10 }}>{l.regime}</span>
                  <span style={{ color: "#444", lineHeight: 1.5, fontSize: 10 }}>{l.reasoning}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </WsProvider>
  );
}
