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

    myReaction: status.my_reaction
      ? {
          userId: status.my_reaction.user_id,
          emoji: status.my_reaction.emoji,
        }
      : null,

    reactions: status.reactions.map((reaction) => ({
      userId: reaction.user_id,
      emoji: reaction.emoji,
    })),
  };
}
