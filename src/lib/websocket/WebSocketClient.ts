import type {
  ConnectionState,
  WebSocketEvent,
  WebSocketCommand,
} from "./events";

type StateListener = (state: ConnectionState) => void;
type EventListener = (event: WebSocketEvent) => void;

export class WebSocketClient {
  private connectionState: ConnectionState = "disconnected";

  private stateListeners = new Set<StateListener>();
  private socket: WebSocket | null = null;
  private url: string;
  private manuallyDisconnected = false;
  private eventListeners = new Set<EventListener>();
  private reconnectAttempts = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private readonly maxReconnectDelay = 30_000;
  private activeRooms = new Set<string>();

  constructor(url: string) {
    this.url = url;
  }

  getState(): ConnectionState {
    return this.connectionState;
  }

  onStateChange(listener: StateListener): () => void {
    this.stateListeners.add(listener);

    // Return a cleanup function to unsubscribe.
    return () => {
      this.stateListeners.delete(listener);
    };
  }

  private setConnectionState(state: ConnectionState): void {
    this.connectionState = state;

    for (const listener of this.stateListeners) {
      listener(state);
    }
  }

  connect(): void {
    this.manuallyDisconnected = false;
    // Don't create another socket if one is already connecting or open.
    if (
      this.socket &&
      (this.socket.readyState === WebSocket.CONNECTING ||
        this.socket.readyState === WebSocket.OPEN)
    ) {
      return;
    }

    this.setConnectionState("connecting");

    const socket = new WebSocket(this.url);
    this.socket = socket;


    socket.addEventListener("open", () => {
      if (this.socket !== socket) {
        return;
      }
      this.reconnectAttempts = 0;
      this.setConnectionState("connected");

      this.restoreRoom()
    });


    socket.addEventListener("message", (messageEvent) => {
      // Ignore messages from an obsolete socket.
      if (this.socket !== socket) {
        return;
      }

      if (typeof messageEvent.data !== "string") {
        return;
      }

      try {
        const event = JSON.parse(messageEvent.data) as WebSocketEvent;

        this.publishEvent(event);
      } catch {
        console.error("Received an invalid WebSocket message.");
      }
    });

    socket.addEventListener("close", (event) => {
      if (this.socket !== socket) {
        return;
      }

      this.socket = null;

      if (this.manuallyDisconnected) {
        this.setConnectionState("disconnected");
        return;
      }

      // Our backend uses 1008 for invalid sessions or rejected connections.
      if (event.code === 1008) {
        this.setConnectionState("disconnected");
        return;
      }

      this.scheduleReconnect();
    });

    socket.addEventListener("error", () => {
      // The close event will handle the final state.
      console.error("NexText WebSocket connection error.");
    });
  }

  disconnect(): void {
    this.manuallyDisconnected = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }

    const socket = this.socket;

    if (!socket) {
      this.setConnectionState("disconnected");
      return;
    }

    this.socket = null;
    socket.close(1000, "Client disconnected");

    this.setConnectionState("disconnected");
  }

  onEvent(listener: EventListener): () => void {
    this.eventListeners.add(listener);

    return () => {
      this.eventListeners.delete(listener);
    };
  }

  private publishEvent(event: WebSocketEvent): void {
    for (const listener of this.eventListeners) {
      listener(event);
    }
  }

  send(command: WebSocketCommand): boolean {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      return false;
    }

    this.socket.send(JSON.stringify(command));

    return true;
  }

  private scheduleReconnect(): void {
    if (this.manuallyDisconnected || this.reconnectTimer) {
      return;
    }

    this.reconnectAttempts += 1;

    const baseDelay = Math.min(
      1000 * 2 ** (this.reconnectAttempts - 1),
      this.maxReconnectDelay,
    );

    // Add randomness between 80% and 120% of the base delay.
    const jitter = 0.8 + Math.random() * 0.4;

    const delay = Math.round(baseDelay * jitter);

    this.setConnectionState("reconnecting");

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, delay);
  }

  joinRoom(conversationId: string): boolean {
    this.activeRooms.add(conversationId);

    return this.send({
        event: "conversation.join",
        conversation_id: conversationId
    })

  }

  leaveRoom(conversationId: string) {
    this.activeRooms.delete(conversationId)

    return this.send({
        event: "conversation.leave",
        conversation_id: conversationId
    })
  }

  restoreRoom():void {
    for(const conversationId of this.activeRooms) {
        this.send({
            event: "conversation.join",
            conversation_id: conversationId
        })
    }
  }
}
