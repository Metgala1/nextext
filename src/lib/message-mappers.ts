import type { Message, MessageStatus, MessageReaction } from "@/data/messages";
import type { MessageHistoryItem } from "@/lib/messages-api";

export function mapApiMessageToUI(
  apiMessage: MessageHistoryItem,
  currentUserId: string,
): Message {
  const senderId = apiMessage.sender_id ?? "";

  const isMine = senderId === currentUserId;

  const reply = apiMessage.reply_to_message;

  const messageStatus: MessageStatus = apiMessage.read_at
    ? "read"
    : apiMessage.delivered_at
      ? "delivered"
      : "sent";

  return {
    id: apiMessage.id,
    text: apiMessage.content ?? "",
    sender: isMine ? "me" : "them",
    senderId,
    timestamp: new Date(apiMessage.created_at).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    }),

    // Convert backend reaction fields to the frontend format.
    reactions: (apiMessage.reactions ?? []).map(
      (reaction): MessageReaction => ({
        emoji: reaction.emoji,
        userId: reaction.user_id,
      }),
    ),

    ...(apiMessage.is_forwarded ? { isForwarded: true } : {}),

    ...(reply
      ? {
          replyTo: reply.id,
          replyToText: reply.deleted_at ? "" : (reply.content ?? ""),
          ...(reply.sender_id ? { replyToSenderId: reply.sender_id } : {}),
          replyToSender: reply.sender_id === currentUserId ? "me" : "them",
        }
      : {}),

    ...(apiMessage.updated_at !== apiMessage.created_at
      ? { editedAt: apiMessage.updated_at }
      : {}),

    ...(isMine ? { status: messageStatus } : {}),
  };
}
