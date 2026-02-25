export class ReconnectSocket {
  private ws: WebSocket | null = null;
  private stopped = false;
  private retry = 0;
  private queue: string[] = [];

  constructor(
    private readonly url: string,
    private readonly onMessage: (data: any) => void,
    private readonly onOpen?: () => void,
  ) {}

  connect() {
    this.stopped = false;
    this.open();
  }

  private open() {
    this.ws = new WebSocket(this.url);

    this.ws.onopen = () => {
      this.retry = 0;
      this.onOpen?.();
      while (this.queue.length > 0 && this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(this.queue.shift()!);
      }
    };

    this.ws.onmessage = (event) => {
      try {
        this.onMessage(JSON.parse(event.data));
      } catch {
        this.onMessage(event.data);
      }
    };

    this.ws.onclose = () => {
      if (this.stopped) return;
      this.retry += 1;
      const wait = Math.min(10000, 400 * 2 ** this.retry);
      window.setTimeout(() => this.open(), wait);
    };
  }

  send(payload: object) {
    const data = JSON.stringify(payload);
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(data);
    } else {
      this.queue.push(data);
    }
  }

  close() {
    this.stopped = true;
    this.ws?.close();
  }
}
