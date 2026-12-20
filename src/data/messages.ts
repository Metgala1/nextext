import { CURRENT_USER_ID } from "./users";

export type MessageStatus = "sent" | "delivered" | "read";

export type MessageReaction = {
  emoji: string;
  userId: string;
};

export type StatusReplyPreview = {
  authorName: string;
  type: "text" | "image" | "video";
  content: string;
  mediaUrl?: string;
  background?: {
    background: string;
    foreground: string;
  };
};

export type MessageAttachment = {
  id: string;
  attachmentId: string;
  fileName: string;
  mimeType: string;
  mediaType: "image" | "video" | "audio" | "document";
  sizeBytes: number;
  width: number | null;
  height: number | null;
  durationSeconds: number | null;
  status: "pending" | "ready" | "failed";
  downloadUrl: string | null;
};

export type Message = {
  id: string;
  text: string;
  sender: "me" | "them";
  senderId?: string;
  timestamp: string;
  status?: MessageStatus;

  replyTo?: string;
  replyToText?: string;
  replyToStatus?: string;
  replyToSender?: "me" | "them";
  replyToSenderId?: string;
  reactions?: MessageReaction[];
  starredBy?: string[];
  forwardedFrom?: {
    messageId: string;
    conversationId: string;
  };
  editedAt?: string;
  pinnedAt?: string;
  pinnedScope?: "personal" | "group";
  replyToStatusPreview?: StatusReplyPreview;
  isForwarded?: boolean;
  attachments?: MessageAttachment[];
};


