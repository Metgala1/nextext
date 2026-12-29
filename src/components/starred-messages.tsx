"use client";

import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, FileText, RefreshCw, Star } from "lucide-react";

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

// Field names assumed: check these against the Message type in data/messages.ts
type MediaFields = {
  type?: string;
  mediaUrl?: string;
  fileName?: string;
};

function MessageContent({ message }: { message: StarredMessage }) {
  const { type, mediaUrl, fileName } = message as StarredMessage & MediaFields;
  const caption = message.text && (
    <p className="whitespace-pre-wrap break-words px-1 text-sm">{message.text}</p>
  );

  if (!mediaUrl) return caption;

  return (
    <div className="space-y-2">
      {type === "image" ? (
        <img
          src={mediaUrl}
          alt={message.text || "Photo"}
          className="max-h-72 max-w-full rounded-xl object-cover"
        />
      ) : type === "video" ? (
        <video src={mediaUrl} controls preload="metadata" className="max-h-72 max-w-full rounded-xl" />
      ) : type === "audio" || type === "voice" ? (
        <audio src={mediaUrl} controls preload="metadata" className="w-64 max-w-full" />
      ) : (
        <a
          href={mediaUrl}
          target="_blank"
          rel="noreferrer"
          className="flex items-center gap-3 rounded-xl bg-background/60 p-3 text-sm font-semibold"
        >
          <FileText size={20} aria-hidden="true" className="shrink-0 text-accent" />
          <span className="min-w-0 truncate">{fileName || "Open file"}</span>
        </a>
      )}
      {caption}
    </div>
  );
}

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
          (conversation) => conversation.id === item.message.conversation_id,
        );

        if (!conversation) return [];

        const message = mapApiMessageToUI(item.message, currentUserId);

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
    <section className="flex h-full min-h-0 min-w-0 flex-1 flex-col bg-background">
      <header className="flex shrink-0 items-center gap-4 border-b border-border px-6 py-5">
        <button
          type="button"
          onClick={onBack}
          aria-label="Back"
          className="flex size-11 shrink-0 items-center justify-center rounded-xl border border-border bg-surface text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <ArrowLeft size={19} />
        </button>

        <div>
          <h2 className="text-[22px] font-bold leading-tight text-foreground">
            Starred messages
          </h2>
          <p className="text-[13px] text-text-secondary">
            {starredMessages.length} saved{" "}
            {starredMessages.length === 1 ? "message" : "messages"}
          </p>
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-8">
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
              className="mt-4 flex h-11 items-center gap-2 rounded-xl border border-border bg-surface px-5 text-sm font-semibold text-foreground hover:bg-surface-elevated"
            >
              <RefreshCw size={15} />
              Try again
            </button>
          </div>
        ) : starredMessages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="flex size-[88px] items-center justify-center rounded-full bg-amber-400/15 text-amber-400">
              <Star size={38} />
            </div>

            <h3 className="mt-5 text-xl font-bold text-foreground">
              No starred messages yet
            </h3>

            <p className="mt-2 max-w-xs text-[13px] leading-relaxed text-text-secondary">
              Star important messages to keep them here for easy access.
            </p>
          </div>
        ) : (
          <ul className="space-y-5">
            {starredMessages.map((message) => (
              <li
                key={`${message.conversationId}-${message.id}`}
                className="flex flex-col items-start gap-1.5"
              >
                <p className="px-1 text-[13px] font-semibold text-text-secondary">
                  {message.sender === "me"
                    ? `You in ${message.conversationName}`
                    : message.conversationName}
                </p>

                <div
                  className={`max-w-[85%] rounded-2xl rounded-bl-md p-3 text-foreground sm:max-w-md ${
                    message.sender === "me" ? "bg-accent/20" : "bg-surface-elevated"
                  }`}
                >
                  <MessageContent message={message} />

                  <p className="mt-1.5 flex items-center justify-end gap-1.5 text-[11px] text-text-secondary">
                    <Star size={11} aria-label="Starred" className="fill-current text-amber-400" />
                    {message.timestamp}
                  </p>
                </div>

                {/* Separate button, so media controls stay usable */}
                <button
                  type="button"
                  onClick={() => onSelectMessage(message.conversationId, message.id)}
                  className="rounded-md px-1 text-xs font-semibold text-accent hover:underline focus-visible:outline-2 focus-visible:outline-accent"
                >
                  Go to message
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}