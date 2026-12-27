import { apiRequest } from "./api-client";
import type { MessageResponse } from "./messages-api";

export type StatusAudienceMode =
  | "contacts"
  | "contacts_except"
  | "only_share_with";

export type StatusApiResponse = {
  id: string;
  user_id: string;
  content: string | null;
  media_type: "text" | "image" | "video";
  mime_type: string | null;
  size_bytes: number | null;
  download_url: string | null;
  audience_mode: StatusAudienceMode;
  created_at: string;
  expires_at: string;
  deleted_at: string | null;
  my_reaction: StatusReactionApiResponse | null;
  reactions: StatusReactionApiResponse[];
};

export type CreateStatusRequest = {
  media_type: "text" | "image" | "video";
  content?: string | null;
  attachment_id?: string | null;
  audience_mode: StatusAudienceMode;
  audience_user_ids: string[];
};

export type StatusViewerResponse = {
  id: string;
  status_id: string;
  viewer_id: string;
  username: string;
  display_name: string | null;
  viewed_at: string;
};

export type StatusReplyRequest = {
  content: string;
};

export type StatusReactionApiResponse = {
  id: string;
  status_id: string;
  user_id: string;
  emoji: string;
  username: string | null;
  display_name: string | null;
  created_at: string;
  updated_at: string;
};

export type StatusReplyPreviewResponse = {
  status_id: string;
  author_id: string;
  author_name: string;
  media_type: "text" | "image" | "video";
  content: string | null;
  download_url: string | null;
};

export function getMyStatuses() {
  return apiRequest<StatusApiResponse[]>("/api/v1/statuses/mine", {
    method: "GET",
  });
}

export function getStatusFeed() {
  return apiRequest<StatusApiResponse[]>("/api/v1/statuses/feed", {
    method: "GET",
  });
}

export function createStatus(request: CreateStatusRequest) {
  return apiRequest<StatusApiResponse>("/api/v1/statuses", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export function recordStatusView(statusId: string) {
  return apiRequest<void>(`/api/v1/statuses/${statusId}/view`, {
    method: "POST",
  });
}

export function getStatusViewers(statusId: string) {
  return apiRequest<StatusViewerResponse[]>(
    `/api/v1/statuses/${statusId}/views`,
    {
      method: "GET",
    },
  );
}

export function deleteStatus(statusId: string) {
  return apiRequest<void>(`/api/v1/statuses/${statusId}`, {
    method: "DELETE",
  });
}

export function replyToStatus(statusId: string, request: StatusReplyRequest) {
  return apiRequest<MessageResponse>(`/api/v1/statuses/${statusId}/replies`, {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export function reactToStatus(statusId: string, emoji: string) {
  return apiRequest<StatusReactionApiResponse>(
    `/api/v1/statuses/${statusId}/reaction`,
    {
      method: "PUT",
      body: JSON.stringify({ emoji }),
    },
  );
}

export function removeStatusReaction(statusId: string) {
  return apiRequest<void>(`/api/v1/statuses/${statusId}/reaction`, {
    method: "DELETE",
  });
}