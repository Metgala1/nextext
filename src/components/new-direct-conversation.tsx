
"use client";

import type { ContactResponse } from "@/lib/contacts-api";

type NewDirectConversationDialogProps = {
  contacts: ContactResponse[];
  onClose: () => void;
  onSelectContact: (contactUserId: string) => void;
};

export default function NewDirectConversationDialog({
  contacts,
  onClose,
  onSelectContact,
}: NewDirectConversationDialogProps) {
  function getContactName(contact: ContactResponse) {
    return contact.display_name?.trim() || contact.username;
  }

  function getInitials(name: string) {
    return name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part.charAt(0))
      .join("")
      .toUpperCase();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/60 p-3 sm:p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="new-direct-conversation-title"
        className="my-auto flex max-h-[calc(100dvh-1.5rem)] w-full max-w-md flex-col overflow-hidden rounded-2xl border border-border bg-surface p-4 shadow-2xl sm:max-h-[calc(100dvh-2rem)] sm:p-6"
      >
        <div className="mb-5 flex shrink-0 items-center justify-between gap-3 sm:mb-6">
          <div className="min-w-0">
            <h2
              id="new-direct-conversation-title"
              className="text-lg font-semibold text-foreground"
            >
              New direct conversation
            </h2>

            <p className="mt-1 text-sm text-text-secondary">
              Choose someone to start a private chat with.
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="shrink-0 rounded-lg p-2 text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
          >
            ✕
          </button>
        </div>

        <div className="min-h-0 flex-1 space-y-1 overflow-y-auto overscroll-contain">
          {contacts.length === 0 ? (
            <p className="py-8 text-center text-sm text-text-secondary">
              You haven't added any NexText contacts yet.
            </p>
          ) : (
            contacts.map((contact) => {
              const name = getContactName(contact);

              return (
                <button
                  key={contact.id}
                  type="button"
                  onClick={() => onSelectContact(contact.contact_user_id)}
                  className="flex w-full items-center gap-3 rounded-xl p-3 text-left transition-colors hover:bg-surface-elevated"
                >
                  <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-surface-elevated text-sm font-semibold text-foreground">
                    {getInitials(name)}
                  </div>

                  <span className="min-w-0 flex-1 truncate text-sm font-medium text-foreground">
                    {name}
                  </span>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
