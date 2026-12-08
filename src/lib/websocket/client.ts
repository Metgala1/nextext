import { WebSocketClient } from "./WebSocketClient";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const WEBSOCKET_BASE_URL = API_BASE_URL.replace(/^http/, "ws");

export const websocketClient = new WebSocketClient(
  `${WEBSOCKET_BASE_URL}/api/v1/ws`,
);
