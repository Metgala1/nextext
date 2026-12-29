"use client";

import { useState } from "react";
import { ArrowLeft, Search, Check, Users, UserX, UserCheck } from "lucide-react";
import type { StatusUpdate } from "@/data/status";
import type { StatusPrivacySettings } from "@/data/status";

type PrivacyContact = {
  id: string;
  name: string;
  initials: string;
};

type StatusPrivacyScreenProps = {
  settings: StatusPrivacySettings;
  contacts: PrivacyContact[];
  getVisibleStatuses: (viewerId: string) => StatusUpdate[];
  onSave: (settings: StatusPrivacySettings) => void;
  onBack: () => void;
};

const privacyOptions = [
  {
    mode: "my-contacts",
    title: "My contacts",
    description: "All your contacts can see your status updates.",
    icon: Users,
  },
  {
    mode: "my-contacts-except",
    title: "My contacts except…",
    description: "Choose people who won't see your status updates.",
    icon: UserX,
  },
  {
    mode: "only-share-with",
    title: "Only share with…",
    description: "Choose exactly who can see your status updates.",
    icon: UserCheck,
  },
] as const;

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

const CARD_CLASS = "divide-y divide-border overflow-hidden rounded-2xl border border-border bg-surface";

export default function StatusPrivacyScreen({
  settings,
  contacts,
  onSave,
  onBack,
  getVisibleStatuses,
}: StatusPrivacyScreenProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [previewContactId, setPreviewContactId] = useState(contacts[0]?.id ?? "");
  const [draftSettings, setDraftSettings] = useState<StatusPrivacySettings>(settings);

  function handleSave() {
    if (
      draftSettings.mode === "only-share-with" &&
      draftSettings.allowedContactIds.length === 0
    ) {
      return;
    }

    onSave(draftSettings);
    onBack();
  }

  function handleContactToggle(contactId: string) {
    const isExclusionMode = draftSettings.mode === "my-contacts-except";

    const selectedIds = isExclusionMode
      ? draftSettings.excludedContactIds
      : draftSettings.allowedContactIds;

    const updatedIds = selectedIds.includes(contactId)
      ? selectedIds.filter((id) => id !== contactId)
      : [...selectedIds, contactId];

    setDraftSettings((previous) => ({
      ...previous,
      excludedContactIds: isExclusionMode ? updatedIds : previous.excludedContactIds,
      allowedContactIds: isExclusionMode ? previous.allowedContactIds : updatedIds,
    }));
  }

  function handleModeChange(mode: StatusPrivacySettings["mode"]) {
    setDraftSettings((previous) => ({ ...previous, mode }));
  }

  const filteredContacts = contacts.filter((contact) =>
    contact.name.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  const selectedContactIds =
    draftSettings.mode === "my-contacts-except"
      ? draftSettings.excludedContactIds
      : draftSettings.allowedContactIds;

  const showContactPicker = draftSettings.mode !== "my-contacts";

  const isInvalid =
    draftSettings.mode === "only-share-with" &&
    draftSettings.allowedContactIds.length === 0;

  const previewContact = contacts.find((contact) => contact.id === previewContactId);
  const visibleStatuses = previewContactId ? getVisibleStatuses(previewContactId) : [];

  return (
    <div className="flex h-full min-h-0 min-w-0 flex-1 flex-col bg-background text-foreground">
      <header className="flex shrink-0 items-center gap-4 border-b border-border px-6 py-5">
        <button
          type="button"
          onClick={onBack}
          aria-label="Go back"
          className="flex size-11 shrink-0 items-center justify-center rounded-xl border border-border bg-surface hover:bg-surface-elevated"
        >
          <ArrowLeft size={19} />
        </button>

        <div>
          <h1 className="text-[22px] font-bold leading-tight">Status privacy</h1>
          <p className="text-[13px] text-text-secondary">Choose who can see your updates</p>
        </div>
      </header>

      <main className="min-h-0 flex-1 overflow-y-auto px-6 py-8">
        <div className="mx-auto w-full max-w-[560px] space-y-8">
          <section>
            <div className={CARD_CLASS}>
              {privacyOptions.map((option) => {
                const Icon = option.icon;
                const selected = draftSettings.mode === option.mode;

                return (
                  <button
                    key={option.mode}
                    type="button"
                    onClick={() => handleModeChange(option.mode)}
                    aria-pressed={selected}
                    className={`flex w-full items-center gap-3.5 px-5 py-4 text-left transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent ${
                      selected ? "bg-accent/15" : "hover:bg-surface-elevated"
                    }`}
                  >
                    <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-accent/15 text-accent">
                      <Icon size={20} />
                    </span>

                    <span className="min-w-0 flex-1">
                      <span className="block font-semibold">{option.title}</span>
                      <span className="block text-[13px] text-text-secondary">{option.description}</span>
                    </span>

                    <span
                      className={`flex size-5 shrink-0 items-center justify-center rounded-full border ${
                        selected ? "border-accent bg-accent" : "border-text-secondary/50"
                      }`}
                    >
                      {selected && <Check size={13} className="text-[#08161c]" />}
                    </span>
                  </button>
                );
              })}
            </div>

            <p className="mt-3 px-1 text-[13px] leading-5 text-text-secondary">
              Your changes apply to future status updates. Previously published updates keep
              their existing audience.
            </p>
          </section>

          {showContactPicker && (
            <section>
              <div className="mb-3 flex items-baseline justify-between px-1">
                <h2 className="text-[15px] font-bold">
                  {draftSettings.mode === "my-contacts-except" ? "Exclude contacts" : "Share with"}
                </h2>
                <p className="text-[13px] text-text-secondary">{selectedContactIds.length} selected</p>
              </div>

              {isInvalid && (
                <p className="mb-3 px-1 text-[13px] text-amber-500">
                  Select at least one contact to share your status.
                </p>
              )}

              <div className="mb-3 flex items-center gap-3 rounded-xl border border-border bg-surface px-4 focus-within:border-accent">
                <Search size={17} className="text-text-secondary" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Search contacts"
                  aria-label="Search contacts"
                  className="h-[46px] min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-text-secondary"
                />
              </div>

              <div className={CARD_CLASS}>
                {filteredContacts.map((contact) => {
                  const selected = selectedContactIds.includes(contact.id);

                  return (
                    <button
                      key={contact.id}
                      type="button"
                      onClick={() => handleContactToggle(contact.id)}
                      aria-pressed={selected}
                      className="flex w-full items-center gap-3.5 px-5 py-3 text-left transition-colors hover:bg-surface-elevated focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent"
                    >
                      <span
                        className={`flex size-11 shrink-0 items-center justify-center rounded-full text-[15px] font-bold ${
                          AVATAR_COLORS[(contact.name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length]
                        }`}
                      >
                        {contact.initials}
                      </span>
                      <span className="min-w-0 flex-1 truncate font-semibold">{contact.name}</span>
                      <span
                        className={`flex size-5 shrink-0 items-center justify-center rounded-md border ${
                          selected ? "border-accent bg-accent" : "border-text-secondary/50"
                        }`}
                      >
                        {selected && <Check size={13} className="text-[#08161c]" />}
                      </span>
                    </button>
                  );
                })}

                {filteredContacts.length === 0 && (
                  <p className="py-8 text-center text-sm text-text-secondary">No contacts found.</p>
                )}
              </div>
            </section>
          )}

          <section>
            <div className="mb-3 px-1">
              <h2 className="text-[15px] font-bold">Status audience preview</h2>
              <p className="text-[13px] text-text-secondary">
                Check which of your published statuses a contact can see.
              </p>
            </div>

            <select
              value={previewContactId}
              onChange={(event) => setPreviewContactId(event.target.value)}
              aria-label="Preview contact"
              className="h-[46px] w-full rounded-xl border border-border bg-surface px-4 text-sm outline-none focus:border-accent"
            >
              {contacts.map((contact) => (
                <option key={contact.id} value={contact.id}>
                  {contact.name}
                </option>
              ))}
            </select>

            {previewContact && (
              <div className={`mt-3 ${CARD_CLASS}`}>
                <div className="flex items-center justify-between gap-3 px-5 py-4">
                  <span className="truncate text-sm font-semibold">{previewContact.name}</span>
                  <span className="shrink-0 rounded-full bg-accent/15 px-3 py-1 text-xs font-semibold text-accent">
                    {visibleStatuses.length} visible
                  </span>
                </div>

                {visibleStatuses.length > 0 ? (
                  visibleStatuses.map((status) => (
                    <div key={status.id} className="px-5 py-4">
                      <p className="text-sm">{status.content || "Media status"}</p>
                      <p className="text-[13px] capitalize text-text-secondary">{status.type} status</p>
                    </div>
                  ))
                ) : (
                  <p className="px-5 py-4 text-[13px] text-text-secondary">
                    This contact cannot see any of your active statuses.
                  </p>
                )}
              </div>
            )}

            {contacts.length === 0 && (
              <p className="mt-3 px-1 text-[13px] text-text-secondary">
                No contacts available for preview.
              </p>
            )}
          </section>
        </div>
      </main>

      <footer className="shrink-0 border-t border-border px-6 py-4">
        <div className="mx-auto flex w-full max-w-[560px] justify-end">
          <button
            type="button"
            onClick={handleSave}
            disabled={isInvalid}
            className="h-11 w-full rounded-xl bg-accent px-6 text-sm font-semibold text-[#08161c] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40 sm:w-auto"
          >
            Save privacy settings
          </button>
        </div>
      </footer>
    </div>
  );
}
