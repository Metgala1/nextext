
"use client";

import type { BroadcastMessage } from "@/data/broadcast";

type BroadcastMessageListProps = {
  messages: BroadcastMessage[];
};

export default function BroadcastMessageList({
  messages,
}: BroadcastMessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center">
        <p className="text-sm text-text-secondary">
          No broadcast messages yet.
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 space-y-4 overflow-y-auto p-6">
      {messages.map((message) => (
        <div key={message.id} className="flex justify-end">
          <div className="max-w-[75%] rounded-2xl rounded-br-md bg-accent px-4 py-3 text-white">
            <p className="whitespace-pre-wrap break-words text-sm">
              {message.text}
            </p>

            <div className="mt-2 flex items-center justify-between gap-4 text-xs text-white/70">
              <span>
                {new Date(message.timestamp).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>

              <span>
                {message.recipientIds.length}{" "}
                {message.recipientIds.length === 1
                  ? "recipient"
                  : "recipients"}
              </span>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
