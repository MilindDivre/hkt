import { ReconnectSocket } from "./reconnect";

const wsBase = (import.meta.env.VITE_WS_BASE as string | undefined) ?? "ws://localhost:8000";

export class CopilotClient {
  private socket: ReconnectSocket;

  constructor(callId: string, onEvent: (event: any) => void) {
    this.socket = new ReconnectSocket(`${wsBase}/ws/copilot/${callId}`, onEvent);
  }

  connect() {
    this.socket.connect();
  }

  send(event: object) {
    this.socket.send(event);
  }

  close() {
    this.socket.close();
  }
}
