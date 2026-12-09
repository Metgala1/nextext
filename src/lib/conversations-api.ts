import { apiRequest } from "./api-client";

export type DirectConversationResponse = {
  id: string;
  type: "direct";
  created_at: string;
  participants: {
    id: string;
    username: string;
    display_name: string | null;
  }[];
  is_new: boolean;
};

export type CreateDirectConversationRequest = {
  contact_user_id: string;
};



export type ConversationListResponse = {
  id: string;
  type: "direct" | "group";
  title: string | null;
  created_by_id: string | null;
  created_at: string;
  updated_at: string;
  participants: {
    id: string;
    username: string;
    display_name: string | null;
  }[];
  last_message: {
    id: string;
    sender_id: string | null;
    content: string | null;
    created_at: string;
  } | null;
  unread_count: number;
};

export async function getConversations() {
  return apiRequest<ConversationListResponse[]>("/api/v1/conversations");
}

export async function getConversationDetails(conversationId: string) {
  return apiRequest<ConversationListResponse>(
    `/api/v1/conversations/${conversationId}`,
  );
}

export async function deleteConversation(conversationId: string) {
  return apiRequest<void>(`/api/v1/conversations/${conversationId}`, {
    method: "DELETE",
  });
}


export async function createOrGetDirectConversation(contactUserId: string) {
  return apiRequest<DirectConversationResponse>(
    "/api/v1/conversations/direct",
    {
      method: "POST",
      body: JSON.stringify({
        contact_user_id: contactUserId,
      }),
    },
  );
}
