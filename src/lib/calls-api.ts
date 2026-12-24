import { apiRequest } from "./api-client";
import type {
  CallApiRecord,
  CallHistoryPage,
  CallType,
  IceServer,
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