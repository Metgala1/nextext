
"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { Phone, Video, EllipsisVertical } from "lucide-react";
import type { CallApiRecord } from "@/data/call";

import ConversationMenu from "@/components/conversation-menu";
import GroupConversationMenu from "@/components/group-conversation-menu";

type ChatHeaderProps = {
  name: string;
  initials: string;
  onNameClick: () => void;
  isOnline: boolean;
  isTyping: boolean;
  lastSeen: string | null;
  onSearch: () => void;
  onToggleMute: () => void;
  onClearConversation: () => void;
  isMuted: boolean;
  isBlocked: boolean;
  onToggleBlock: () => void;
  isGroup: boolean;
  memberCount: number;
  photoUrl?: string;
  onLeaveGroup: () => void;
  isGroupCreator: boolean;
  isGroupMuted: boolean;
  onToggleGroupMute: () => void;
  onViewPinnedMessages: () => void;
  onStartVoiceCall: () => void;
  onStartVideoCall: () => void;
  onDeleteConversation: () => void;
  selectedConversationId: string | null;
  currentUserId: string;
  ongoingGroupCall: CallApiRecord | null;
  activeGroupCallId: string | null;
  isGroupCallJoining: boolean;
  onJoinGroupCall: () => void;
  onReturnToGroupCall: () => void;
};

const actionClass =
  "flex size-10 items-center justify-center rounded-xl border border-transparent text-text-secondary transition-colors duration-150 hover:border-border hover:bg-surface-elevated hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export default function ChatHeader({
  name,
  initials,
  onNameClick,
  isOnline,
  isTyping,
  lastSeen,
  onSearch,
  onToggleMute,
  onClearConversation,
  isMuted,
  isBlocked,
  onToggleBlock,
  isGroup,
  memberCount,
  photoUrl,
  onLeaveGroup,
  isGroupCreator,
  isGroupMuted,
  onToggleGroupMute,
  onViewPinnedMessages,
  onStartVideoCall,
  onStartVoiceCall,
  onDeleteConversation,
  ongoingGroupCall,
  activeGroupCallId,
  isGroupCallJoining,
  onJoinGroupCall,
  onReturnToGroupCall,
}: ChatHeaderProps) {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isMenuOpen) return;

    function handlePointerDown(event: PointerEvent) {
      if (!menuRef.current?.contains(event.target as Node)) {
        setIsMenuOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setIsMenuOpen(false);
    }

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isMenuOpen]);

  function runAndClose(action: () => void) {
    return () => {
      setIsMenuOpen(false);
      action();
    };
  }

  function renderStatus() {
    if (isGroup) {
      return `${memberCount} ${memberCount === 1 ? "member" : "members"}`;
    }

    if (isTyping) {
      return <span className="font-medium text-accent">Typing...</span>;
    }

    if (isOnline) {
      return (
        <span className="flex items-center gap-1.5 text-online">
          <span
            aria-hidden="true"
            className="size-1.5 rounded-full bg-online"
          />
          Online
        </span>
      );
    }

    return lastSeen ? `Last seen ${lastSeen}` : "Offline";
  }

  return (
    <header className="absolute inset-x-0 top-0 z-30 flex h-[76px] items-center gap-4 border-b border-border/50 bg-background/50 px-5 backdrop-blur-sm">
      <button
        type="button"
        onClick={onNameClick}
        className="group flex min-w-0 items-center gap-3 rounded-lg text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
      >
        <span
          aria-hidden="true"
          className="relative flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-full bg-accent/15 text-sm font-semibold text-accent ring-1 ring-border"
        >
          {photoUrl ? (
            <img src={photoUrl} alt="" className="size-full object-cover" />
          ) : (
            initials
          )}
        </span>

        <span className="min-w-0">
          <span className="block truncate text-[15px] font-semibold leading-tight tracking-tight text-foreground transition-colors group-hover:text-accent">
            {name}
          </span>

          <span
            aria-live="polite"
            className="mt-1 block truncate text-xs leading-tight text-text-secondary"
          >
            {renderStatus()}
          </span>
        </span>
      </button>

      {isGroup && ongoingGroupCall && (
        <div className="ml-auto flex min-w-0 shrink items-center gap-3 rounded-lg border border-border bg-surface px-3 py-2">
          <span className="flex shrink-0 items-center gap-2 text-sm font-medium text-foreground">
            {ongoingGroupCall.call_type === "video" ? (
              <Video size={17} />
            ) : (
              <Phone size={17} />
            )}
            <span className="hidden lg:inline">Call in progress</span>
          </span>

          <button
            type="button"
            disabled={isGroupCallJoining}
            onClick={
              activeGroupCallId === ongoingGroupCall.id
                ? onReturnToGroupCall
                : onJoinGroupCall
            }
            className="shrink-0 rounded-md bg-accent px-3 py-1.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGroupCallJoining
              ? "Joining..."
              : activeGroupCallId === ongoingGroupCall.id
                ? "Return"
                : "Join"}
          </button>
        </div>
      )}

      <div className="ml-auto flex shrink-0 items-center gap-1">
        <button
          type="button"
          onClick={onStartVoiceCall}
          aria-label="Start voice call"
          title="Voice call"
          className={actionClass}
        >
          <Phone size={19} strokeWidth={1.8} aria-hidden="true" />
        </button>

        <button
          type="button"
          onClick={onStartVideoCall}
          aria-label="Start video call"
          title="Video call"
          className={actionClass}
        >
          <Video size={20} strokeWidth={1.8} aria-hidden="true" />
        </button>

        <div className="mx-2 h-6 w-px bg-border" />

        <div ref={menuRef} className="relative">
          <button
            type="button"
            aria-label="More conversation options"
            aria-haspopup="menu"
            aria-expanded={isMenuOpen}
            title="More options"
            onClick={() => setIsMenuOpen((open) => !open)}
            className={actionClass}
          >
            <EllipsisVertical
              size={20}
              strokeWidth={1.8}
              aria-hidden="true"
            />
          </button>

          {isMenuOpen &&
            (isGroup ? (
              <Suspense>
                <GroupConversationMenu
                  isCreator={isGroupCreator}
                  isMuted={isGroupMuted}
                  onViewDetails={runAndClose(onNameClick)}
                  onSearch={runAndClose(onSearch)}
                  onToggleMute={runAndClose(onToggleGroupMute)}
                  onClearConversation={runAndClose(onClearConversation)}
                  onLeaveGroup={runAndClose(onLeaveGroup)}
                  onViewPinnedMessages={runAndClose(onViewPinnedMessages)}
                />
              </Suspense>
            ) : (
              <ConversationMenu
                isMuted={isMuted}
                isBlocked={isBlocked}
                onViewDetails={runAndClose(onNameClick)}
                onSearch={runAndClose(onSearch)}
                onToggleMute={runAndClose(onToggleMute)}
                onClearConversation={runAndClose(onClearConversation)}
                onDeleteConversation={runAndClose(onDeleteConversation)}
                onToggleBlock={runAndClose(onToggleBlock)}
              />
            ))}
        </div>
      </div>
    </header>
  );
}
