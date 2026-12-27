import type { StatusUpdate } from "@/data/status";
import type { StatusApiResponse } from "./statuses-api";

export type StatusAuthor = {
  id: string;
  name: string;
  initials: string;
};

export function mapStatusToUI(
  status: StatusApiResponse,
  author: StatusAuthor,
): StatusUpdate {
  return {
    id: status.id,
    authorId: status.user_id,
    authorName: author.name,
    authorInitials: author.initials,

    type: status.media_type,
    content: status.content ?? "",
    ...(status.download_url ? { mediaUrl: status.download_url } : {}),

    createdAt: status.created_at,
    expiresAt: status.expires_at,
    viewedBy: [],
  };
}
