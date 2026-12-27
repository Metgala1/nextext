import { apiRequest } from "./api-client";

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