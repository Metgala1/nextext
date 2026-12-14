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

export type AddGroupMembersResponse = {
  added_user_ids: string[];
  restored_user_ids: string[];
  skipped_user_ids: string[];
};

export type UpdateGroupConversationInput = {
  title?: string;
  description?: string | null;
};

export type CreateGroupConversationInput = {
  title: string;
  description: string;
  participantIds: string[];
};

export type ConversationListResponse = {
  id: string;
  type: "direct" | "group";
  title: string | null;
  created_by_id: string | null;
  created_at: string;
  updated_at: string;
  description: string | null;
  participants: {
    id: string;
    username: string;
    display_name: string | null;
    role: "admin" | "member";
  }[];
  last_message: {
    id: string;
    sender_id: string | null;
    content: string | null;
    created_at: string;
  } | null;
  unread_count: number;
  is_muted: boolean;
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



export async function createGroupConversationApi(
  data: CreateGroupConversationInput,
) {
  return apiRequest<ConversationListResponse>("/api/v1/conversations/group", {
    method: "POST",
    body: JSON.stringify({
      title: data.title,
      description: data.description.trim() || null,
      participant_ids: data.participantIds,
    }),
  });
}

export async function updateConversationMute(
  conversationId: string,
  isMuted: boolean,
) {
  return apiRequest<{ is_muted: boolean }>(
    `/api/v1/conversations/${conversationId}/mute`,
    {
      method: "PATCH",
      body: JSON.stringify({
        is_muted: isMuted,
      }),
    },
  );
}

export async function clearConversation(conversationId: string) {
  return apiRequest<void>(`/api/v1/conversations/${conversationId}/clear`, {
    method: "POST",
  });
}

export async function leaveGroupConversation(conversationId: string) {
  return apiRequest<void>(`/api/v1/conversations/${conversationId}/leave`, {
    method: "POST",
  });
}


export async function addGroupMembers(
  conversationId: string,
  participantIds: string[],
) {
  return apiRequest<AddGroupMembersResponse>(
    `/api/v1/conversations/${conversationId}/members`,
    {
      method: "POST",
      body: JSON.stringify({
        user_ids: participantIds,
      }),
    },
  );
}

export async function makeAdmin(conversationId: string, userId: string) {
  return apiRequest<void>(
    `/api/v1/conversations/${conversationId}/members/${userId}/admin`,
    {
      method: "POST",
    },
  );
}

export async function removeGroupMember(
  conversationId: string,
  userId: string,
) {
  return apiRequest<void>(
    `/api/v1/conversations/${conversationId}/members/${userId}`,
    {
      method: "DELETE",
    },
  );
}

export async function demoteGroupAdmin(conversationId: string, userId: string) {
  return apiRequest<void>(
    `/api/v1/conversations/${conversationId}/members/${userId}/admin`,
    {
      method: "DELETE",
    },
  );
}

export async function updateGroupConversation(
  conversationId: string,
  data: UpdateGroupConversationInput,
) {
  return apiRequest<ConversationListResponse>(
    `/api/v1/conversations/${conversationId}`,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    },
  );
}
