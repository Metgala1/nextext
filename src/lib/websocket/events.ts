import type { MessageReactionResponse } from "@/lib/messages-api";

export type ConnectionState =
  | "connecting"
  | "connected"
  | "disconnected"
  | "reconnecting";

export type WebSocketEvent =
  | {
      event: "message.created";
      message: unknown;
    }
  | {
      event: "inbox.message.created";
      conversation_id: string;
      message: unknown;
    }
  | {
      event: "message.updated";
      message: unknown;
    }
  | {
      event: "message.deleted";
      conversation_id: string;
      message_id: string;
    }
  | {
      event: "message.delivered";
      message_id: string;
      user_id: string;
      delivered_at: string;
    }
  | {
      event: "message.read";
      message_id: string;
      user_id: string;
      read_at: string;
    }
  | {
      event: "typing.started" | "typing.stopped";
      conversation_id: string;
      user_id: string;
    }
  | {
      event: "presence.online" | "presence.offline";
      user_id: string;
    }
  | {
      event: "presence.snapshot";
      online_users: string[];
    }
  | {
      event: "message.delivered.acknowledged";
      message_id: string;
      delivered_at: string;
    }
  | {
      event: "message.read.acknowledged";
      message_id: string;
      read_at: string;
    }
  | {
      event: "error";
      code: string;
    }
  | {
      event: "message.reaction.updated";
      conversation_id: string;
      message_id: string;
      reactions: MessageReactionResponse[];
    };

export type WebSocketCommand =
  | {
      event: "conversation.join";
      conversation_id: string;
    }
  | {
      event: "conversation.leave";
      conversation_id: string;
    }
  | {
      event: "typing.start" | "typing.stop";
      conversation_id: string;
    }
  | {
      event: "message.delivered" | "message.read";
      message_id: string;
    };
