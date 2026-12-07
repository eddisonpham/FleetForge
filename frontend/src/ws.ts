export type MessageHandler = (message: Record<string, unknown>) => void;

export class SessionSocket {
  private socket: WebSocket | null = null;
  private readonly onMessage: MessageHandler;
  private readonly onStatus: (state: "online" | "offline") => void;
  private queue: Record<string, unknown>[] = [];

  constructor(onMessage: MessageHandler, onStatus: (state: "online" | "offline") => void) {
    this.onMessage = onMessage;
    this.onStatus = onStatus;
  }

  connect(sessionId: string): Promise<void> {
    return new Promise((resolve, reject) => {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const socket = new WebSocket(`${scheme}://${window.location.host}/ws/sessions/${sessionId}`);
      this.socket = socket;
      socket.onopen = () => {
        this.onStatus("online");
        for (const message of this.queue) {
          socket.send(JSON.stringify(message));
        }
        this.queue = [];
        resolve();
      };
      socket.onerror = () => reject(new Error("websocket error"));
      socket.onclose = () => this.onStatus("offline");
      socket.onmessage = (event: MessageEvent<string>) => {
        try {
          this.onMessage(JSON.parse(event.data) as Record<string, unknown>);
        } catch (error) {
          console.error("bad message", error);
        }
      };
    });
  }

  send(message: Record<string, unknown>): void {
    if (this.socket && this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(message));
    } else {
      this.queue.push(message);
    }
  }

  close(): void {
    this.socket?.close();
    this.socket = null;
  }
}
