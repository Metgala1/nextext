import { apiRequest } from "./api-client";

export type MessageResponse = {
  id: string;
  conversation_id: string;
  sender_id: string | null;
  content: string | null;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
};

export type MessageHistoryItem = {
  id: string;
  conversation_id: string;
  sender_id: string | null;
  content: string | null;
  is_forwarded: boolean;
  reply_to_message_id: string | null;
  reply_to_message: {
    id: string;
    sender_id: string;
    content: string | null;
    deleted_at: string | null;
  } | null;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
  delivered_at: string | null;
  read_at: string | null;
};

export type MessageHistoryResponse = {
  messages: MessageHistoryItem[];
  next_cursor: string | null;
  has_more: boolean;
};

export async function sendMessage(
  conversationId: string,
  content: string,
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(
    `/api/v1/conversations/${conversationId}/messages`,
    {
      method: "POST",
      body: JSON.stringify({ content }),
    },
  );
}

export async function getConversationMessages(
  conversationId: string,
  limit: 50,
  cursor?: string | null,
): Promise<MessageHistoryResponse> {
  const params = new URLSearchParams({
    limit: String(limit),
  });

  if (cursor) {
    params.set("cursor", cursor);
  }

  return apiRequest<MessageHistoryResponse>(
    `/api/v1/conversations/${conversationId}/messages?${params.toString()}`,
  );
}

export async function editMessage(
  conversationId: string,
  messageId: string,
  content: string,
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(
    `/api/v1/conversations/${conversationId}/messages/${messageId}`,
    {
      method: "PATCH",
      body: JSON.stringify({ content }),
    },
  );
}

export async function deleteMessage(
  conversationId: string,
  messageId: string,
): Promise<void> {
  return apiRequest<void>(
    `/api/v1/conversations/${conversationId}/messages/${messageId}`,
    {
      method: "DELETE",
    },
  );
}