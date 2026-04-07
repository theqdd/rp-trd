"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useStore } from "@/lib/store";

const NAV = [
  { href: "/",          icon: "◈", label: "Дашборд" },
  { href: "/signals",   icon: "⚡", label: "Сигналы" },
  { href: "/history",   icon: "∿", label: "История" },
  { href: "/spreads",   icon: "↔", label: "Спреды" },
  { href: "/settings",  icon: "⚙", label: "Настройки" },
];

export default function Sidebar() {
  const path = usePathname();
  const { connected, signals } = useStore();
  const pending = signals.filter((s) => s.status === "pending").length;

  return (
    <nav
      style={{
        width: 56,
        background: "#090909",
        borderRight: "1px solid #1a1a1a",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        paddingTop: 16,
        paddingBottom: 16,
        gap: 4,
        flexShrink: 0,
      }}
    >
      {/* Logo */}
      <div
        style={{
          fontFamily: "JetBrains Mono, monospace",
          fontSize: 11,
          fontWeight: 600,
          color: "#00FF85",
          letterSpacing: 1,
          marginBottom: 20,
          writingMode: "vertical-rl",
          transform: "rotate(180deg)",
        }}
      >
        RP
      </div>

      {/* Nav links */}
      {NAV.map(({ href, icon, label }) => {
        const active = path === href;
        const isSignals = href === "/signals";
        return (
          <Link
            key={href}
            href={href}
            title={label}
            style={{
              width: 36,
              height: 36,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              borderRadius: 6,
              fontSize: 16,
              position: "relative",
              background: active ? "#1a1a1a" : "transparent",
              color: active ? "#00FF85" : "#555",
              transition: "all 0.15s",
              textDecoration: "none",
            }}
            onMouseEnter={(e) => {
              if (!active) (e.currentTarget as HTMLElement).style.color = "#f0f0f0";
            }}
            onMouseLeave={(e) => {
              if (!active) (e.currentTarget as HTMLElement).style.color = "#555";
            }}
          >
            {icon}
            {isSignals && pending > 0 && (
              <span
                style={{
                  position: "absolute",
                  top: 4,
                  right: 4,
                  width: 7,
                  height: 7,
                  borderRadius: "50%",
                  background: "#00FF85",
                }}
                className="blink"
              />
            )}
          </Link>
        );
      })}

      {/* Spacer */}
      <div style={{ flex: 1 }} />

      {/* Connection indicator */}
      <div
        title={connected ? "Подключено" : "Отключено"}
        style={{
          width: 6,
          height: 6,
          borderRadius: "50%",
          background: connected ? "#00FF85" : "#FF3B5C",
          marginBottom: 4,
        }}
        className={connected ? "blink" : ""}
      />
    </nav>
  );
}
