import { apiRequest } from "./api-client";

export type MessageResponse = {
    id: string;
    conversation_id: string;
    sender_id: string | null;
    content: string | null;
    created_at: string;
    updated_at: string;
    deleted_at: string | null;
}

export async function sendMessage(
    conversationId: string,
    content: string
): Promise<MessageResponse> {
    return apiRequest<MessageResponse>(
      `/api/v1/conversations/${conversationId}/messages`,
      {
        method: "POST",
        body: JSON.stringify({content})
      }
    );
}
