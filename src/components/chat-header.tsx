"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { Phone, Video, EllipsisVertical, ArrowLeft } from "lucide-react";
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
  onBack?: () => void;
};

const actionClass =
  "flex size-11 items-center justify-center rounded-xl border border-border bg-surface text-foreground transition-colors duration-150 hover:bg-surface-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

// Same palette and rule as the lists, so each person keeps one colour
const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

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
  onBack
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
          <span aria-hidden="true" className="size-1.5 rounded-full bg-online" />
          Online
        </span>
      );
    }

    return lastSeen ? `Last seen ${lastSeen}` : "Offline";
  }

  return (
    <header className="absolute inset-x-0 top-0 z-30 flex h-[76px] items-center gap-4 border-b border-border px-7 before:absolute before:inset-0 before:-z-10 before:bg-background/70 before:backdrop-blur-md">
        {onBack && (
        <button
          type="button"
          onClick={onBack}
          aria-label="Back to conversations"
          className="flex size-10 shrink-0 items-center justify-center rounded-xl text-text-secondary transition-colors hover:bg-surface hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent lg:hidden"
        >
          <ArrowLeft size={21} aria-hidden="true" />
        </button>
      )}
      <button
        type="button"
        onClick={onNameClick}
        className="flex min-w-0 items-center gap-3.5 rounded-[14px] p-1.5 pr-3 text-left transition-colors hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        <span
          aria-hidden="true"
          className={`flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-full text-[15px] font-bold ${
            AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length]
          }`}
        >
          {photoUrl ? (
            <img src={photoUrl} alt="" className="size-full object-cover" />
          ) : (
            initials
          )}
        </span>

        <span className="min-w-0">
          <span className="block truncate text-lg font-bold leading-tight text-foreground">
            {name}
          </span>

          <span aria-live="polite" className="block truncate text-[13px] text-text-secondary">
            {renderStatus()}
          </span>
        </span>
      </button>

      {isGroup && ongoingGroupCall && (
        <div className="ml-auto flex min-w-0 shrink items-center gap-3 rounded-xl border border-accent/40 bg-accent/15 py-1.5 pl-3 pr-1.5">
          <span className="flex shrink-0 items-center gap-2 text-sm font-semibold text-foreground">
            {ongoingGroupCall.call_type === "video" ? <Video size={17} /> : <Phone size={17} />}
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
            className="h-8 shrink-0 rounded-lg bg-accent px-4 text-xs font-bold text-[#08161c] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGroupCallJoining
              ? "Joining..."
              : activeGroupCallId === ongoingGroupCall.id
                ? "Return"
                : "Join"}
          </button>
        </div>
      )}

      <div className="ml-auto flex shrink-0 items-center gap-2">
        <button
          type="button"
          onClick={onStartVoiceCall}
          aria-label="Start voice call"
          title="Voice call"
          className={actionClass}
        >
          <Phone size={18} aria-hidden="true" />
        </button>

        <button
          type="button"
          onClick={onStartVideoCall}
          aria-label="Start video call"
          title="Video call"
          className={actionClass}
        >
          <Video size={19} aria-hidden="true" />
        </button>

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
            <EllipsisVertical size={19} aria-hidden="true" />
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