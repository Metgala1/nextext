
"use client";

import ConversationItem from "@/components/conversation-item";
import { Search, SquarePen } from "lucide-react";
import type { Conversation } from "@/data/conversation";

type ConversationListProps = {
  selectedConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  conversations: Conversation[];
  onNewConversation: () => void;
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
};

export default function ConversationList({
  selectedConversationId,
  onSelectConversation,
  conversations,
  onNewConversation,
  isLoading,
  error,
  onRetry,
}: ConversationListProps) {
  return (
    <section
      aria-label="Conversations"
      className="flex h-screen min-h-0 w-[350px] shrink-0 flex-col overflow-hidden border-r border-border bg-background"
    >
      <header className="border-b border-border p-5">
        <div className="mb-5 flex items-center justify-between gap-3">
          <h2 className="text-xl font-semibold tracking-tight">
            Messages
          </h2>

          <button
            type="button"
            aria-label="New conversation"
            onClick={onNewConversation}
            className="flex size-10 items-center justify-center rounded-default bg-accent text-white transition-opacity hover:opacity-90"
          >
            <SquarePen size={19} aria-hidden="true" />
          </button>
        </div>

        <label className="flex h-11 items-center gap-3 rounded-default border border-border bg-surface px-3 focus-within:border-accent">
          <Search
            size={18}
            className="shrink-0 text-text-secondary"
            aria-hidden="true"
          />

          <input
            type="search"
            placeholder="Search conversations"
            aria-label="Search conversations"
            className="min-w-0 flex-1 bg-transparent text-sm text-foreground outline-none placeholder:text-text-secondary"
          />
        </label>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-2">
        {isLoading ? (
          <p className="px-3 py-8 text-center text-sm text-text-secondary">
            Loading conversations...
          </p>
        ) : error ? (
          <div className="px-3 py-8 text-center">
            <p className="text-sm text-text-secondary">{error}</p>

            <button
              type="button"
              onClick={onRetry}
              className="mt-3 text-sm font-medium text-accent hover:underline"
            >
              Try again
            </button>
          </div>
        ) : conversations.length === 0 ? (
          <p className="px-3 py-8 text-center text-sm text-text-secondary">
            No conversations yet. Start a new conversation to get going.
          </p>
        ) : (
          conversations.map((conversation) => (
            <ConversationItem
              key={conversation.id}
              photoUrl={
                conversation.type === "group"
                  ? conversation.photoUrl
                  : undefined
              }
              name={conversation.name}
              initials={conversation.initials}
              lastMessage={conversation.lastMessage}
              timestamp={conversation.timestamp}
              unread={conversation.unread}
              active={selectedConversationId === conversation.id}
              onClick={() => onSelectConversation(conversation.id)}
              isMuted={
                conversation.type === "group"
                  ? conversation.isMuted
                  : false
              }
            />
          ))
        )}
      </div>
    </section>
  );
}
