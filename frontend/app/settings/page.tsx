"use client";
import { useState } from "react";
import { endpoints, apiPost } from "@/lib/api";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div style={{ background: "#111", border: "1px solid #1a1a1a", borderRadius: 8, overflow: "hidden" }}>
      <div style={{ padding: "10px 16px", borderBottom: "1px solid #1a1a1a" }}>
        <span style={{ fontSize: 10, color: "#555", letterSpacing: 2, textTransform: "uppercase" }}>{title}</span>
      </div>
      <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12 }}>
        {children}
      </div>
    </div>
  );
}

function Field({ label, value, type = "text", onChange, hint }: { label: string; value: string; type?: string; onChange: (v: string) => void; hint?: string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      <label style={{ fontSize: 10, color: "#555", letterSpacing: 0.5 }}>{label}</label>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        style={{
          background: "#0d0d0d",
          border: "1px solid #1a1a1a",
          borderRadius: 4,
          padding: "8px 10px",
          color: "#f0f0f0",
          fontSize: 12,
          fontFamily: "JetBrains Mono, monospace",
          outline: "none",
          width: "100%",
        }}
        onFocus={(e) => { e.target.style.borderColor = "#2a2a2a"; }}
        onBlur={(e) => { e.target.style.borderColor = "#1a1a1a"; }}
      />
      {hint && <span style={{ fontSize: 10, color: "#333" }}>{hint}</span>}
    </div>
  );
}

function Slider({ label, value, min, max, step, onChange, suffix = "" }: any) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <label style={{ fontSize: 10, color: "#555" }}>{label}</label>
        <span style={{ fontSize: 11, fontFamily: "monospace", color: "#888" }}>{value}{suffix}</span>
      </div>
      <input
        type="range"
        min={min} max={max} step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        style={{ accentColor: "#00FF85", width: "100%" }}
      />
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, color: "#333" }}>
        <span>{min}{suffix}</span><span>{max}{suffix}</span>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const [bybitKey, setBybitKey] = useState("");
  const [bybitSecret, setBybitSecret] = useState("");
  const [mexcKey, setMexcKey] = useState("");
  const [mexcSecret, setMexcSecret] = useState("");
  const [tgToken, setTgToken] = useState("");
  const [tgChatId, setTgChatId] = useState("");
  const [leverage, setLeverage] = useState(40);
  const [maxPos, setMaxPos] = useState(80);
  const [maxPosPct, setMaxPosPct] = useState(25);
  const [dailyTarget, setDailyTarget] = useState(12);
  const [maxLoss, setMaxLoss] = useState(5);
  const [spreadAlert, setSpreadAlert] = useState(0.15);
  const [agentCycle, setAgentCycle] = useState(30);
  const [saved, setSaved] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [stopResult, setStopResult] = useState<string | null>(null);

  const handleSave = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const handleEmergencyStop = async () => {
    if (!confirm("Закрыть ВСЕ позиции и остановить агента?")) return;
    setStopping(true);
    try {
      const r = await apiPost<any>(endpoints.emergencyStop);
      setStopResult(`Закрыто позиций: ${r.closed_positions}`);
    } catch (e: any) {
      setStopResult(`Ошибка: ${e.message}`);
    } finally {
      setStopping(false);
    }
  };

  return (
    <div style={{ height: "100vh", overflowY: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 14 }}>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <Section title="Bybit API (автоматическая торговля)">
            <Field label="API Key" value={bybitKey} onChange={setBybitKey} type="password" />
            <Field label="API Secret" value={bybitSecret} onChange={setBybitSecret} type="password" />
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <div style={{ width: 8, height: 8, borderRadius: "50%", background: "#00FF85" }} className="blink" />
              <span style={{ fontSize: 10, color: "#444" }}>Авто-открытие позиций на Bybit</span>
            </div>
          </Section>

          <Section title="MEXC API (сигнальный)">
            <Field label="API Key" value={mexcKey} onChange={setMexcKey} type="password" />
            <Field label="API Secret" value={mexcSecret} onChange={setMexcSecret} type="password" />
            <span style={{ fontSize: 10, color: "#444" }}>Только мониторинг. Открытие вручную по сигналу.</span>
          </Section>

          <Section title="Telegram (уведомления)">
            <Field label="Bot Token" value={tgToken} onChange={setTgToken} type="password" hint="Получить у @BotFather" />
            <Field label="Chat ID" value={tgChatId} onChange={setTgChatId} hint="Ваш Telegram user ID" />
          </Section>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <Section title="Параметры торговли">
            <Slider label="Плечо" value={leverage} min={10} max={50} step={5} onChange={setLeverage} suffix="x" />
            <Slider label="Макс. позиция" value={maxPos} min={10} max={80} step={5} onChange={setMaxPos} suffix=" USDT" />
            <Slider label="Макс. позиция % баланса" value={maxPosPct} min={10} max={50} step={5} onChange={setMaxPosPct} suffix="%" />
          </Section>

          <Section title="Риск-менеджмент">
            <Slider label="Дневная цель" value={dailyTarget} min={5} max={20} step={1} onChange={setDailyTarget} suffix="%" />
            <Slider label="Дневной стоп-лосс" value={maxLoss} min={2} max={15} step={1} onChange={setMaxLoss} suffix="%" />
            <Slider label="Алерт спреда" value={spreadAlert} min={0.05} max={0.5} step={0.05} onChange={setSpreadAlert} suffix="%" />
            <Slider label="Цикл агента" value={agentCycle} min={15} max={120} step={15} onChange={setAgentCycle} suffix="s" />
          </Section>

          {/* Emergency stop */}
          <div style={{
            background: "rgba(255,59,92,0.05)",
            border: "1px solid rgba(255,59,92,0.2)",
            borderRadius: 8, padding: 16,
            display: "flex", flexDirection: "column", gap: 10,
          }}>
            <span style={{ fontSize: 10, color: "#FF3B5C", letterSpacing: 2 }}>АВАРИЙНЫЙ СТОП</span>
            <span style={{ fontSize: 11, color: "#555", lineHeight: 1.6 }}>
              Закрыть все открытые позиции на всех биржах и остановить агента.
            </span>
            <button
              onClick={handleEmergencyStop}
              disabled={stopping}
              style={{
                padding: "10px 0", borderRadius: 6, background: "transparent",
                border: "1px solid #FF3B5C", color: stopping ? "#555" : "#FF3B5C",
                fontSize: 12, fontWeight: 600, cursor: stopping ? "not-allowed" : "pointer", letterSpacing: 0.5,
              }}
            >
              {stopping ? "Останавливаем..." : "⛔ ЗАКРЫТЬ ВСЁ И ОСТАНОВИТЬ"}
            </button>
            {stopResult && (
              <span style={{ fontSize: 11, color: "#555" }}>{stopResult}</span>
            )}
          </div>
        </div>
      </div>

      {/* Save */}
      <button
        onClick={handleSave}
        style={{
          padding: "12px 0", borderRadius: 6, marginTop: 4,
          background: saved ? "#00FF85" : "#1a1a1a",
          border: `1px solid ${saved ? "#00FF85" : "#2a2a2a"}`,
          color: saved ? "#000" : "#f0f0f0",
          fontSize: 12, fontWeight: 600, cursor: "pointer",
          transition: "all 0.2s",
          letterSpacing: 0.5,
        }}
      >
        {saved ? "✓ Сохранено" : "Сохранить настройки"}
      </button>
    </div>
  );
}
