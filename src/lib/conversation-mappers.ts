import type {
  Conversation,
  ConversationParticipant,
} from "@/data/conversation";

export type ApiConversation = {
  id: string;
  type: "direct" | "group";
  title: string | null;
  created_by_id: string | null;
  created_at: string;
  updated_at: string;
  participants: {
    id: string;
    username: string;
    display_name: string | null;
  }[];
  last_message: {
    id: string;
    sender_id: string | null;
    content: string | null;
    created_at: string;
  } | null;
  unread_count: number;
  is_muted: boolean;
};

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
      };
    },
  );

  const otherParticipant = participants.find(
    (participant) => participant.id !== currentUserId,
  );

  const name =
    data.type === "direct"
      ? (otherParticipant?.name ?? data.title ?? "Unknown contact")
      : (data.title ?? "Group conversation");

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
  };
}
