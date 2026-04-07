"use client";
import Num from "./Num";

interface Props {
  pnlUsdt: number;
  pnlPct: number;        // 0-1
  targetPct?: number;    // default 0.12
}

export default function DailyProgress({ pnlUsdt, pnlPct, targetPct = 0.12 }: Props) {
  const progress = Math.min(Math.max(pnlPct / targetPct, 0), 1);
  const pct = pnlPct * 100;
  const targetPctDisplay = targetPct * 100;

  const color = pct >= targetPctDisplay
    ? "#00FF85"
    : pct >= targetPctDisplay * 0.5
    ? "#FFB800"
    : pct < 0
    ? "#FF3B5C"
    : "#888";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <span style={{ fontSize: 10, color: "#555", letterSpacing: 1, textTransform: "uppercase" }}>
          Дневной P&L
        </span>
        <span style={{ fontSize: 10, color: "#333", fontFamily: "monospace" }}>
          цель {targetPctDisplay}%
        </span>
      </div>

      <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
        <Num
          value={pnlUsdt}
          prefix={pnlUsdt >= 0 ? "+$" : "-$"}
          decimals={2}
          className="text-2xl font-semibold"
          style={{ color } as any}
        />
        <Num
          value={Math.abs(pct)}
          suffix="%"
          decimals={2}
          className="text-sm"
          style={{ color } as any}
        />
      </div>

      {/* Progress bar */}
      <div style={{ position: "relative", height: 4, background: "#1a1a1a", borderRadius: 2 }}>
        <div
          style={{
            position: "absolute",
            height: "100%",
            width: `${progress * 100}%`,
            background: color,
            borderRadius: 2,
            transition: "width 0.6s ease",
            boxShadow: pct > 0 ? `0 0 8px ${color}66` : "none",
          }}
        />
        {/* Target marker */}
        <div
          style={{
            position: "absolute",
            right: 0,
            top: -2,
            width: 1,
            height: 8,
            background: "#333",
          }}
        />
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10, color: "#333" }}>
        <span>$0</span>
        <span>{targetPctDisplay}%</span>
      </div>
    </div>
  );
}
