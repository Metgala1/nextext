
import {
  Send,
  Paperclip,
  Image as ImageIcon,
  Smile,
  Mic,
  X,
  Save,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import type { Message } from "@/data/messages";

type MessageComposerProps = {
  onSend: (text: string) => Promise<void>;
  disabled?: boolean;
  replyingTo?: Message | null;
  onCancelReply?: () => void;
  contactName: string;
  editingMessage?: Message | null;
  onSaveEdit: (messageId: string, newText: string) => void;
  onCancelEdit: () => void;
  onTypingChange: (isTyping: boolean) => void;
};

export default function MessageComposer({
  onSend,
  disabled = false,
  onCancelReply,
  replyingTo,
  contactName,
  editingMessage,
  onSaveEdit,
  onCancelEdit,
  onTypingChange,
}: MessageComposerProps) {
  const [draft, setDraft] = useState("");

  const inputRef = useRef<HTMLInputElement>(null);
  const typingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isTypingRef = useRef(false);

  const stopTyping = useCallback(() => {
    if (typingTimerRef.current) {
      clearTimeout(typingTimerRef.current);
      typingTimerRef.current = null;
    }

    if (isTypingRef.current) {
      isTypingRef.current = false;
      onTypingChange(false);
    }
  }, [onTypingChange]);

  function handleDraftChange(value: string) {
    if (disabled) return;

    setDraft(value);

    if (editingMessage) return;

    if (!value.trim()) {
      stopTyping();
      return;
    }

    if (!isTypingRef.current) {
      isTypingRef.current = true;
      onTypingChange(true);
    }

    if (typingTimerRef.current) {
      clearTimeout(typingTimerRef.current);
    }

    typingTimerRef.current = setTimeout(stopTyping, 2000);
  }

  // Focus the input when starting a reply.
  useEffect(() => {
    if (replyingTo && !disabled) {
      inputRef.current?.focus();
    }
  }, [replyingTo, disabled]);

  // Load the message text when editing starts.
  useEffect(() => {
    if (editingMessage) {
      setDraft(editingMessage.text);

      if (!disabled) {
        inputRef.current?.focus();
      }
    }
  }, [editingMessage, disabled]);

  async function handleSend() {
    if (disabled) return;

    const trimmedMessage = draft.trim();

    if (!trimmedMessage) return;

    if (editingMessage) {
      onSaveEdit(editingMessage.id, trimmedMessage);
      setDraft("");
      return;
    }

    try {
      await onSend(trimmedMessage);
      setDraft("");
    } catch (error) {
      console.error("Failed to send message:", error);
    }
  }

  function handleCancelEdit() {
    setDraft("");
    onCancelEdit();
  }

  // Stop typing notifications when disabled or when the component unmounts.
  useEffect(() => {
    if (disabled) {
      stopTyping();
    }

    return () => stopTyping();
  }, [disabled, stopTyping]);

  const disabledControlClass =
    "disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <form
      className="flex shrink-0 flex-col gap-2 border-t border-border p-3"
      onSubmit={(event) => {
        event.preventDefault();
        void handleSend();
      }}
    >
      {/* Editing banner */}
      {editingMessage && (
        <div className="mb-2 flex items-center justify-between rounded-lg border border-border bg-surface-elevated px-3 py-2">
          <div className="flex flex-col">
            <span className="text-sm font-medium text-foreground">
              Editing message
            </span>

            <span className="text-xs text-text-secondary">
              Make your changes and save them.
            </span>
          </div>

          <button
            type="button"
            onClick={handleCancelEdit}
            className="text-sm text-text-secondary transition-colors hover:text-foreground"
          >
            Cancel
          </button>
        </div>
      )}

      {/* Reply preview */}
      {replyingTo && (
        <div className="flex items-center gap-3 rounded-default border border-border bg-surface-elevated p-3">
          <div className="h-10 w-1 shrink-0 rounded-full bg-accent" />

          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-accent">
              Replying to{" "}
              {replyingTo.sender === "me" ? "yourself" : contactName}
            </p>

            <p className="truncate text-sm text-text-secondary">
              {replyingTo.text}
            </p>
          </div>

          <button
            type="button"
            onClick={onCancelReply}
            aria-label="Cancel reply"
            className="rounded-md p-1.5 text-text-secondary transition-colors hover:bg-surface hover:text-foreground"
          >
            <X size={16} />
          </button>
        </div>
      )}

      <div className="flex items-end gap-2">
        <div className="flex min-w-0 flex-1 items-end gap-2">
          {/* Attachment and utility controls */}
          <div className="flex items-center gap-1 pb-1">
            <button
              type="button"
              aria-label="Attach a file"
              disabled={disabled}
              className={`flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
            >
              <Paperclip size={19} strokeWidth={1.8} />
            </button>

            <button
              type="button"
              aria-label="Add an image"
              disabled={disabled}
              className={`flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
            >
              <ImageIcon size={19} strokeWidth={1.8} />
            </button>

            <button
              type="button"
              aria-label="Add an emoji"
              disabled={disabled}
              className={`flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
            >
              <Smile size={19} strokeWidth={1.8} />
            </button>
          </div>

          {/* Message input */}
          <label className="flex min-h-12 min-w-0 flex-1 items-center rounded-default border border-border bg-surface px-4 focus-within:border-accent">
            <span className="sr-only">Write a message</span>

            <input
              ref={inputRef}
              type="text"
              placeholder={
                disabled
                  ? "Messaging is disabled"
                  : "Write a message..."
              }
              className="w-full min-w-0 bg-transparent py-3 text-sm text-foreground outline-none placeholder:text-text-secondary disabled:cursor-not-allowed"
              value={draft}
              onChange={(event) => handleDraftChange(event.target.value)}
              disabled={disabled}
            />
          </label>

          {/* Voice message control */}
          <button
            type="button"
            aria-label="Record a voice message"
            disabled={disabled}
            className={`mb-1 flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
          >
            <Mic size={19} strokeWidth={1.8} />
          </button>
        </div>

        {/* Send or save */}
        <button
          type="submit"
          disabled={disabled || !draft.trim()}
          className="flex size-12 shrink-0 items-center justify-center rounded-default bg-accent text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          aria-label={editingMessage ? "Save changes" : "Send message"}
        >
          {editingMessage ? <Save size={18} /> : <Send size={18} />}
        </button>
      </div>
    </form>
  );
}
