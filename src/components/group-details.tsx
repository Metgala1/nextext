import {
  X,
  Users,
  UserPlus,
  UserMinus,
  Pencil,
  LogOut,
  Bell,
  BellOff,
  Camera,
  Search,
} from "lucide-react";
import { useState } from "react";

import type { ConversationParticipant } from "@/data/conversation";

type GroupDetailsProps = {
  name: string;
  initials: string;
  description?: string;
  participants: ConversationParticipant[];
  createdBy: string;
  onClose: () => void;
  onAddMembers: () => void;
  onRemoveMember: (participantId: string) => void;
  onPromoteMember: (participantId: string) => void;
  onEditDescription: () => void;
  onEditPhoto: () => void;
  photoUrl?: string;
  onEditName: () => void;
  onLeaveGroup: () => void;
  isMuted: boolean;
  onToggleMute: () => void;
  currentUserId: string;
  onDemoteMember: (participantId: string) => void;
};

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

function getAvatarColor(value: string) {
  return AVATAR_COLORS[(value.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length];
}

const glassCard =
  "rounded-2xl border border-foreground/10 bg-foreground/5 ring-1 ring-inset ring-white/5 backdrop-blur-xl";
const iconButton =
  "flex size-9 shrink-0 items-center justify-center rounded-xl bg-foreground/5 transition-colors hover:bg-foreground/10 focus-visible:outline-2 focus-visible:outline-accent";
const chipButton =
  "rounded-lg bg-foreground/5 px-2.5 py-1 text-xs font-semibold transition-colors hover:bg-foreground/10 focus-visible:outline-2 focus-visible:outline-accent";

export default function GroupDetails({
  name,
  initials,
  description,
  participants,
  createdBy,
  onClose,
  onAddMembers,
  onRemoveMember,
  onPromoteMember,
  onEditDescription,
  onEditPhoto,
  photoUrl,
  onEditName,
  onLeaveGroup,
  isMuted,
  onToggleMute,
  currentUserId,
  onDemoteMember,
}: GroupDetailsProps) {
  const isCurrentUserAdmin = participants.some(
    (participant) =>
      participant.id === currentUserId && participant.role === "admin",
  );

  const [participantSearch, setParticipantSearch] = useState("");
  const filteredParticipants = participants.filter((participant) =>
    participant.name.toLowerCase().includes(participantSearch.trim().toLowerCase()),
  );

  return (
    <aside
      aria-label="Group details"
      className="relative isolate flex h-full w-80 shrink-0 flex-col border-l border-foreground/10 bg-surface/50 backdrop-blur-2xl backdrop-saturate-150"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-72 bg-[radial-gradient(ellipse_at_top,var(--color-accent),transparent_70%)] opacity-25" />

      <header className="flex h-[76px] shrink-0 items-center justify-between border-b border-foreground/10 px-5">
        <h2 className="text-[15px] font-bold text-foreground">Group details</h2>

        <button type="button" onClick={onClose} aria-label="Close group details" className={`${iconButton} text-text-secondary`}>
          <X size={18} aria-hidden="true" />
        </button>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="flex flex-col items-center px-5 pb-5 pt-7">
          <div className="relative">
            <div
              className={`flex size-24 items-center justify-center overflow-hidden rounded-full text-3xl font-bold shadow-xl shadow-black/30 ring-4 ring-foreground/10 ${getAvatarColor(name)}`}
            >
              {photoUrl ? (
                <img src={photoUrl} alt={`${name} group photo`} className="size-full object-cover" />
              ) : (
                <span>{initials}</span>
              )}
            </div>

            {createdBy === currentUserId && (
              <button
                type="button"
                onClick={onEditPhoto}
                aria-label="Edit photo"
                title="Edit photo"
                className="absolute -bottom-1 -right-1 flex size-9 items-center justify-center rounded-full bg-accent text-[#08161c] shadow-lg hover:opacity-90"
              >
                <Camera size={16} aria-hidden="true" />
              </button>
            )}
          </div>

          <div className="mt-4 flex max-w-full items-center gap-2">
            <h3 className="min-w-0 truncate text-[22px] font-bold text-foreground">{name}</h3>

            {isCurrentUserAdmin && (
              <button type="button" onClick={onEditName} aria-label="Edit group name" title="Edit name" className={`${iconButton} text-accent`}>
                <Pencil size={15} aria-hidden="true" />
              </button>
            )}
          </div>

          <p className="text-[13px] text-text-secondary">
            {participants.length} {participants.length === 1 ? "member" : "members"}
          </p>
        </div>

        <div className="space-y-3 px-4 pb-4">
          <button
            type="button"
            onClick={onToggleMute}
            aria-pressed={isMuted}
            className={`flex h-12 w-full items-center justify-center gap-2 text-sm font-semibold text-foreground transition-colors hover:bg-foreground/10 ${glassCard}`}
          >
            {isMuted ? <Bell size={16} aria-hidden="true" /> : <BellOff size={16} aria-hidden="true" />}
            {isMuted ? "Unmute notifications" : "Mute notifications"}
          </button>

          <section className={`p-4 ${glassCard}`}>
            <div className="mb-1 flex items-center justify-between">
              <h3 className="text-[13px] font-semibold text-text-secondary">Description</h3>

              {isCurrentUserAdmin && (
                <button type="button" onClick={onEditDescription} className={`${chipButton} text-accent`}>
                  Edit
                </button>
              )}
            </div>

            <p className="break-words text-sm leading-6 text-foreground">
              {description || "No group description yet."}
            </p>
          </section>

          <section className={`p-3 ${glassCard}`}>
            <div className="mb-3 flex items-center justify-between px-1">
              <h3 className="flex items-center gap-2 text-[13px] font-semibold text-text-secondary">
                <Users size={14} aria-hidden="true" />
                Members ({participants.length})
              </h3>

              <button type="button" onClick={onAddMembers} aria-label="Add members" title="Add members" className={`${iconButton} text-accent`}>
                <UserPlus size={16} aria-hidden="true" />
              </button>
            </div>

            <div className="relative mb-2">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-text-secondary" />
              <input
                type="text"
                value={participantSearch}
                onChange={(event) => setParticipantSearch(event.target.value)}
                placeholder="Search participants"
                aria-label="Search participants"
                className="h-10 w-full rounded-xl border border-foreground/10 bg-background/40 pl-9 pr-3 text-sm text-foreground outline-none focus:border-accent"
              />
            </div>

            {filteredParticipants.length === 0 && (
              <p className="py-6 text-center text-sm text-text-secondary">No participants found.</p>
            )}

            <ul className="space-y-1">
              {filteredParticipants.map((participant) => {
                const canManage = isCurrentUserAdmin && participant.id !== currentUserId;
                const canPromote = canManage && participant.role === "member";
                const canDemote = canManage && participant.role === "admin" && currentUserId === createdBy;

                return (
                  <li key={participant.id} className="flex items-center gap-3 rounded-xl p-1.5 hover:bg-foreground/5">
                    <span
                      className={`flex size-10 shrink-0 items-center justify-center rounded-full text-[13px] font-bold ${getAvatarColor(participant.name)}`}
                    >
                      {participant.initials}
                    </span>

                    {/* Actions sit under the name, so long names keep their space */}
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-semibold text-foreground">{participant.name}</p>

                      {participant.id === createdBy && (
                        <p className="text-xs text-text-secondary">Group creator</p>
                      )}

                      {(canPromote || canDemote) && (
                        <div className="mt-1">
                          {canPromote && (
                            <button type="button" onClick={() => onPromoteMember(participant.id)} className={`${chipButton} text-accent`}>
                              Make admin
                            </button>
                          )}
                          {canDemote && (
                            <button type="button" onClick={() => onDemoteMember(participant.id)} className={`${chipButton} text-text-secondary`}>
                              Demote
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    {participant.role === "admin" && (
                      <span className="shrink-0 rounded-full bg-accent/15 px-2.5 py-1 text-[11px] font-bold text-accent">
                        Admin
                      </span>
                    )}

                    {canManage && participant.id !== createdBy && (
                      <button
                        type="button"
                        onClick={() => onRemoveMember(participant.id)}
                        aria-label={`Remove ${participant.name}`}
                        title="Remove member"
                        className={`${iconButton} text-red-500`}
                      >
                        <UserMinus size={16} aria-hidden="true" />
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
        </div>
      </div>

      {createdBy !== currentUserId && (
        <div className="shrink-0 border-t border-foreground/10 p-4">
          <button
            type="button"
            onClick={onLeaveGroup}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 text-sm font-semibold text-red-500 transition-colors hover:bg-red-500/20"
          >
            <LogOut size={16} aria-hidden="true" />
            Leave group
          </button>
        </div>
      )}
    </aside>
  );
}