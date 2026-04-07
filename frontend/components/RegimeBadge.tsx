"use client";

const REGIME_META: Record<string, { color: string; bg: string; label: string; desc: string }> = {
  RANGE:    { color: "#888",    bg: "rgba(136,136,136,0.08)", label: "RANGE",    desc: "Боковик" },
  SQUEEZE:  { color: "#FFB800", bg: "rgba(255,184,0,0.08)",   label: "SQUEEZE",  desc: "Сжатие" },
  TREND:    { color: "#3B82F6", bg: "rgba(59,130,246,0.08)",  label: "TREND",    desc: "Тренд" },
  VOLATILE: { color: "#FF3B5C", bg: "rgba(255,59,92,0.08)",   label: "VOLATILE", desc: "Хаос" },
};

interface Props {
  regime: string;
  confidence: number;
  description?: string;
  compact?: boolean;
}

export default function RegimeBadge({ regime, confidence, description, compact }: Props) {
  const meta = REGIME_META[regime] || REGIME_META.RANGE;

  if (compact) {
    return (
      <span
        style={{
          fontSize: 10,
          fontWeight: 600,
          color: meta.color,
          background: meta.bg,
          padding: "2px 6px",
          borderRadius: 3,
          letterSpacing: 1,
          fontFamily: "JetBrains Mono, monospace",
        }}
      >
        {meta.label}
      </span>
    );
  }

  return (
    <div
      style={{
        background: meta.bg,
        border: `1px solid ${meta.color}22`,
        borderRadius: 6,
        padding: "8px 12px",
        display: "flex",
        flexDirection: "column",
        gap: 4,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span
          style={{
            fontSize: 11,
            fontWeight: 700,
            color: meta.color,
            letterSpacing: 2,
            fontFamily: "JetBrains Mono, monospace",
          }}
        >
          {meta.label}
        </span>
        <span style={{ fontSize: 10, color: meta.color, fontFamily: "monospace" }}>
          {(confidence * 100).toFixed(0)}%
        </span>
      </div>
      {description && (
        <span style={{ fontSize: 10, color: "#666", lineHeight: 1.5 }}>
          {description}
        </span>
      )}
      {/* Confidence bar */}
      <div style={{ height: 2, background: "#1a1a1a", borderRadius: 1, marginTop: 2 }}>
        <div
          style={{
            height: "100%",
            width: `${confidence * 100}%`,
            background: meta.color,
            borderRadius: 1,
            transition: "width 0.5s ease",
          }}
        />
      </div>
    </div>
  );
}
