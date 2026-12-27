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


export type CallParticipantStatus =
  | "invited"
  | "ringing"
  | "joined"
  | "left"
  | "declined"
  | "missed";

export type CallHistoryApiRecord = {
  id: string;
  conversation_id: string;
  call_type: CallType;
  status: CallStatus;
  direction: CallDirection;
  participant_status: CallParticipantStatus;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  other_participant: {
    id: string;
    username: string;
    display_name: string | null;
  } | null;
};

export type CallHistoryPage = {
  items: CallHistoryApiRecord[];
  total: number;
  limit: number;
  offset: number;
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

export type GroupCallCreateResponse = {
  call: CallApiRecord;
  unavailable_user_ids: string[];
};

export type LiveKitTokenResponse = {
  url: string;
  token: string;
  room_name: string;
};
