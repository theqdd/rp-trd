"use client";
import Num from "./Num";

interface Props {
  exchange: string;
  balance: number;
  pnl: number;
  positions: number;
  manual?: boolean;
}

const EXCHANGE_COLOR: Record<string, string> = {
  bybit: "#F7A600",
  mexc: "#2DCAFF",
  tg_wallet: "#2AABEE",
  total: "#00FF85",
};

const EXCHANGE_LABEL: Record<string, string> = {
  bybit: "BYBIT",
  mexc: "MEXC",
  tg_wallet: "TG WALLET",
  total: "TOTAL",
};

export default function BalanceCard({ exchange, balance, pnl, positions, manual }: Props) {
  const color = EXCHANGE_COLOR[exchange] || "#888";
  const label = EXCHANGE_LABEL[exchange] || exchange.toUpperCase();
  const isTotal = exchange === "total";

  return (
    <div
      style={{
        background: "#111",
        border: `1px solid ${isTotal ? "#00FF85" : "#1a1a1a"}`,
        borderRadius: 8,
        padding: "14px 16px",
        display: "flex",
        flexDirection: "column",
        gap: 6,
        position: "relative",
        overflow: "hidden",
      }}
      className={isTotal ? "glow-green" : ""}
    >
      {/* Accent bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: 2,
          height: "100%",
          background: color,
          borderRadius: "2px 0 0 2px",
        }}
      />

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span
          style={{
            fontSize: 10,
            fontWeight: 600,
            letterSpacing: 1.5,
            color: color,
            fontFamily: "JetBrains Mono, monospace",
          }}
        >
          {label}
        </span>
        {manual && (
          <span style={{ fontSize: 9, color: "#555", letterSpacing: 1 }}>MANUAL</span>
        )}
        {positions > 0 && (
          <span style={{ fontSize: 9, color: "#555" }}>
            {positions} pos
          </span>
        )}
      </div>

      <Num
        value={balance}
        prefix="$"
        decimals={2}
        className={`text-2xl font-semibold ${isTotal ? "text-[#f0f0f0]" : "text-[#e0e0e0]"}`}
      />

      <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
        <Num
          value={pnl}
          prefix={pnl >= 0 ? "+$" : "-$"}
          decimals={2}
          colorize
          className="text-xs"
        />
        <span style={{ color: "#333", fontSize: 10 }}>·</span>
        <span style={{ fontSize: 10, color: "#555" }}>today</span>
      </div>
    </div>
  );
}
