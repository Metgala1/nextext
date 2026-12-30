
"use client";

import { useState } from "react";
import ConversationItem from "@/components/conversation-item";
import { Search, SquarePen, X } from "lucide-react";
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
  const [searchQuery, setSearchQuery] = useState("");

  const normalizedQuery = searchQuery.trim().toLowerCase();

  const filteredConversations = conversations.filter((conversation) => {
    if (!normalizedQuery) return true;

    return (
      conversation.name.toLowerCase().includes(normalizedQuery) ||
      conversation.lastMessage.toLowerCase().includes(normalizedQuery)
    );
  });

  return (
    <section
      aria-label="Conversations"
      className="flex h-full min-h-0 w-full shrink-0 flex-col overflow-hidden border-r border-border bg-background lg:w-[350px]"
    >
      <header className="border-b border-border px-4 pb-4 pt-6">
        <div className="mb-5 flex items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold tracking-tight">
              Messages
            </h2>
            <p className="mt-1 text-xs text-text-secondary">
              {conversations.length} conversations
            </p>
          </div>

          <button
            type="button"
            aria-label="New conversation"
            onClick={onNewConversation}
            className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-accent text-white transition-colors hover:bg-accent/85 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <SquarePen size={19} strokeWidth={1.8} aria-hidden="true" />
          </button>
        </div>

        <label className="flex h-11 items-center gap-3 rounded-xl border border-border bg-surface px-3 transition-colors focus-within:border-accent/70 focus-within:ring-1 focus-within:ring-accent/20">
          <Search
            size={17}
            className="shrink-0 text-text-secondary"
            aria-hidden="true"
          />

          <input
            type="search"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search conversations"
            aria-label="Search conversations"
            className="min-w-0 flex-1 bg-transparent text-sm text-foreground outline-none placeholder:text-text-secondary"
          />

          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Clear search"
              className="flex size-6 shrink-0 items-center justify-center rounded-md text-text-secondary transition-colors hover:bg-surface-selected hover:text-foreground"
            >
              <X size={15} aria-hidden="true" />
            </button>
          )}
        </label>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-2 py-3">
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
              className="mt-3 text-sm font-medium text-accent transition-colors hover:text-foreground"
            >
              Try again
            </button>
          </div>
        ) : conversations.length === 0 ? (
          <div className="px-4 py-12 text-center">
            <p className="text-sm font-medium text-foreground">
              No conversations yet
            </p>
            <p className="mt-1 text-xs leading-5 text-text-secondary">
              Start a new conversation to get going.
            </p>
          </div>
        ) : filteredConversations.length === 0 ? (
          <div className="px-4 py-12 text-center">
            <p className="text-sm font-medium text-foreground">
              No results found
            </p>
            <p className="mt-1 text-xs leading-5 text-text-secondary">
              Try searching with a different name or message.
            </p>
          </div>
        ) : (
          <div className="flex flex-col gap-1">
            {filteredConversations.map((conversation) => (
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
                isMuted={conversation.isMuted ?? false}
              />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
