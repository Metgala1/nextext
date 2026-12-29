"use client";

import { Plus, Image as ImageIcon, Video, Settings2 } from "lucide-react";
import { useState } from "react";
import type { UserStatusGroup } from "@/data/status";
import { hasUnviewedStatus } from "@/lib/status-utils";

type StatusListScreenProps = {
  statusGroups: UserStatusGroup[];
  currentUserId: string;
  onCreateStatus: () => void;
  onSelectStatus: (group: UserStatusGroup) => void;
  onOpenPrivacy: () => void;
};

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

function getAvatarColor(name: string) {
  return AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length];
}

function getLatestStatusTime(group: UserStatusGroup) {
  const latest = group.updates[group.updates.length - 1];

  return new Date(latest.createdAt).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function pluralizeUpdates(count: number) {
  return `${count} ${count === 1 ? "update" : "updates"}`;
}

export default function StatusListScreen({
  statusGroups,
  currentUserId,
  onCreateStatus,
  onSelectStatus,
  onOpenPrivacy,
}: StatusListScreenProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const myStatus = statusGroups.find((group) => group.isCurrentUser);
  const contacts = statusGroups.filter((group) => !group.isCurrentUser);

  const sections = [
    {
      title: "Recent updates",
      groups: contacts.filter((group) => hasUnviewedStatus(group, currentUserId)),
    },
    {
      title: "Viewed updates",
      groups: contacts.filter((group) => !hasUnviewedStatus(group, currentUserId)),
    },
  ].filter((section) => section.groups.length > 0);

  function selectStatus(group: UserStatusGroup) {
    setSelectedId(group.authorId);
    onSelectStatus(group);
  }

  return (
    <div className="flex h-full min-h-0 w-full min-w-0 flex-col border-r border-border bg-background">
      <header className="flex items-center justify-between gap-3 px-6 pt-6">
        <div>
          <h1 className="text-[26px] font-bold leading-tight text-foreground">Status</h1>
          <p className="text-[13px] text-text-secondary">Updates from your contacts</p>
        </div>

        <button
          type="button"
          onClick={onOpenPrivacy}
          aria-label="Status privacy settings"
          className="flex h-11 shrink-0 items-center gap-2 rounded-xl border border-border bg-surface px-4 text-sm font-semibold text-foreground hover:bg-surface-elevated focus-visible:outline-2 focus-visible:outline-accent"
        >
          <Settings2 size={17} aria-hidden="true" />
          Privacy
        </button>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4 pt-5">
        {/* Two sibling buttons: one opens my status, one adds to it */}
        <div
          className={`relative rounded-[14px] ${
            myStatus && selectedId === myStatus.authorId ? "bg-accent/20" : "bg-surface"
          }`}
        >
          <button
            type="button"
            onClick={() => (myStatus ? selectStatus(myStatus) : onCreateStatus())}
            className="flex w-full items-center gap-3.5 rounded-[14px] p-3 text-left focus-visible:outline-2 focus-visible:outline-accent"
          >
            <span
              className={`flex size-11 shrink-0 items-center justify-center rounded-full bg-surface-elevated text-[15px] font-bold text-foreground ${
                myStatus ? "outline-2 outline-offset-[3px] outline-accent" : ""
              }`}
            >
              ME
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-semibold text-foreground">My status</span>
              <span className="block text-[13px] text-text-secondary">
                {myStatus
                  ? `${pluralizeUpdates(myStatus.updates.length)}, tap to view`
                  : "Add a photo or text update"}
              </span>
            </span>
          </button>

          <button
            type="button"
            onClick={onCreateStatus}
            aria-label="Add status"
            className="absolute left-10 top-10 flex size-5 items-center justify-center rounded-full bg-accent text-[#08161c] focus-visible:outline-2 focus-visible:outline-accent"
          >
            <Plus size={14} aria-hidden="true" />
          </button>
        </div>

        {sections.map((section) => (
          <section key={section.title} className="mt-5">
            <h2 className="px-3 pb-1.5 text-[13px] font-semibold text-text-secondary">
              {section.title}
            </h2>

            <ul className="space-y-1">
              {section.groups.map((group) => {
                const unviewed = hasUnviewedStatus(group, currentUserId);
                const latest = group.updates[group.updates.length - 1];

                return (
                  <li key={group.authorId}>
                    <button
                      type="button"
                      onClick={() => selectStatus(group)}
                      aria-current={selectedId === group.authorId ? "true" : undefined}
                      className={`flex w-full items-center gap-3.5 rounded-[14px] p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                        selectedId === group.authorId ? "bg-accent/20" : "hover:bg-surface"
                      }`}
                    >
                      <span
                        className={`flex size-11 shrink-0 items-center justify-center rounded-full text-[15px] font-bold outline-2 outline-offset-[3px] ${
                          unviewed ? "outline-accent" : "outline-text-secondary/40"
                        } ${getAvatarColor(group.authorName)}`}
                      >
                        {group.authorInitials}
                      </span>

                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-semibold text-foreground">
                          {group.authorName}
                        </span>
                        <span className="flex items-center gap-1.5 text-[13px] text-text-secondary">
                          {latest.type === "image" && <ImageIcon size={13} aria-label="Photo" />}
                          {latest.type === "video" && <Video size={13} aria-label="Video" />}
                          {getLatestStatusTime(group)}
                        </span>
                      </span>

                      <span className="text-[13px] text-text-secondary">
                        {pluralizeUpdates(group.updates.length)}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}

        {contacts.length === 0 && (
          <div className="px-4 py-12 text-center">
            <p className="text-sm font-semibold text-foreground">No updates yet</p>
            <p className="mt-2 text-[13px] text-text-secondary">
              When your contacts share updates, they&apos;ll appear here.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}