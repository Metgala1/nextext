"use client";

import {
  Copy,
  Forward,
  Reply,
  SmilePlus,
  Star,
  Trash2,
  Pencil,
  Pin,
} from "lucide-react";

export type MessageAction =
  | "reply"
  | "copy"
  | "react"
  | "star"
  | "forward"
  | "delete"
  | "edit"
  | "pin"
  | "unpin";

type MessageActionsMenuProps = {
  onAction: (action: MessageAction) => void;
  isOwnMessage: boolean;
  isPinned: boolean;
};

export default function MessageActionsMenu({
  onAction,
  isOwnMessage,
  isPinned,
}: MessageActionsMenuProps) {
  const actions = [
    { id: "reply", label: "Reply", icon: Reply },
    { id: "copy", label: "Copy", icon: Copy },
    { id: "react", label: "React", icon: SmilePlus },
    { id: "star", label: "Star", icon: Star },
    { id: "forward", label: "Forward", icon: Forward },
    { id: "delete", label: "Delete", icon: Trash2 },
    { id: "edit", label: "Edit", icon: Pencil },
    { id: "pin", label: "Pin", icon: Pin },
    { id: "unpin", label: "Unpin", icon: Pin },
  ] as const;

  const visibleActions = actions
    .filter((action) => action.id !== "edit" || isOwnMessage)
    .filter((action) => {
      if (action.id === "pin") return !isPinned;
      if (action.id === "unpin") return isPinned;
      return true;
    });

  return (
    <div
      role="menu"
      className="absolute right-0 top-full z-50 mt-2 w-52 rounded-2xl border border-foreground/10 bg-surface/60 p-1.5 shadow-2xl shadow-black/40 ring-1 ring-inset ring-white/5 backdrop-blur-2xl backdrop-saturate-150"
    >
      {visibleActions.map((action) => {
        const Icon = action.icon;
        const isDelete = action.id === "delete";

        return (
          <button
            key={action.id}
            type="button"
            role="menuitem"
            onClick={() => onAction(action.id)}
            className={`flex h-10 w-full items-center gap-3 rounded-xl px-3 text-left text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent ${
              isDelete
                ? "text-red-500 hover:bg-red-500/15"
                : "text-foreground hover:bg-foreground/10"
            }`}
          >
            <Icon size={16} aria-hidden="true" />
            {action.label}
          </button>
        );
      })}
    </div>
  );
}