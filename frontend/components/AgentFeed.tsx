"use client";
import { useStore } from "@/lib/store";

const ACTION_STYLE: Record<string, { color: string; label: string }> = {
  CONFIRM: { color: "#00FF85", label: "▶ ОТКРЫТ" },
  REJECT:  { color: "#FF3B5C", label: "✕ ОТКЛОНЁН" },
  SKIP:    { color: "#555",    label: "— ПРОПУСК" },
  ERROR:   { color: "#FFB800", label: "⚠ ОШИБКА" },
};

const REGIME_COLOR: Record<string, string> = {
  RANGE:    "#888",
  SQUEEZE:  "#FFB800",
  TREND:    "#3B82F6",
  VOLATILE: "#FF3B5C",
};

function timeAgo(ts: number) {
  const s = Math.floor((Date.now() - ts) / 1000);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  return `${Math.floor(s / 3600)}h`;
}

export default function AgentFeed() {
  const logs = useStore((s) => s.agentLogs);

  if (logs.length === 0) {
    return (
      <div style={{ color: "#333", fontSize: 12, padding: "20px 0", textAlign: "center" }}>
        Ожидание сигналов агента...
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 1, overflowY: "auto", maxHeight: "100%" }}>
      {logs.map((log) => {
        const style = ACTION_STYLE[log.action] || ACTION_STYLE.SKIP;
        const rc = REGIME_COLOR[log.regime] || "#555";
        return (
          <div
            key={log.id}
            className="slide-up"
            style={{
              padding: "8px 10px",
              borderRadius: 4,
              background: log.action === "CONFIRM" ? "rgba(0,255,133,0.04)" : "transparent",
              borderLeft: `2px solid ${style.color}`,
              display: "flex",
              flexDirection: "column",
              gap: 3,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <span style={{ fontSize: 10, color: style.color, fontFamily: "monospace", fontWeight: 600 }}>
                  {style.label}
                </span>
                <span style={{ fontSize: 11, color: "#f0f0f0", fontFamily: "monospace" }}>
                  {log.symbol}
                </span>
                {log.regime && (
                  <span style={{ fontSize: 9, color: rc, letterSpacing: 1 }}>
                    {log.regime}
                  </span>
                )}
              </div>
              <span style={{ fontSize: 10, color: "#444", fontFamily: "monospace" }}>
                {timeAgo(log.ts)}
              </span>
            </div>

            <div style={{ fontSize: 11, color: "#666", lineHeight: 1.5 }}>
              {log.reasoning}
            </div>

            {log.setup && log.action === "CONFIRM" && (
              <div
                style={{
                  display: "flex",
                  gap: 12,
                  marginTop: 2,
                  fontSize: 10,
                  fontFamily: "monospace",
                  color: "#888",
                }}
              >
                <span style={{ color: log.setup.side === "long" ? "#00FF85" : "#FF3B5C", fontWeight: 600 }}>
                  {log.setup.side.toUpperCase()}
                </span>
                <span>@ {log.setup.entry.toFixed(4)}</span>
                <span>SL {log.setup.sl.toFixed(4)}</span>
                <span>TP {log.setup.tp.toFixed(4)}</span>
                <span style={{ color: "#00FF85" }}>R:R {log.setup.rr}</span>
                <span>${log.setup.size_usdt}</span>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
