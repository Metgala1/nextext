import type {
  Conversation,
  ConversationParticipant,
} from "@/data/conversation";
import type { ConversationListResponse } from "@/lib/conversations-api";

export type ApiConversation = ConversationListResponse;

function getInitials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join("");
}

export function mapApiConversationToUI(
  data: ApiConversation,
  currentUserId: string,
): Conversation {
  const participants: ConversationParticipant[] = data.participants.map(
    (participant) => {
      const name = participant.display_name?.trim() || participant.username;

      return {
        id: participant.id,
        name,
        initials: getInitials(name),
        role: participant.role,
      };
    },
  );

  const otherParticipant = participants.find(
    (participant) => participant.id !== currentUserId,
  );

  const name =
    data.type === "direct"
      ? (otherParticipant?.name ?? data.title ?? "Unknown contact")
      : data.title?.trim() || "Group conversation";

  const latestMessage = data.last_message;

  const lastMessage = latestMessage
    ? latestMessage.sender_id === currentUserId
      ? `You: ${latestMessage.content ?? "Message"}`
      : (latestMessage.content ?? "Message")
    : "No messages yet";

  const timestamp = latestMessage
    ? new Date(latestMessage.created_at).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      })
    : new Date(data.updated_at).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });

  const base = {
    id: data.id,
    name,
    initials: getInitials(name),
    lastMessage,
    timestamp,
    unread: data.unread_count,
    isOnline: false,
    lastSeen: null,
    participants,
    isMuted: data.is_muted,
  };

  if (data.type === "direct") {
    return {
      ...base,
      type: "direct",
    };
  }

  return {
    ...base,
    type: "group",
    createdBy: data.created_by_id ?? "",
    description: data.description ?? undefined,
  };
}
