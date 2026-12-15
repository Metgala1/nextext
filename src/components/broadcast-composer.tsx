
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
    <div className="shrink-0 border-t border-border bg-background p-4">
      <div className="mx-auto flex max-w-3xl items-end gap-3">
        <textarea
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void handleSend();
            }
          }}
          placeholder="Write a broadcast message..."
          rows={1}
          disabled={isComposerDisabled}
          className="max-h-32 min-h-11 flex-1 resize-y rounded-xl border border-border bg-surface px-4 py-3 text-sm text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent disabled:cursor-not-allowed disabled:opacity-50"
        />

        <button
          type="button"
          onClick={() => void handleSend()}
          disabled={isComposerDisabled || !message.trim()}
          aria-label="Send broadcast message"
          className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-accent text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Send size={17} />
        </button>
      </div>

      {sendError && (
        <p role="alert" className="mx-auto mt-2 max-w-3xl text-xs text-red-500">
          {sendError}
        </p>
      )}

      <p className="mx-auto mt-2 max-w-3xl text-xs text-text-secondary">
        {isSending
          ? "Sending broadcast..."
          : "Press Enter to send. Shift + Enter for a new line."}
      </p>
    </div>
  );
}
