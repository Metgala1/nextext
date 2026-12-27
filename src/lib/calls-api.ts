import { apiRequest } from "./api-client";
import type {
  CallApiRecord,
  CallHistoryPage,
  CallType,
  GroupCallCreateResponse,
  IceServer,
  LiveKitTokenResponse,
} from "@/data/call";

export type CreateCallInput = {
  conversationId: string;
  callType: CallType;
};

export async function createCall(data: CreateCallInput) {
  return apiRequest<CallApiRecord>("/api/v1/calls", {
    method: "POST",
    body: JSON.stringify({
      conversation_id: data.conversationId,
      call_type: data.callType,
    }),
  });
}

export async function getIceServers() {
  return apiRequest<IceServer[]>("/api/v1/calls/ice-servers");
}

export async function acceptCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/accept`, {
    method: "POST",
  });
}

export async function rejectCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/reject`, {
    method: "POST",
  });
}

export async function cancelCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/cancel`, {
    method: "POST",
  });
}

export async function endCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/end`, {
    method: "POST",
  });
}

export type GetCallHistoryInput = {
  limit?: number;
  offset?: number;
};

export async function getCallHistory({
  limit = 20,
  offset = 0,
}: GetCallHistoryInput = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  return apiRequest<CallHistoryPage>(`/api/v1/calls?${params.toString()}`);
}

// Create a new group call.
export async function createGroupCall(data: CreateCallInput) {
  return apiRequest<GroupCallCreateResponse>("/api/v1/calls/group", {
    method: "POST",
    body: JSON.stringify({
      conversation_id: data.conversationId,
      call_type: data.callType,
    }),
  });
}

// Find an ongoing call in a group conversation.
// Returns null when there is no active call.
export async function getActiveGroupCall(conversationId: string) {
  const params = new URLSearchParams({
    conversation_id: conversationId,
  });

  return apiRequest<CallApiRecord | null>(
    `/api/v1/calls/group/active?${params.toString()}`,
  );
}

// Join an existing group call.
export async function joinGroupCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/join`, {
    method: "POST",
  });
}

// Leave a group call.
export async function leaveGroupCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/leave`, {
    method: "POST",
  });
}

// Decline a group-call invitation.
export async function declineGroupCall(callId: string) {
  return apiRequest<CallApiRecord>(`/api/v1/calls/${callId}/decline`, {
    method: "POST",
  });
}

// Obtain an authorized LiveKit connection token.
export async function getGroupCallLiveKitToken(callId: string) {
  return apiRequest<LiveKitTokenResponse>(
    `/api/v1/calls/${callId}/livekit-token`,
  );
}