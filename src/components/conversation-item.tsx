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

// Same palette and rule as the other screens, so each person keeps one colour
const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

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
  const avatarColor =
    AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length];

  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`flex w-full items-center gap-3.5 rounded-2xl border p-3 text-left transition duration-150 active:scale-[0.99] focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent ${
        active
          ? "border-accent/30 bg-accent/15 shadow-lg shadow-black/20"
          : "border-transparent hover:border-foreground/5 hover:bg-foreground/5"
      }`}
    >
      <div
        className={`flex size-12 shrink-0 items-center justify-center overflow-hidden rounded-full text-[15px] font-bold ${avatarColor}`}
        aria-hidden="true"
      >
        {photoUrl ? (
          <img src={photoUrl} alt="" className="size-full object-cover" />
        ) : (
          initials
        )}
      </div>

      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <span
            className={`truncate text-foreground ${
              hasUnreadMessages ? "font-bold" : "font-semibold"
            }`}
          >
            {name}
          </span>

          <div className="flex shrink-0 items-center gap-1.5">
            <span
              className={`text-xs tabular-nums ${
                hasUnreadMessages && !active && !isMuted
                  ? "font-semibold text-accent"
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

        <div className="mt-0.5 flex items-center justify-between gap-2">
          <span
            className={`truncate text-[13px] leading-5 ${
              hasUnreadMessages ? "font-medium text-foreground" : "text-text-secondary"
            }`}
          >
            {lastMessage}
          </span>

          {hasUnreadMessages && (
            <span
              className={`inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full px-1.5 text-[11px] font-bold tabular-nums ${
                isMuted ? "bg-surface-elevated text-text-secondary" : "bg-accent text-[#08161c]"
              }`}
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