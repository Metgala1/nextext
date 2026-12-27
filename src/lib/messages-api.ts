import { apiRequest } from "./api-client";

// A reply preview embedded inside a message response.
export type MessageReplyPreview = {
  id: string;
  sender_id: string | null;
  content: string | null;
  deleted_at: string | null;
};

// Reaction summary included in message history.
export type MessageReactionSummary = {
  user_id: string;
  emoji: string;
};

// Full reaction record returned by the reaction endpoint.
export type MessageReactionResponse = {
  id: string;
  message_id: string;
  user_id: string;
  emoji: string;
  created_at: string;
  updated_at: string;
};

export type MessageStatusReplyPreview = {
  status_id: string;
  author_id: string;
  author_name: string;
  media_type: "text" | "image" | "video";
  content: string | null;
  download_url: string | null;
};

// Complete message structure returned by the backend.
export type MessageResponse = {
  id: string;
  conversation_id: string;
  sender_id: string | null;
  content: string | null;
  is_forwarded: boolean;
  reply_to_message_id: string | null;
  reply_to_message: MessageReplyPreview | null;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  deleted_at: string | null;
  delivered_at: string | null;
  read_at: string | null;
  reactions: MessageReactionSummary[];
  attachments: MessageAttachmentResponse[];
  status_reply: MessageStatusReplyPreview | null;
};

// A forwarded message response has a smaller response structure.
export type ForwardMessageResponse = MessageResponse;

// Message history uses the same complete message structure.
export type MessageHistoryItem = MessageResponse;

export type MessageHistoryResponse = {
  messages: MessageHistoryItem[];
  next_cursor: string | null;
  has_more: boolean;
};

// A starred message contains the original message and its star timestamp.
export type StarredMessageResponse = {
  starred_at: string;
  message: MessageResponse;
};

// The scope in which a message is pinned.
export type PinScope = "personal" | "group";

// A pinned message contains its scope, timestamp, and original message.
export type PinnedMessageResponse = {
  scope: PinScope;
  pinned_at: string;
  message: MessageResponse;
};


export type AttachmentStatus = "pending" | "ready" | "failed";

export type AttachmentMediaType = "image" | "video" | "audio" | "document";

export type AttachmentResponse = {
  id: string;
  file_name: string;
  mime_type: string;
  media_type: AttachmentMediaType;
  size_bytes: number;
  width: number | null;
  height: number | null;
  duration_seconds: number | null;
  status: AttachmentStatus;
  created_at: string;
  uploaded_at: string | null;
  download_url: string | null;
};

export type MessageAttachmentResponse = {
  id: string;
  message_id: string;
  attachment_id: string;
  position: number;
  attachment: AttachmentResponse;
  created_at: string;
};



export async function sendMessage(
  conversationId: string,
  content: string,
  replyToMessageId?: string,
  attachmentIds: string[] = [],
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(
    `/api/v1/conversations/${conversationId}/messages`,
    {
      method: "POST",
      body: JSON.stringify({
        content: content.trim() || null,
        attachment_ids: attachmentIds,
        ...(replyToMessageId ? { reply_to_message_id: replyToMessageId } : {}),
      }),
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

export async function forwardMessage(
  sourceConversationId: string,
  messageId: string,
  destinationUserId: string,
): Promise<ForwardMessageResponse> {
  return apiRequest<ForwardMessageResponse>(
    `/api/v1/conversations/${sourceConversationId}/messages/${messageId}/forward`,
    {
      method: "POST",
      body: JSON.stringify({
        destination_user_id: destinationUserId,
      }),
    },
  );
}

export async function toggleMessageReaction(
  conversationId: string,
  messageId: string,
  emoji: string,
): Promise<MessageReactionResponse[]> {
  return apiRequest<MessageReactionResponse[]>(
    `/api/v1/conversations/${conversationId}/messages/${messageId}/reaction`,
    {
      method: "PUT",
      body: JSON.stringify({ emoji }),
    },
  );
}

export async function starMessage(
  conversationId: string,
  messageId: string,
): Promise<StarredMessageResponse> {
  return apiRequest<StarredMessageResponse>(
    `/api/v1/conversations/${conversationId}/messages/${messageId}/star`,
    {
      method: "POST",
    },
  );
}

export async function unstarMessage(
  conversationId: string,
  messageId: string,
): Promise<void> {
  return apiRequest<void>(
    `/api/v1/conversations/${conversationId}/messages/${messageId}/star`,
    {
      method: "DELETE",
    },
  );
}

export async function getStarredMessages(): Promise<StarredMessageResponse[]> {
  return apiRequest<StarredMessageResponse[]>("/api/v1/messages/starred");
}

export async function pinMessage(
  conversationId: string,
  messageId: string,
  scope: PinScope = "personal",
): Promise<PinnedMessageResponse> {
  return apiRequest<PinnedMessageResponse>(
    `/api/v1/conversations/${conversationId}/messages/${messageId}/pin`,
    {
      method: "POST",
      body: JSON.stringify({ scope }),
    },
  );
}

export async function unpinMessage(
  conversationId: string,
  scope: PinScope = "personal",
): Promise<void> {
  return apiRequest<void>(
    `/api/v1/conversations/${conversationId}/pins/${scope}`,
    {
      method: "DELETE",
    },
  );
}

export async function getPinnedMessages(
  conversationId: string,
): Promise<PinnedMessageResponse[]> {
  return apiRequest<PinnedMessageResponse[]>(
    `/api/v1/conversations/${conversationId}/pins`,
  );
}