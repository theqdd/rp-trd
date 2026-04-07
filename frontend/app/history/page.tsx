"use client";
import WsProvider from "@/components/WsProvider";
import { useStore } from "@/lib/store";

const STRATEGY_COLOR: Record<string, string> = {
  range_scalp: "#888",
  breakout: "#FFB800",
  trend_pullback: "#3B82F6",
  volatility_micro: "#FF3B5C",
  spread_arb: "#00FF85",
};

function StatCard({ label, value, sub, color = "#f0f0f0" }: { label: string; value: string; sub?: string; color?: string }) {
  return (
    <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, padding: "14px 16px" }}>
      <div style={{ fontSize: 9, color: "#444", letterSpacing: 1.5, marginBottom: 8, textTransform: "uppercase" }}>{label}</div>
      <div style={{ fontSize: 22, fontFamily: "monospace", fontWeight: 600, color }}>{value}</div>
      {sub && <div style={{ fontSize: 10, color: "#444", marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

export default function HistoryPage() {
  const agentLogs = useStore((s) => s.agentLogs);

  // Mock stats until real DB data
  const stats = [
    { label: "Сделок сегодня", value: "0", sub: "из 20 макс", color: "#888" },
    { label: "Винрейт", value: "—", sub: "нет данных", color: "#888" },
    { label: "Средний R", value: "—", sub: "реализованный", color: "#888" },
    { label: "P&L сегодня", value: "$0.00", sub: "0.00%", color: "#888" },
    { label: "Макс просадка", value: "$0.00", sub: "сегодня", color: "#888" },
    { label: "Серия побед", value: "0", sub: "подряд", color: "#888" },
  ];

  const confirms = agentLogs.filter((l) => l.action === "CONFIRM");
  const skips = agentLogs.filter((l) => l.action === "SKIP");
  const rejects = agentLogs.filter((l) => l.action === "REJECT");
  const total = agentLogs.length || 1;

  return (
    <WsProvider>
      <div style={{ height: "100vh", overflowY: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 16 }}>

        {/* Stats grid */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 8 }}>
          {stats.map((s) => (
            <StatCard key={s.label} {...s} />
          ))}
        </div>

        {/* Agent activity stats */}
        <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, padding: 16, display: "flex", gap: 20, alignItems: "center" }}>
          <span style={{ fontSize: 10, color: "#555", letterSpacing: 1.5, minWidth: 80 }}>АГЕНТ СЕГОДНЯ</span>
          {[
            { label: "Открыл", value: confirms.length, color: "#00FF85" },
            { label: "Отклонил", value: rejects.length, color: "#FF3B5C" },
            { label: "Пропустил", value: skips.length, color: "#555" },
          ].map(({ label, value, color }) => (
            <div key={label} style={{ display: "flex", gap: 6, alignItems: "baseline" }}>
              <span style={{ fontSize: 20, fontFamily: "monospace", fontWeight: 600, color }}>{value}</span>
              <span style={{ fontSize: 10, color: "#444" }}>{label}</span>
            </div>
          ))}
          {/* Mini bar */}
          <div style={{ flex: 1, height: 6, background: "#1a1a1a", borderRadius: 3, overflow: "hidden", display: "flex" }}>
            <div style={{ height: "100%", width: `${(confirms.length / total) * 100}%`, background: "#00FF85" }} />
            <div style={{ height: "100%", width: `${(rejects.length / total) * 100}%`, background: "#FF3B5C" }} />
            <div style={{ height: "100%", width: `${(skips.length / total) * 100}%`, background: "#2a2a2a" }} />
          </div>
        </div>

        {/* Agent log table */}
        <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, overflow: "hidden" }}>
          <div style={{ padding: "10px 16px", borderBottom: "1px solid #1a1a1a" }}>
            <span style={{ fontSize: 10, color: "#555", letterSpacing: 2 }}>ЛОГ АГЕНТА</span>
          </div>

          {/* Header */}
          <div style={{
            display: "grid", gridTemplateColumns: "60px 80px 80px 80px 1fr",
            padding: "6px 16px", fontSize: 9, color: "#333", letterSpacing: 1, borderBottom: "1px solid #111",
          }}>
            <span>ВРЕМЯ</span><span>СИМВОЛ</span><span>ДЕЙСТВИЕ</span><span>РЕЖИМ</span><span>ОБОСНОВАНИЕ</span>
          </div>

          <div style={{ maxHeight: "calc(100vh - 300px)", overflowY: "auto" }}>
            {agentLogs.length === 0 ? (
              <div style={{ padding: "20px 16px", color: "#2a2a2a", fontSize: 12, fontFamily: "monospace" }}>
                нет данных — агент ещё не запускался
              </div>
            ) : (
              agentLogs.map((log) => {
                const actionMeta = {
                  CONFIRM: { color: "#00FF85", label: "ОТКРЫТ" },
                  REJECT:  { color: "#FF3B5C", label: "ОТКЛОНЁН" },
                  SKIP:    { color: "#444",    label: "ПРОПУСК" },
                  ERROR:   { color: "#FFB800", label: "ОШИБКА" },
                }[log.action] || { color: "#555", label: log.action };

                return (
                  <div key={log.id} style={{
                    display: "grid", gridTemplateColumns: "60px 80px 80px 80px 1fr",
                    padding: "8px 16px", borderBottom: "1px solid #111",
                    alignItems: "start", gap: 8, fontSize: 11, fontFamily: "monospace",
                  }}>
                    <span style={{ color: "#444" }}>{new Date(log.ts).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</span>
                    <span style={{ color: "#888" }}>{log.symbol.replace("USDT", "")}</span>
                    <span style={{ color: actionMeta.color, fontWeight: 600, fontSize: 10 }}>{actionMeta.label}</span>
                    <span style={{ color: "#555", fontSize: 10 }}>{log.regime}</span>
                    <span style={{ color: "#555", lineHeight: 1.5, fontSize: 10 }}>{log.reasoning}</span>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </WsProvider>
  );
}
