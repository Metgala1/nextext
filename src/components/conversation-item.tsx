
"use client";

import { BellOff } from "lucide-react";

type ConversationItemProps = {
  name: string;
  lastMessage: string;
  timestamp: string;
  initials: string;
  unread?: number;
  active?: boolean;
  onClick?: () => void;
  photoUrl?: string;
  isMuted?: boolean;
};

export default function ConversationItem({
  name,
  lastMessage,
  timestamp,
  initials,
  unread = 0,
  active = false,
  onClick,
  photoUrl,
  isMuted,
}: ConversationItemProps) {
  const hasUnreadMessages = unread > 0;
  const unreadLabel = unread > 99 ? "99+" : String(unread);

  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`relative flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent ${
        active
          ? "bg-surface-selected"
          : "hover:bg-surface-elevated/70"
      }`}
    >
      {active && (
        <span
          aria-hidden="true"
          className="absolute bottom-3 left-0 top-3 w-[3px] rounded-r-full bg-accent"
        />
      )}

      <div
        className="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-full bg-accent/15 text-sm font-semibold text-accent"
        aria-hidden="true"
      >
        {photoUrl ? (
          <img
            src={photoUrl}
            alt=""
            className="size-full object-cover"
          />
        ) : (
          initials
        )}
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-1 flex items-center justify-between gap-2">
          <span
            className={`truncate text-sm ${
              hasUnreadMessages
                ? "font-semibold text-foreground"
                : "font-medium text-foreground"
            }`}
          >
            {name}
          </span>

          <div className="flex shrink-0 items-center gap-1.5">
            <span
              className={`text-[11px] ${
                hasUnreadMessages && !active
                  ? "font-medium text-accent"
                  : "text-text-secondary"
              }`}
            >
              {timestamp}
            </span>

            {isMuted && (
              <BellOff
                size={13}
                className="shrink-0 text-text-secondary"
                aria-label="Notifications muted"
              />
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2">
          <span
            className={`truncate text-[13px] leading-5 ${
              hasUnreadMessages
                ? "font-medium text-foreground"
                : "text-text-secondary"
            }`}
          >
            {lastMessage}
          </span>

          {hasUnreadMessages && (
            <span
              className="inline-flex h-[19px] min-w-[19px] shrink-0 items-center justify-center rounded-full bg-accent px-1.5 text-[10px] font-semibold text-white"
              aria-label={`${unread} unread messages`}
              title={`${unread} unread messages`}
            >
              {unreadLabel}
            </span>
          )}
        </div>
      </div>
    </button>
  );
}
