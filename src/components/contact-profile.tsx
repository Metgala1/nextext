
"use client";

import { ArrowLeft, MessageSquare, Phone, Video } from "lucide-react";
import type { ContactResponse } from "@/lib/contacts-api";

type ContactProfileProps = {
  contact: ContactResponse;
  onMessage: () => void;
  onVoiceCall: () => void;
  onVideoCall: () => void;
  onBack: () => void;
};

export default function ContactProfile({
  contact,
  onMessage,
  onVoiceCall,
  onVideoCall,
  onBack,
}: ContactProfileProps) {
  const name = contact.display_name?.trim() || contact.username;

  const initials = name
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <section className="flex h-full min-h-0 min-w-0 flex-1 flex-col overflow-y-auto px-5 py-6 lg:items-center lg:justify-center lg:px-8 lg:py-10">
      {/* Mobile header */}
      <header className="mb-6 flex h-12 shrink-0 items-center lg:hidden">
        <button
          type="button"
          onClick={onBack}
          aria-label="Back to contacts"
          className="flex size-10 items-center justify-center rounded-xl text-foreground transition-colors hover:bg-surface-elevated"
        >
          <ArrowLeft size={21} />
        </button>

        <h2 className="ml-3 text-base font-semibold text-foreground">
          Contact profile
        </h2>
      </header>

      <div className="mx-auto flex w-full max-w-xl flex-col items-center">
        <div className="flex size-32 items-center justify-center rounded-full bg-[#d9c9f2] text-3xl font-semibold text-[#493765]">
          {initials}
        </div>

        <h1 className="mt-5 text-center text-3xl font-semibold tracking-tight text-text">
          {name}
        </h1>

        <p className="mt-1 text-sm text-text-secondary">
          @{contact.username}
        </p>

        <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            onClick={onMessage}
            className="flex h-11 items-center gap-2 rounded-lg bg-accent px-5 text-sm font-medium text-white transition-colors hover:bg-accent/90"
          >
            <MessageSquare size={17} />
            Message
          </button>

          <button
            type="button"
            onClick={onVoiceCall}
            className="flex h-11 items-center gap-2 rounded-lg border border-border bg-surface px-5 text-sm font-medium text-text transition-colors hover:bg-surface-elevated"
          >
            <Phone size={17} />
            Voice call
          </button>

          <button
            type="button"
            onClick={onVideoCall}
            className="flex h-11 items-center gap-2 rounded-lg border border-border bg-surface px-5 text-sm font-medium text-text transition-colors hover:bg-surface-elevated"
          >
            <Video size={17} />
            Video call
          </button>
        </div>

        <div className="mt-9 w-full overflow-hidden rounded-xl border border-border bg-surface">
          <div className="flex min-h-16 items-center justify-between gap-4 border-b border-border px-5 py-4">
            <span className="text-sm text-text-secondary">Phone</span>
            <span className="text-sm font-medium text-text">
              {contact.phone_number}
            </span>
          </div>

          <div className="flex min-h-16 items-center justify-between gap-4 border-b border-border px-5 py-4">
            <span className="text-sm text-text-secondary">Username</span>
            <span className="text-sm font-medium text-text">
              @{contact.username}
            </span>
          </div>

          <div className="flex min-h-16 items-center justify-between gap-4 px-5 py-4">
            <span className="text-sm text-text-secondary">Favourites</span>
            <span className="text-sm text-text-secondary">
              Not available yet
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
