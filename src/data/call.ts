export type CallType = "audio" | "video";

export type CallDirection = "incoming" | "outgoing";

export type IceServer = {
  urls: string | string[];
  username?: string;
  credential?: string;
};

export type CallStatus =
  | "ringing"
  | "ongoing"
  | "ended"
  | "missed"
  | "rejected"
  | "cancelled";

// Exact shape returned by the FastAPI CallResponse schema.
export type CallApiRecord = {
  id: string;
  conversation_id: string;
  initiator_id: string | null;
  call_type: CallType;
  status: CallStatus;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
};

// UI model: backend data enriched with the other participant's details.
export type CallRecord = {
  id: string;
  conversationId: string;
  participantId: string;
  participantName: string;
  participantInitials: string;
  type: CallType;
  direction: CallDirection;
  status: CallStatus;
  createdAt: string;
  startedAt: string | null;
  endedAt: string | null;
  duration?: number;
};
