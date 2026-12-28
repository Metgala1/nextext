"use client";

import { RadioTower } from "lucide-react";
import type { BroadcastMessage } from "@/data/broadcast";

type BroadcastMessageListProps = {
  messages: BroadcastMessage[];
};

export default function BroadcastMessageList({ messages }: BroadcastMessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center p-8 text-center">
        <div className="flex size-[88px] items-center justify-center rounded-full bg-accent/20 text-accent">
          <RadioTower size={40} strokeWidth={1.8} aria-hidden="true" />
        </div>
        <h3 className="mt-5 text-xl font-bold text-foreground">No broadcast messages yet</h3>
        <p className="mt-2 max-w-[360px] text-[13px] leading-relaxed text-text-secondary">
          Each recipient gets your message privately, in their own chat with you.
        </p>
      </div>
    );
  }

  return (
    <ul className="min-h-0 flex-1 space-y-3 overflow-y-auto px-7 py-6">
      {messages.map((message) => (
        <li key={message.id} className="flex justify-end">
          <div className="max-w-[75%] rounded-[14px] rounded-br-md bg-accent px-4 py-3 text-[#08161c]">
            <p className="whitespace-pre-wrap break-words text-sm">{message.text}</p>
            <p className="mt-1.5 flex justify-end gap-3 text-xs text-[#08161c]/80">
              <span>
                {message.recipientIds.length}{" "}
                {message.recipientIds.length === 1 ? "recipient" : "recipients"}
              </span>
              <span>
                {new Date(message.timestamp).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}