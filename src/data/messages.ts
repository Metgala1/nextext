import { CURRENT_USER_ID } from "./users";
export type MessageStatus =
  | "sent"
  | "delivered"
  | "read";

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

export function getSampleMessages(
  conversationId: string,
  contactName: string,
): Message[] {
  const messageTexts = [
    `Hey ${contactName}, how's everything going?`,
    "Things are going well. I've been making progress on the project.",
    "That's good to hear! What have you been working on?",
    "I'm improving the messaging interface one component at a time.",
    "Nice approach. Have you tested it on different screen sizes?",
    "Yes, I'm checking the layout and independent scrolling.",
    "Great! We should also make sure long messages wrap correctly.",
    "Agreed. I'll test that before moving on to the composer.",
    "Sounds like a plan. Keep me updated!",
    "Will do. Thanks for checking in.",
  ];

  return Array.from({ length: 40 }, (_, index): Message => {
    const sender = index % 3 === 0 ? "them" : "me";

    return {
      id: `${conversationId}-message-${index + 1}`,
      text: messageTexts[index % messageTexts.length],
      sender,
      senderId:
        sender === "me"
          ? CURRENT_USER_ID
          : `${conversationId}-contact`,
      timestamp: `10:${String(index % 60).padStart(2, "0")}`,
      status: sender === "me" ? "read" : undefined,
    };
  });
}