import type {
  Message,
  MessageStatus,
  MessageReaction,
  MessageAttachment,
} from "@/data/messages";
import type { MessageHistoryItem } from "@/lib/messages-api";

export function mapApiMessageToUI(
  apiMessage: MessageHistoryItem,
  currentUserId: string,
): Message {
  const senderId = apiMessage.sender_id ?? "";

  const isMine = senderId === currentUserId;

  const reply = apiMessage.reply_to_message;
  const statusReply = apiMessage.status_reply;

  const messageStatus: MessageStatus = apiMessage.read_at
    ? "read"
    : apiMessage.delivered_at
      ? "delivered"
      : "sent";

  const attachments: MessageAttachment[] = (apiMessage.attachments ?? []).map(
    ({ attachment }): MessageAttachment => ({
      id: attachment.id,
      attachmentId: attachment.id,
      fileName: attachment.file_name,
      mimeType: attachment.mime_type,
      mediaType: attachment.media_type,
      sizeBytes: attachment.size_bytes,
      width: attachment.width,
      height: attachment.height,
      durationSeconds: attachment.duration_seconds,
      status: attachment.status,
      downloadUrl: attachment.download_url ?? null,
    }),
  );

  return {
    id: apiMessage.id,
    text: apiMessage.content ?? "",
    sender: isMine ? "me" : "them",
    senderId,
    timestamp: new Date(apiMessage.created_at).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    }),

    attachments,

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

    ...(statusReply
      ? {
          replyToStatus: statusReply.status_id,
          replyToStatusPreview: {
            authorName: statusReply.author_name,
            type: statusReply.media_type,
            content: statusReply.content ?? "",
            ...(statusReply.download_url
              ? { mediaUrl: statusReply.download_url }
              : {}),
          },
        }
      : {}),

    ...(apiMessage.edited_at ? { editedAt: apiMessage.edited_at } : {}),

    ...(isMine ? { status: messageStatus } : {}),
  };
}
