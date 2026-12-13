
"use client";

import { useState } from "react";
import type { ConversationParticipant } from "@/data/conversation";

type AddGroupMembersDialogProps = {
  contacts: ConversationParticipant[];
  existingMemberIds: string[];
  isAdding: boolean;
  onClose: () => void;
  onAddMembers: (
    participantIds: string[],
  ) => Promise<{
    skipped_user_ids: string[];
  }>;
};

export default function AddGroupMembersDialog({
  contacts,
  existingMemberIds,
  onClose,
  onAddMembers,
  isAdding
}: AddGroupMembersDialogProps) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [feedback, setFeedback] = useState<string | null>(null);

  const availableContacts = contacts.filter(
    (contact) => !existingMemberIds.includes(contact.id)
  );

  function handleToggleContact(contactId: string) {
    setSelectedIds((previous) =>
      previous.includes(contactId)
        ? previous.filter((id) => id !== contactId)
        : [...previous, contactId]
    );
  }

async function handleSubmit() {
  if (selectedIds.length === 0 || isAdding) return;

  setFeedback(null);

  try {
    const result = await onAddMembers(selectedIds);

    if (result.skipped_user_ids.length > 0) {
      setSelectedIds(result.skipped_user_ids);

      setFeedback(
        "Some members couldn't be added because they are no longer eligible contacts or are already group members.",
      );

      return;
    }

    onClose();
  } catch {
    setFeedback("Couldn't add members. Please try again.");
  }
}

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onClick={() => {
        if (!isAdding) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-members-title"
        className="w-full max-w-md rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mb-5 flex items-center justify-between">
          <div>
            <h2
              id="add-members-title"
              className="text-lg font-semibold text-[var(--foreground)]"
            >
              Add members
            </h2>
            <p className="mt-1 text-sm text-[var(--secondary)]">
              Select people to add to this group.
            </p>
          </div>

          <button
            type="button"
            onClick={() => {
              if (!isAdding) onClose();
            }}
            disabled={isAdding}
            aria-label="Close dialog"
            className="rounded-lg px-3 py-2 text-sm text-[var(--secondary)] transition-colors hover:bg-[var(--elevated)]"
          >
            ✕
          </button>
        </div>

        <div className="max-h-80 space-y-2 overflow-y-auto">
          {availableContacts.length > 0 ? (
            availableContacts.map((contact) => {
              const isSelected = selectedIds.includes(contact.id);

              return (
                <label
                  key={contact.id}
                  className="flex cursor-pointer items-center gap-3 rounded-xl p-3 transition-colors hover:bg-[var(--elevated)]"
                >
                  <input
                    type="checkbox"
                    disabled={isAdding}
                    checked={isSelected}
                    onChange={() => handleToggleContact(contact.id)}
                    className="h-4 w-4 accent-[#4BA6C6]"
                  />

                  <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--elevated)] text-sm font-semibold text-[var(--foreground)]">
                    {contact.initials}
                  </div>

                  <span className="text-sm font-medium text-[var(--foreground)]">
                    {contact.name}
                  </span>
                </label>
              );
            })
          ) : (
            <p className="py-8 text-center text-sm text-[var(--secondary)]">
              Everyone in your contacts is already in this group.
            </p>
          )}
        </div>

        <div className="mt-5 flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            disabled={isAdding}
            className="rounded-lg px-4 py-2 text-sm text-[var(--secondary)] transition-colors hover:bg-[var(--elevated)]"
          >
            Cancel
          </button>

          <button
            type="button"
            onClick={handleSubmit}
            disabled={selectedIds.length === 0 || isAdding}
            className="rounded-lg bg-[#4BA6C6] px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {isAdding ? "Adding members..." : `Add ${selectedIds.length} members`}
          </button>
        </div>
        {feedback && (
          <p
            role="status"
            className="mt-3 text-sm text-amber-500"
          >
            {feedback}
          </p>
        )}
      </section>
    </div>
  );
}
