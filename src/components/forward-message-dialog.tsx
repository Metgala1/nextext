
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
  const [selectedContactUserIds, setSelectedContactUserIds] =
    useState<string[]>([]);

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
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="forward-dialog-title"
        className="flex max-h-[85vh] w-full max-w-md flex-col overflow-hidden rounded-xl border border-border bg-surface shadow-2xl"
      >
        <header className="flex items-center justify-between border-b border-border px-5 py-4">
          <h2
            id="forward-dialog-title"
            className="font-semibold text-foreground"
          >
            Forward message
          </h2>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="flex size-9 items-center justify-center rounded-md text-text-secondary hover:bg-surface-elevated hover:text-foreground"
          >
            <X size={18} />
          </button>
        </header>

        <div className="border-b border-border p-4">
          <div className="rounded-default border border-border bg-surface-elevated p-3">
            <p className="mb-1 text-xs font-semibold text-text-secondary">
              MESSAGE PREVIEW
            </p>

            <p className="line-clamp-3 text-sm text-foreground">
              {message.text}
            </p>
          </div>
        </div>

        <div className="p-4">
          <div className="flex items-center gap-2 rounded-default border border-border bg-background px-3">
            <Search size={17} className="text-text-secondary" />

            <input
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search contacts"
              aria-label="Search contacts"
              className="h-10 min-w-0 flex-1 bg-transparent text-sm text-foreground outline-none placeholder:text-text-secondary"
            />
          </div>

          <p className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wider text-text-secondary">
            Select recipients
          </p>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-3">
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
                const isSelected =
                  selectedContactUserIds.includes(contactUserId);

                const name =
                  contact.display_name?.trim() || contact.username;

                return (
                  <button
                    key={contactUserId}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => toggleContact(contactUserId)}
                    className={`flex w-full items-center gap-3 rounded-default p-3 text-left transition-colors ${
                      isSelected
                        ? "bg-accent/10"
                        : "hover:bg-surface-elevated"
                    }`}
                  >
                    <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-surface-elevated text-sm font-semibold text-foreground">
                      {getInitials(name)}
                    </div>

                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-foreground">
                        {name}
                      </p>
                      <p className="truncate text-xs text-text-secondary">
                        @{contact.username}
                      </p>
                    </div>

                    <span
                      className={`flex size-5 shrink-0 items-center justify-center rounded-full border ${
                        isSelected
                          ? "border-accent bg-accent text-white"
                          : "border-border"
                      }`}
                    >
                      {isSelected && (
                        <span className="text-xs">✓</span>
                      )}
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <footer className="flex items-center justify-between border-t border-border p-4">
          <span className="text-xs text-text-secondary">
            {selectedContactUserIds.length} selected
          </span>

          <button
            type="button"
            disabled={selectedContactUserIds.length === 0}
            onClick={handleForward}
            className="flex items-center gap-2 rounded-default bg-accent px-4 py-2.5 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Send size={15} />
            Forward
          </button>
        </footer>
      </section>
    </div>
  );
}
