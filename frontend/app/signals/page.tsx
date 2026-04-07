"use client";
import WsProvider from "@/components/WsProvider";
import { useStore } from "@/lib/store";

function SignalCard({ signal, onDismiss }: { signal: any; onDismiss: () => void }) {
  const isLong = signal.side === "long";

  return (
    <div
      className="slide-up"
      style={{
        background: "#111",
        border: `1px solid ${isLong ? "rgba(0,255,133,0.2)" : "rgba(255,59,92,0.2)"}`,
        borderRadius: 8,
        padding: 16,
        display: "flex",
        flexDirection: "column",
        gap: 12,
      }}
    >
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <span style={{
            fontSize: 13, fontWeight: 700, color: "#f0f0f0", fontFamily: "monospace"
          }}>
            {signal.symbol.replace("USDT", "")}/USDT
          </span>
          <span style={{
            fontSize: 11, fontWeight: 600, letterSpacing: 1,
            color: isLong ? "#00FF85" : "#FF3B5C",
            background: isLong ? "rgba(0,255,133,0.1)" : "rgba(255,59,92,0.1)",
            padding: "2px 8px", borderRadius: 3,
          }}>
            {isLong ? "LONG" : "SHORT"}
          </span>
          <span style={{ fontSize: 10, color: "#555", letterSpacing: 1 }}>
            {signal.exchange.toUpperCase()}
          </span>
          <span style={{ fontSize: 10, color: "#444", letterSpacing: 0.5 }}>
            {signal.strategy}
          </span>
        </div>
        <span style={{ fontSize: 10, color: "#333", fontFamily: "monospace" }}>
          {new Date(signal.ts).toLocaleTimeString("ru-RU")}
        </span>
      </div>

      {/* Levels */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 8 }}>
        {[
          { label: "ВХОД", value: signal.entry, color: "#f0f0f0" },
          { label: "СТОП", value: signal.sl, color: "#FF3B5C" },
          { label: "ТЕЙК", value: signal.tp, color: "#00FF85" },
          { label: "R:R", value: signal.rr, color: "#888", noFormat: true },
        ].map(({ label, value, color, noFormat }) => (
          <div key={label} style={{ background: "#0d0d0d", borderRadius: 4, padding: "8px 10px" }}>
            <div style={{ fontSize: 9, color: "#444", letterSpacing: 1, marginBottom: 4 }}>{label}</div>
            <div style={{ fontSize: 13, fontFamily: "monospace", color, fontWeight: 500 }}>
              {noFormat ? `1:${value}` : value?.toFixed?.(4)}
            </div>
          </div>
        ))}
      </div>

      {/* Size */}
      <div style={{ display: "flex", gap: 12, fontSize: 11, color: "#555" }}>
        <span>Размер: <span style={{ color: "#888", fontFamily: "monospace" }}>${signal.size_usdt} USDT</span></span>
        <span>·</span>
        <span>Режим: <span style={{ color: "#666" }}>{signal.regime}</span></span>
      </div>

      {/* Reasoning */}
      {signal.reasoning && (
        <div style={{ fontSize: 11, color: "#555", lineHeight: 1.6, borderTop: "1px solid #1a1a1a", paddingTop: 10 }}>
          {signal.reasoning}
        </div>
      )}

      {/* Actions */}
      <div style={{ display: "flex", gap: 8 }}>
        <button
          style={{
            flex: 1, padding: "10px 0", borderRadius: 6,
            background: isLong ? "#00FF85" : "#FF3B5C",
            color: "#000", fontWeight: 700, fontSize: 12, border: "none", cursor: "pointer",
            letterSpacing: 0.5,
          }}
          onClick={onDismiss}
        >
          ✓ Открыл на {signal.exchange.toUpperCase()}
        </button>
        <button
          style={{
            padding: "10px 16px", borderRadius: 6,
            background: "transparent", border: "1px solid #2a2a2a",
            color: "#555", fontSize: 12, cursor: "pointer",
          }}
          onClick={onDismiss}
        >
          Пропустить
        </button>
      </div>
    </div>
  );
}

export default function SignalsPage() {
  const { signals, dismissSignal, agentLogs } = useStore();
  const pending = signals.filter((s) => s.status === "pending");
  const recent = agentLogs.filter((l) => l.action === "CONFIRM").slice(0, 20);

  return (
    <WsProvider>
      <div style={{ height: "100vh", display: "flex", overflow: "hidden" }}>

        {/* Pending signals */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden", borderRight: "1px solid #1a1a1a" }}>
          <div style={{ padding: "14px 16px", borderBottom: "1px solid #1a1a1a", display: "flex", alignItems: "center", gap: 10, flexShrink: 0 }}>
            <span style={{ fontSize: 11, color: "#555", letterSpacing: 2 }}>СИГНАЛЫ К ОТКРЫТИЮ</span>
            {pending.length > 0 && (
              <span style={{ fontSize: 10, background: "rgba(0,255,133,0.15)", color: "#00FF85", padding: "2px 8px", borderRadius: 10, fontFamily: "monospace" }}>
                {pending.length}
              </span>
            )}
          </div>

          <div style={{ flex: 1, overflowY: "auto", padding: 12, display: "flex", flexDirection: "column", gap: 10 }}>
            {pending.length === 0 ? (
              <div style={{ color: "#2a2a2a", fontFamily: "monospace", fontSize: 13, padding: "40px 0", textAlign: "center" }}>
                нет ожидающих сигналов
              </div>
            ) : (
              pending.map((s) => (
                <SignalCard key={s.id} signal={s} onDismiss={() => dismissSignal(s.id)} />
              ))
            )}
          </div>
        </div>

        {/* Recent confirmations */}
        <div style={{ width: 340, display: "flex", flexDirection: "column", overflow: "hidden" }}>
          <div style={{ padding: "14px 16px", borderBottom: "1px solid #1a1a1a", flexShrink: 0 }}>
            <span style={{ fontSize: 11, color: "#555", letterSpacing: 2 }}>ПОДТВЕРЖДЁННЫЕ</span>
          </div>
          <div style={{ flex: 1, overflowY: "auto", padding: "8px 12px", display: "flex", flexDirection: "column", gap: 4 }}>
            {recent.map((log) => (
              <div key={log.id} style={{
                padding: "8px 10px", borderRadius: 4,
                background: "rgba(0,255,133,0.04)", borderLeft: "2px solid #00FF85",
                display: "flex", flexDirection: "column", gap: 4,
              }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ fontSize: 11, fontFamily: "monospace", color: "#f0f0f0" }}>{log.symbol}</span>
                  <span style={{ fontSize: 10, color: "#444", fontFamily: "monospace" }}>
                    {new Date(log.ts).toLocaleTimeString("ru-RU")}
                  </span>
                </div>
                {log.setup && (
                  <div style={{ display: "flex", gap: 8, fontSize: 10, fontFamily: "monospace", color: "#666" }}>
                    <span style={{ color: log.setup.side === "long" ? "#00FF85" : "#FF3B5C" }}>
                      {log.setup.side.toUpperCase()}
                    </span>
                    <span>@ {log.setup.entry.toFixed(4)}</span>
                    <span>R:R {log.setup.rr}</span>
                  </div>
                )}
                <div style={{ fontSize: 10, color: "#555" }}>{log.reasoning?.slice(0, 80)}...</div>
              </div>
            ))}
            {recent.length === 0 && (
              <div style={{ color: "#2a2a2a", fontSize: 12, fontFamily: "monospace", padding: "20px 0" }}>
                нет данных
              </div>
            )}
          </div>
        </div>
      </div>
    </WsProvider>
  );
}
