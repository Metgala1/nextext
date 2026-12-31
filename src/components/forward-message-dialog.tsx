"use client";

import { useMemo, useState } from "react";
import { Search, X, Send } from "lucide-react";
import type { Message } from "@/data/messages";
import type { ContactResponse } from "@/lib/contacts-api";

type ForwardMessageDialogProps = {
  message: Message;
  contacts: ContactResponse[];
  onClose: () => void;
  onForward: (contactUserIds: string[]) => void;
};

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

function getInitials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export default function ForwardMessageDialog({
  message,
  contacts,
  onClose,
  onForward,
}: ForwardMessageDialogProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedContactUserIds, setSelectedContactUserIds] = useState<string[]>([]);

  const filteredContacts = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    if (!query) return contacts;

    return contacts.filter((contact) => {
      const name = contact.display_name?.trim() || contact.username;

      return (
        name.toLowerCase().includes(query) ||
        contact.username.toLowerCase().includes(query) ||
        contact.phone_number.includes(query)
      );
    });
  }, [contacts, searchQuery]);

  function toggleContact(contactUserId: string) {
    setSelectedContactUserIds((previous) =>
      previous.includes(contactUserId)
        ? previous.filter((id) => id !== contactUserId)
        : [...previous, contactUserId],
    );
  }

  function handleForward() {
    if (selectedContactUserIds.length === 0) return;

    onForward(selectedContactUserIds);
  }

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center overflow-y-auto bg-black/40 p-3 sm:p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="forward-dialog-title"
       className="my-auto flex max-h-[calc(100dvh-1.5rem)] w-full max-w-md flex-col overflow-hidden rounded-2xl border border-foreground/10 bg-surface/60 shadow-2xl shadow-black/50 ring-1 ring-inset ring-white/5 backdrop-blur-2xl backdrop-saturate-150 sm:max-h-[calc(100dvh-2rem)] sm:rounded-3xl"
      >
        <header className="flex items-center justify-between px-5 pb-3 pt-5">
          <h2 id="forward-dialog-title" className="text-lg font-bold text-foreground">
            Forward message
          </h2>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="flex size-10 items-center justify-center rounded-xl bg-foreground/5 text-text-secondary transition-colors hover:bg-foreground/10 hover:text-foreground"
          >
            <X size={18} />
          </button>
        </header>

        <div className="px-5">
          <div className="rounded-2xl border-l-[3px] border-accent bg-foreground/5 px-4 py-3">
            <p className="text-xs font-semibold text-accent">Message preview</p>
            <p className="line-clamp-3 break-words text-sm text-foreground">{message.text}</p>
          </div>
        </div>

        <div className="px-5 pt-3">
          <div className="flex items-center gap-3 rounded-xl border border-foreground/10 bg-background/40 px-4 focus-within:border-accent">
            <Search size={17} className="text-text-secondary" />

            <input
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search contacts"
              aria-label="Search contacts"
              className="h-11 min-w-0 flex-1 bg-transparent text-base text-foreground outline-none placeholder:text-text-secondary sm:text-sm"
            />
          </div>

          <p className="mb-2 mt-4 px-1 text-[13px] font-semibold text-text-secondary">
            Select recipients
          </p>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
          {filteredContacts.length === 0 ? (
            <p className="py-8 text-center text-sm text-text-secondary">
              {contacts.length === 0
                ? "You haven't added any NexText contacts yet."
                : "No contacts found."}
            </p>
          ) : (
            <div className="flex flex-col gap-1">
              {filteredContacts.map((contact) => {
                const contactUserId = contact.contact_user_id;
                const isSelected = selectedContactUserIds.includes(contactUserId);
                const name = contact.display_name?.trim() || contact.username;

                return (
                  <button
                    key={contactUserId}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => toggleContact(contactUserId)}
                    className={`flex w-full items-center gap-3.5 rounded-2xl p-2.5 text-left transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent ${
                      isSelected ? "bg-accent/20" : "hover:bg-foreground/5"
                    }`}
                  >
                    <div
                      className={`flex size-11 shrink-0 items-center justify-center rounded-full text-[15px] font-bold ${
                        AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length]
                      }`}
                    >
                      {getInitials(name)}
                    </div>

                    <div className="min-w-0 flex-1">
                      <p className="truncate font-semibold text-foreground">{name}</p>
                      <p className="truncate text-[13px] text-text-secondary">@{contact.username}</p>
                    </div>

                    <span
                      className={`flex size-5 shrink-0 items-center justify-center rounded-full border ${
                        isSelected
                          ? "border-accent bg-accent text-[#08161c]"
                          : "border-foreground/25"
                      }`}
                    >
                      {isSelected && <span className="text-xs">✓</span>}
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <footer className="flex shrink-0 items-center justify-between gap-3 border-t border-foreground/10 px-4 py-3 sm:px-5 sm:py-4">
          <span className="text-[13px] text-text-secondary">
            {selectedContactUserIds.length} selected
          </span>

          <button
            type="button"
            disabled={selectedContactUserIds.length === 0}
            onClick={handleForward}
            className="flex h-11 items-center gap-2 rounded-xl bg-accent px-6 text-sm font-semibold text-[#08161c] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Send size={15} />
            Forward
          </button>
        </footer>
      </section>
    </div>
  );
}