export type ConversationType = "direct" | "group";

export type GroupRole = "admin" | "member";

export type ConversationParticipant = {
  id: string;
  name: string;
  initials: string;
  role?: GroupRole;
  isOnline?: boolean;
  lastSeen?: string | null;
};

type ConversationBase = {
  id: string;
  name: string;
  initials: string;
  lastMessage: string;
  timestamp: string;
  unread: number;
  isOnline: boolean;
  lastSeen: string | null;
  isMuted?: boolean;
};

export type DirectConversation = ConversationBase & {
  type: "direct";
  participants: ConversationParticipant[];
};

export type GroupConversation = ConversationBase & {
  type: "group";
  participants: ConversationParticipant[];
  createdBy: string;
  description?: string;
  photoUrl?: string;
  isMuted?: boolean;
};

export type Conversation = DirectConversation | GroupConversation;

export function getDirectParticipants(
  conversation: DirectConversation,
): ConversationParticipant[] {
  return conversation.participants;
}

export function createGroupConversation({
  name,
  description,
  participants,
  createdBy,
}: {
  name: string;
  description?: string;
  participants: ConversationParticipant[];
  createdBy: string;
}): GroupConversation {
  return {
    id: crypto.randomUUID(),
    type: "group",
    name,
    initials: name.slice(0, 2).toUpperCase(),
    lastMessage: "Group created",
    timestamp: new Date().toISOString(),
    unread: 0,
    isOnline: false,
    lastSeen: null,
    participants,
    createdBy,
    description,
  };
}


export function mapApiConversationToUI(
  data: {
    id: string;
    type: "direct" | "group";
    title: string | null;
    created_by_id: string;
    created_at: string;
    updated_at: string;
    participants: {
      id: string;
      username: string;
      display_name: string | null;
    }[];
  },
  currentUserId: string,
): Conversation {
  const participants: ConversationParticipant[] = data.participants.map(
    (participant) => {
      const name = participant.display_name?.trim() || participant.username;

      return {
        id: participant.id,
        name,
        initials: name
          .trim()
          .split(/\s+/)
          .slice(0, 2)
          .map((part) => part.charAt(0))
          .join("")
          .toUpperCase(),
      };
    },
  );

  const otherParticipant = participants.find(
    (participant) => participant.id !== currentUserId,
  );

  const name =
    data.type === "direct"
      ? (otherParticipant?.name ?? "Unknown contact")
      : data.title?.trim() || "Unnamed group";

  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0))
    .join("")
    .toUpperCase();

  const base = {
    id: data.id,
    name,
    initials,
    lastMessage: "No messages yet",
    timestamp: new Date(data.updated_at).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    }),
    unread: 0,
    isOnline: false,
    lastSeen: null,
    participants,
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
    createdBy: data.created_by_id,
  };
}
