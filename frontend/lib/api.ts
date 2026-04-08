const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const WS  = API.replace(/^http/, "ws");

export const endpoints = {
  summary:        `${API}/api/portfolio/summary`,
  balances:       `${API}/api/portfolio/balances`,
  positions:      `${API}/api/portfolio/positions`,
  tickers:        `${API}/api/market/tickers`,
  spreads:        `${API}/api/market/spreads`,
  spreadAlerts:   `${API}/api/market/spreads/alerts`,
  regime:         (s: string) => `${API}/api/market/regime/${s}`,
  candles:        (ex: string, s: string, iv: string) => `${API}/api/market/candles/${ex}/${s}/${iv}`,
  trades:         `${API}/api/trades/`,
  tradeStats:     `${API}/api/trades/stats/daily`,
  tradeOverview:  `${API}/api/trades/stats/overview`,
  agentLogs:      `${API}/api/trades/agent-logs`,
  signals:        `${API}/api/trades/signals`,
  emergencyStop:  `${API}/api/control/stop`,
  resume:         `${API}/api/control/resume`,
  ws:             `${WS}/ws`,
};

export async function apiFetch<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}

export async function apiPost<T>(url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}
