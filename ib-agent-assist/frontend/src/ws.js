const WS_URL = import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws";

export function createWs(onMessage, onStateChange) {
  const ws = new WebSocket(WS_URL);

  ws.onopen = () => onStateChange?.("open");
  ws.onclose = () => onStateChange?.("closed");
  ws.onerror = () => onStateChange?.("error");
  ws.onmessage = (event) => {
    try {
      const payload = JSON.parse(event.data);
      onMessage?.(payload);
    } catch {
      onMessage?.({ type: "error", message: "Failed to parse server message" });
    }
  };

  return {
    send: (payload) => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(payload));
      }
    },
    close: () => ws.close(),
  };
}