import { apiRequest } from "./api-client";

export type UserBlockResponse = {
  id: string;
  blocked_user_id: string;
  created_at: string;
};

export type BlockUserRequest = {
  blocked_user_id: string;
};

export async function blockUser(userId: string) {
  return apiRequest<UserBlockResponse>("/api/v1/blocks", {
    method: "POST",
    body: JSON.stringify({
      blocked_user_id: userId,
    }),
  });
}

export async function getBlockedUsers() {
  return apiRequest<UserBlockResponse[]>("/api/v1/blocks");
}

export async function unblockUser(userId: string) {
  return apiRequest<void>(`/api/v1/blocks/${userId}`, {
    method: "DELETE",
  });
}
