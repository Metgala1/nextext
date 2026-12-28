"use client";

import { useState } from "react";
import { Send } from "lucide-react";

type BroadcastComposerProps = {
  disabled?: boolean;
  onSend: (message: string) => Promise<void>;
};

export default function BroadcastComposer({
  disabled = false,
  onSend,
}: BroadcastComposerProps) {
  const [message, setMessage] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  async function handleSend() {
    const trimmedMessage = message.trim();

    if (!trimmedMessage || disabled || isSending) return;

    try {
      setIsSending(true);
      setSendError(null);
      await onSend(trimmedMessage);
      setMessage("");
    } catch (error) {
      setSendError(
        error instanceof Error
          ? error.message
          : "Couldn't send the broadcast message. Please try again.",
      );
    } finally {
      setIsSending(false);
    }
  }

  const isComposerDisabled = disabled || isSending;

  return (
    <div className="shrink-0 border-t border-border bg-background px-7 py-5">
      <div className="flex items-end gap-3">
        <textarea
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          onKeyDown={(event) => {
            // Don't send while an input method is still composing a character
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              void handleSend();
            }
          }}
          aria-label="Broadcast message"
          placeholder="Write a broadcast message"
          rows={1}
          disabled={isComposerDisabled}
          className="field-sizing-content max-h-32 min-h-12 min-w-0 flex-1 resize-none rounded-xl border border-border bg-surface px-4 py-3.5 text-sm text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent disabled:cursor-not-allowed disabled:opacity-50"
        />

        <button
          type="button"
          onClick={() => void handleSend()}
          disabled={isComposerDisabled || !message.trim()}
          className="flex h-12 shrink-0 items-center gap-2 rounded-xl bg-accent px-6 text-sm font-semibold text-[#08161c] hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Send size={16} aria-hidden="true" />
          {isSending ? "Sending..." : "Send"}
        </button>
      </div>

      {sendError && (
        <p role="alert" className="mt-2 text-xs text-red-500">
          {sendError}
        </p>
      )}

      <p className="mt-2 text-xs text-text-secondary">
        Press Enter to send. Shift + Enter for a new line.
      </p>
    </div>
  );
}