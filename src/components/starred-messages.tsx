
"use client";

import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, RefreshCw, Star } from "lucide-react";

import type { Message } from "@/data/messages";
import type { Conversation } from "@/data/conversation";
import type { StarredMessageResponse } from "@/lib/messages-api";
import { getStarredMessages } from "@/lib/messages-api";
import { mapApiMessageToUI } from "@/lib/message-mappers";

type StarredMessage = Message & {
  conversationId: string;
  conversationName: string;
};

type StarredMessagesProps = {
  conversations: Conversation[];
  currentUserId: string;
  onBack: () => void;
  onSelectMessage: (conversationId: string, messageId: string) => void;
  onStarredMessagesLoaded: (messages: StarredMessageResponse[]) => void;
};

export default function StarredMessages({
  conversations,
  currentUserId,
  onBack,
  onSelectMessage,
  onStarredMessagesLoaded,
}: StarredMessagesProps) {
  const [starredMessages, setStarredMessages] = useState<StarredMessage[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMessages = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await getStarredMessages();

      onStarredMessagesLoaded(response);

      const mappedMessages = response.flatMap((item) => {
        const conversation = conversations.find(
          (conversation) =>
            conversation.id === item.message.conversation_id,
        );

        if (!conversation) return [];

        const message = mapApiMessageToUI(
          item.message,
          currentUserId,
        );

        return [
          {
            ...message,
            starredBy: [currentUserId],
            conversationId: conversation.id,
            conversationName: conversation.name,
          },
        ];
      });

      setStarredMessages(mappedMessages);
    } catch (error) {
      console.error("Failed to load starred messages:", error);

      setError(
        error instanceof Error
          ? error.message
          : "Could not load starred messages.",
      );
    } finally {
      setIsLoading(false);
    }
  }, [conversations, currentUserId, onStarredMessagesLoaded]);

  useEffect(() => {
    void loadMessages();
  }, [loadMessages]);

  return (
    <section className="flex h-full min-h-0 flex-col bg-background">
      <header className="flex items-center gap-3 border-b border-border px-5 py-4">
        <button
          type="button"
          onClick={onBack}
          aria-label="Back"
          className="flex size-9 items-center justify-center rounded-md text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <ArrowLeft size={19} />
        </button>

        <div>
          <h2 className="text-base font-semibold text-foreground">
            Starred messages
          </h2>
          <p className="text-xs text-text-secondary">
            {starredMessages.length} saved{" "}
            {starredMessages.length === 1 ? "message" : "messages"}
          </p>
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        {isLoading ? (
          <div className="flex h-full items-center justify-center text-sm text-text-secondary">
            Loading starred messages...
          </div>
        ) : error ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <p className="text-sm text-text-secondary">{error}</p>

            <button
              type="button"
              onClick={() => void loadMessages()}
              className="mt-4 flex items-center gap-2 text-sm font-medium text-foreground hover:text-text-secondary"
            >
              <RefreshCw size={15} />
              Try again
            </button>
          </div>
        ) : starredMessages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-full bg-surface-elevated text-amber-400">
              <Star size={25} />
            </div>

            <h3 className="font-semibold text-foreground">
              No starred messages yet
            </h3>

            <p className="mt-2 max-w-xs text-sm text-text-secondary">
              Star important messages to keep them here for easy access.
            </p>
          </div>
        ) : (
          <div className="mx-auto flex max-w-2xl flex-col gap-2">
            {starredMessages.map((message) => (
              <button
                key={`${message.conversationId}-${message.id}`}
                type="button"
                onClick={() =>
                  onSelectMessage(message.conversationId, message.id)
                }
                className="w-full rounded-default border border-border bg-surface p-4 text-left transition-colors hover:bg-surface-elevated"
              >
                <div className="mb-2 flex items-center justify-between gap-3">
                  <span className="truncate text-sm font-semibold text-foreground">
                    {message.conversationName}
                  </span>

                  <Star
                    size={14}
                    className="shrink-0 fill-current text-amber-400"
                  />
                </div>

                <p className="line-clamp-3 text-sm text-text-secondary">
                  {message.text}
                </p>

                <p className="mt-2 text-xs text-text-secondary">
                  {message.sender === "me"
                    ? "You"
                    : message.conversationName}
                  {" · "}
                  {message.timestamp}
                </p>
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
