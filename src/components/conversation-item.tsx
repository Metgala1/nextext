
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
      className={`flex w-full items-center gap-3 rounded-default p-3 text-left transition-colors ${
        active
          ? "bg-surface-elevated"
          : "hover:bg-surface-elevated/70"
      }`}
    >
      <div
        className="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-accent/15 text-sm font-semibold text-accent"
        aria-hidden="true"
      >
        {photoUrl ? (
          <img
            src={photoUrl}
            alt=""
            className="size-full rounded-full object-cover"
          />
        ) : (
          initials
        )}
      </div>

      <div className="min-w-0 flex-1">
        <div className="mb-1 flex items-center justify-between gap-2">
          <span className="truncate text-sm font-medium text-foreground">
            {name}
          </span>

          <div className="flex shrink-0 items-center gap-2">
            <span className="text-xs text-text-secondary">
              {timestamp}
            </span>

            {isMuted && (
              <BellOff
                size={14}
                className="text-text-secondary"
                aria-label="Notifications muted"
              />
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2">
          <span
            className={`truncate text-sm ${
              hasUnreadMessages
                ? "font-medium text-foreground"
                : "text-text-secondary"
            }`}
          >
            {lastMessage}
          </span>

          {hasUnreadMessages && (
            <span
              className="inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-accent px-1.5 text-[11px] font-semibold text-white"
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
