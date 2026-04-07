"use client";
import { useEffect, useRef, useCallback } from "react";
import { endpoints } from "./api";

type Handler = (event: Record<string, unknown>) => void;

export function useWebSocket(handlers: Record<string, Handler>) {
  const wsRef = useRef<WebSocket | null>(null);
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;

  const connect = useCallback(() => {
    if (typeof window === "undefined") return;

    const ws = new WebSocket(endpoints.ws);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log("[WS] connected");
    };

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        const handler = handlersRef.current[data.type];
        if (handler) handler(data);
        // Catch-all handler
        handlersRef.current["*"]?.(data);
      } catch {}
    };

    ws.onclose = () => {
      console.log("[WS] disconnected, retrying in 3s");
      setTimeout(connect, 3000);
    };

    ws.onerror = () => ws.close();

    // Ping every 20s
    const ping = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 20000);

    return () => clearInterval(ping);
  }, []);

  useEffect(() => {
    const cleanup = connect();
    return () => {
      cleanup?.();
      wsRef.current?.close();
    };
  }, [connect]);

  return wsRef;
}
