"use client";

import { UserRound, Search, BellOff, Trash2, Ban } from "lucide-react";

type ConversationMenuProps = {
  onViewDetails: () => void;
  onSearch: () => void;
  onToggleMute: () => void;
  onClearConversation: () => void;
  onDeleteConversation: () => void;
  isMuted: boolean;
  isBlocked: boolean;
  onToggleBlock: () => void;
};

const itemClass =
  "flex h-11 w-full items-center gap-3 rounded-xl px-3 text-left text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent";
const normalClass = `${itemClass} text-foreground hover:bg-foreground/10`;
const dangerClass = `${itemClass} text-red-500 hover:bg-red-500/15`;

export default function ConversationMenu({
  onViewDetails,
  onSearch,
  onToggleMute,
  onClearConversation,
  onDeleteConversation,
  isMuted,
  isBlocked,
  onToggleBlock,
}: ConversationMenuProps) {
  return (
    <div
      role="menu"
      aria-label="Conversation options"
      className="absolute right-0 top-full z-50 mt-2 w-64 rounded-2xl border border-foreground/10 bg-surface/60 p-1.5 shadow-2xl shadow-black/40 ring-1 ring-inset ring-white/5 backdrop-blur-2xl backdrop-saturate-150"
    >
      <button type="button" role="menuitem" onClick={onViewDetails} className={normalClass}>
        <UserRound size={17} aria-hidden="true" />
        View contact details
      </button>

      <button type="button" role="menuitem" onClick={onSearch} className={normalClass}>
        <Search size={17} aria-hidden="true" />
        Search conversation
      </button>

      <button type="button" role="menuitem" onClick={onToggleMute} className={normalClass}>
        <BellOff size={17} aria-hidden="true" />
        {isMuted ? "Unmute notifications" : "Mute notifications"}
      </button>

      <div role="separator" className="mx-2 my-1.5 border-t border-foreground/10" />

      <button type="button" role="menuitem" onClick={onClearConversation} className={dangerClass}>
        <Trash2 size={17} aria-hidden="true" />
        Clear conversation
      </button>

      <button type="button" role="menuitem" onClick={onDeleteConversation} className={dangerClass}>
        <Trash2 size={17} aria-hidden="true" />
        Delete conversation
      </button>

      <button
        type="button"
        role="menuitem"
        onClick={onToggleBlock}
        className={isBlocked ? normalClass : dangerClass}
      >
        <Ban size={17} aria-hidden="true" />
        {isBlocked ? "Unblock contact" : "Block contact"}
      </button>
    </div>
  );
}