
"use client";

import type { ConversationParticipant } from "@/data/conversation";
import { useState } from "react";

type CreateGroupDialogProps = {
  contacts: ConversationParticipant[];
  onClose: () => void;
  onCreate: (data: {
    name: string;
    description: string;
    participantIds: string[];
  }) => Promise<void>;
  isCreating: boolean;
};

export default function CreateGroupDialog({
  contacts,
  onClose,
  onCreate,
  isCreating,
}: CreateGroupDialogProps) {
  const [groupName, setGroupName] = useState("");
  const [groupDescription, setGroupDescription] = useState("");
  const [selectedParticipantIds, setSelectedParticipantIds] = useState<
    string[]
  >([]);

  function handleToggleParticipant(participantId: string) {
    setSelectedParticipantIds((previousIds) =>
      previousIds.includes(participantId)
        ? previousIds.filter((id) => id !== participantId)
        : [...previousIds, participantId],
    );
  }

  function handleCreateGroup() {
    const trimmedName = groupName.trim();

    if (!trimmedName || selectedParticipantIds.length === 0) {
      return;
    }

    onCreate({
      name: trimmedName,
      description: groupDescription.trim(),
      participantIds: selectedParticipantIds,
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/60 p-3 sm:p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-group-title"
        className="my-auto flex max-h-[calc(100dvh-1.5rem)] w-full max-w-md flex-col overflow-hidden rounded-2xl border border-border bg-surface p-4 shadow-2xl sm:max-h-[calc(100dvh-2rem)] sm:p-6"
      >
        <div className="mb-5 flex shrink-0 items-center justify-between gap-3 sm:mb-6">
          <div className="min-w-0">
            <h2
              id="create-group-title"
              className="text-lg font-semibold text-foreground"
            >
              New group
            </h2>

            <p className="mt-1 text-sm text-secondary">
              Create a conversation with multiple people.
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="shrink-0 rounded-lg p-2 text-secondary transition-colors hover:bg-elevated hover:text-foreground"
          >
            ✕
          </button>
        </div>

        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain">
          <div>
            <label
              htmlFor="group-name"
              className="mb-2 block text-sm font-medium text-foreground"
            >
              Group name
            </label>

            <input
              id="group-name"
              type="text"
              placeholder="e.g. Weekend Plans"
              maxLength={40}
              value={groupName}
              onChange={(e) => setGroupName(e.target.value)}
              className="w-full rounded-xl border border-border bg-elevated px-3 py-2.5 text-base text-foreground outline-none transition-colors placeholder:text-secondary focus:border-accent sm:text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="group-description"
              className="mb-2 block text-sm font-medium text-foreground"
            >
              Description{" "}
              <span className="font-normal text-secondary">(optional)</span>
            </label>

            <textarea
              id="group-description"
              placeholder="What's this group about?"
              rows={3}
              maxLength={120}
              value={groupDescription}
              onChange={(e) => setGroupDescription(e.target.value)}
              className="w-full resize-none rounded-xl border border-border bg-elevated px-3 py-2.5 text-base text-foreground outline-none transition-colors placeholder:text-secondary focus:border-accent sm:text-sm"
            />
          </div>

          <div>
            <p className="text-sm text-secondary">
              {contacts.length} contacts available
            </p>

            <div className="mt-3 max-h-[min(16rem,35dvh)] space-y-1 overflow-y-auto overscroll-contain">
              {contacts.map((contact) => {
                const isSelected = selectedParticipantIds.includes(contact.id);

                return (
                  <button
                    key={contact.id}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => handleToggleParticipant(contact.id)}
                    className={`flex w-full items-center gap-3 rounded-xl p-3 text-left transition-colors ${
                      isSelected ? "bg-accent/10" : "hover:bg-elevated"
                    }`}
                  >
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-elevated text-sm font-semibold text-foreground">
                      {contact.initials}
                    </div>

                    <span className="min-w-0 flex-1 truncate text-sm font-medium text-foreground">
                      {contact.name}
                    </span>

                    <span
                      className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md border text-xs ${
                        isSelected
                          ? "border-accent bg-accent text-white"
                          : "border-border"
                      }`}
                    >
                      {isSelected ? "✓" : ""}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <div className="mt-4 flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
          <p className="text-sm text-secondary">
            {selectedParticipantIds.length} selected
          </p>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-3 py-2 text-sm font-medium text-secondary transition-colors hover:bg-elevated hover:text-foreground sm:px-4"
            >
              Cancel
            </button>

            <button
              type="button"
              onClick={handleCreateGroup}
              disabled={
                !groupName.trim() ||
                selectedParticipantIds.length === 0 ||
                isCreating
              }
              className="rounded-lg bg-accent px-3 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40 sm:px-4"
            >
              {isCreating ? "Creating..." : "Create group"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
