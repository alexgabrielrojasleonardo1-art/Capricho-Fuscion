import { useEffect } from "react";
import { useAuth } from "./AuthContext";

export function RealtimeBridge() {
  const { user } = useAuth();
  useEffect(() => {
    const wsUrl = import.meta.env.VITE_WS_URL || "ws://127.0.0.1:8000/ws/comandas/";
    let socket: WebSocket | undefined;
    let retryTimer: number | undefined;
    let closed = false;
    let attempt = 0;

    const connect = () => {
      if (closed) return;
      const token = sessionStorage.getItem("capricho.access");
      if (!token) return;
      socket = new WebSocket(wsUrl, ["capricho.v1", `bearer.${token}`]);
      socket.onopen = () => {
        attempt = 0;
        window.dispatchEvent(new CustomEvent("capricho:connection", { detail: "online" }));
      };
      socket.onmessage = (message) => {
        try {
          window.dispatchEvent(new CustomEvent("capricho:realtime", { detail: JSON.parse(message.data) as unknown }));
        } catch {
          // Un mensaje inválido se ignora; el estado autoritativo se consulta por REST.
        }
      };
      socket.onclose = () => {
        window.dispatchEvent(new CustomEvent("capricho:connection", { detail: "offline" }));
        if (!closed && sessionStorage.getItem("capricho.access")) {
          attempt += 1;
          retryTimer = window.setTimeout(connect, Math.min(1_000 * 2 ** Math.min(attempt, 5), 30_000));
        }
      };
      socket.onerror = () => socket?.close();
    };

    connect();
    const expired = () => socket?.close();
    window.addEventListener("capricho:auth-expired", expired);
    return () => {
      closed = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      window.removeEventListener("capricho:auth-expired", expired);
      socket?.close();
    };
  }, [user?.id]);
  return null;
}
