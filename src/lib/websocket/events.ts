import type { MessageReactionResponse } from "@/lib/messages-api";
import type { CallApiRecord } from "@/data/call";
import type { StatusReactionApiResponse } from "@/lib/statuses-api";

export type ConnectionState =
  | "connecting"
  | "connected"
  | "disconnected"
  | "reconnecting";

export type CallDescription = {
  type: "offer" | "answer";
  sdp: string;
};

export type CallIceCandidate = {
  candidate: string;
  sdpMid?: string | null;
  sdpMLineIndex?: number | null;
  usernameFragment?: string | null;
};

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
    }
  | {
      event: "status.reaction";
      status_id: string;
      reaction: StatusReactionApiResponse;
    }
  | {
      event: "status.reaction.deleted";
      status_id: string;
      user_id: string;
    }
  | {
      event:
        | "call.incoming"
        | "call.accepted"
        | "call.rejected"
        | "call.cancelled"
        | "call.ended"
        | "call.missed";
      call: CallApiRecord;
    }
  | {
      event:
        | "group_call.started"
        | "group_call.participant_joined"
        | "group_call.participant_left"
        | "group_call.ended"
        | "group_call.participant_declined";
      call: CallApiRecord;
    }
  | {
      event: "group_call.invitation_missed";
      call_id: string;
    }
  | {
      event: "call.offer" | "call.answer";
      call_id: string;
      sender_id: string;
      description: CallDescription;
    }
  | {
      event: "call.ice_candidate";
      call_id: string;
      sender_id: string;
      candidate: CallIceCandidate;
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
    }
  | {
      event: "call.offer" | "call.answer";
      call_id: string;
      description: CallDescription;
    }
  | {
      event: "call.ice_candidate";
      call_id: string;
      candidate: CallIceCandidate;
    };
