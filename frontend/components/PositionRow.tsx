"use client";
import Num from "./Num";

interface Position {
  symbol: string;
  side: string;
  size_usdt: number;
  entry_price: number;
  mark_price: number;
  leverage: number;
  unrealized_pnl: number;
  sl_price?: number;
  tp_price?: number;
}

interface Props {
  position: Position;
  exchange: string;
}

export default function PositionRow({ position: p, exchange }: Props) {
  const isLong = p.side === "long";
  const pnlPct = p.size_usdt > 0 ? (p.unrealized_pnl / p.size_usdt) * 100 * p.leverage : 0;

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "80px 60px 80px 90px 80px 80px 80px 80px",
        alignItems: "center",
        padding: "8px 12px",
        borderBottom: "1px solid #141414",
        gap: 8,
        fontSize: 12,
        fontFamily: "JetBrains Mono, monospace",
      }}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <span style={{ color: "#f0f0f0", fontWeight: 500 }}>{p.symbol.replace("USDT", "")}/USDT</span>
        <span style={{ fontSize: 9, color: "#444", textTransform: "uppercase" }}>{exchange}</span>
      </div>

      <span
        style={{
          color: isLong ? "#00FF85" : "#FF3B5C",
          fontWeight: 600,
          fontSize: 11,
          letterSpacing: 0.5,
        }}
      >
        {isLong ? "LONG" : "SHORT"}
      </span>

      <span style={{ color: "#888" }}>{p.leverage}x</span>

      <Num value={p.entry_price} decimals={4} className="text-[#888]" />
      <Num value={p.mark_price} decimals={4} className="text-[#f0f0f0]" />

      <Num
        value={p.unrealized_pnl}
        prefix={p.unrealized_pnl >= 0 ? "+$" : "-$"}
        decimals={2}
        colorize
      />

      <Num
        value={Math.abs(pnlPct)}
        suffix="%"
        decimals={2}
        className={pnlPct >= 0 ? "text-[#00FF85]" : "text-[#FF3B5C]"}
      />

      <div style={{ display: "flex", gap: 4, fontSize: 10, color: "#444" }}>
        {p.sl_price && <span>SL {p.sl_price.toFixed(2)}</span>}
      </div>
    </div>
  );
}
