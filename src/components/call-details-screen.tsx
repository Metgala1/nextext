
"use client";

import {
  ArrowLeft,
  ArrowDownLeft,
  ArrowUpRight,
  Phone,
  Video,
  X,
  MessageSquare,
} from "lucide-react";
import type { CallRecord } from "@/data/call";

type CallDetailsScreenProps = {
  call: CallRecord;
  /** Calls with the same person. Without it, only the selected call is listed. */
  history?: CallRecord[];
  onClose: () => void;
  onCall: (call: CallRecord) => void;
  onViewConversation: (conversationId: string) => void;
};

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

function getAvatarColor(name: string) {
  return AVATAR_COLORS[
    (name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length
  ];
}

function formatDuration(seconds?: number) {
  if (seconds === undefined) return "Unavailable";

  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;

  return minutes > 0 ? `${minutes} min ${rest} sec` : `${rest} sec`;
}

function formatDateTime(timestamp: string) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return "Unknown date";

  return date.toLocaleString([], {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getStatusLabel(status: CallRecord["status"]) {
  if (status === "missed") return "Missed call";
  if (status === "rejected") return "Rejected call";
  if (status === "cancelled") return "Cancelled call";
  if (status === "ongoing") return "Active call";
  if (status === "ended") return "Completed call";
  return "Ringing";
}

export default function CallDetailsScreen({
  call,
  history,
  onClose,
  onCall,
  onViewConversation,
}: CallDetailsScreenProps) {
  const CallIcon = call.type === "video" ? Video : Phone;
  const rows = history?.length ? history : [call];

  return (
    <div className="relative flex h-full min-h-0 min-w-0 flex-1 flex-col items-center overflow-y-auto bg-background px-5 pb-6 pt-4 lg:px-8 lg:pb-8 lg:pt-24">
      {/* Mobile back navigation */}
      <div className="mb-6 flex w-full items-center lg:hidden">
        <button
          type="button"
          onClick={onClose}
          aria-label="Back to call history"
          className="flex size-10 items-center justify-center rounded-xl text-text-secondary hover:bg-surface hover:text-foreground focus-visible:outline-2 focus-visible:outline-accent"
        >
          <ArrowLeft size={20} aria-hidden="true" />
        </button>

        <h2 className="ml-3 text-base font-semibold text-foreground">
          Call details
        </h2>
      </div>

      {/* Desktop close button */}
      <button
        type="button"
        onClick={onClose}
        aria-label="Close call details"
        className="absolute right-5 top-5 hidden size-10 items-center justify-center rounded-xl text-text-secondary hover:bg-surface hover:text-foreground focus-visible:outline-2 focus-visible:outline-accent lg:flex"
      >
        <X size={18} aria-hidden="true" />
      </button>

      <div
        className={`flex size-[120px] shrink-0 items-center justify-center rounded-full text-[38px] font-bold ${getAvatarColor(call.participantName)}`}
      >
        {call.participantInitials}
      </div>

      <h1 className="mt-5 text-center text-[30px] font-bold leading-tight text-foreground">
        {call.participantName}
      </h1>

      <p className="mt-1 text-[13px] text-text-secondary">
        {getStatusLabel(call.status)}
      </p>

      <div className="mb-9 mt-7 flex flex-wrap justify-center gap-3">
        <button
          type="button"
          onClick={() => onCall(call)}
          className="flex h-11 items-center gap-2 rounded-xl bg-accent px-6 text-sm font-semibold text-[#08161c] hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <CallIcon size={17} aria-hidden="true" />
          {call.type === "video" ? "Video call" : "Voice call"}
        </button>

        <button
          type="button"
          onClick={() => onViewConversation(call.conversationId)}
          className="flex h-11 items-center gap-2 rounded-xl border border-border bg-surface px-6 text-sm font-semibold text-foreground hover:bg-surface-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <MessageSquare size={17} aria-hidden="true" />
          Message
        </button>
      </div>

      <div className="w-full max-w-[520px] shrink-0 rounded-2xl border border-border bg-surface">
        <h2 className="border-b border-border px-5 py-[18px] text-[15px] font-bold text-foreground">
          {history?.length
            ? `Recent calls with ${call.participantName}`
            : "Call information"}
        </h2>

        <ul className="divide-y divide-border">
          {rows.map((item) => {
            const DirectionIcon =
              item.direction === "incoming" ? ArrowDownLeft : ArrowUpRight;
            const isMissed = item.status === "missed";

            return (
              <li
                key={item.id}
                className="flex items-center justify-between gap-4 px-5 py-[18px]"
              >
                <div>
                  <p
                    className={`flex items-center gap-1.5 text-sm ${
                      isMissed ? "text-red-500" : "text-foreground"
                    }`}
                  >
                    <DirectionIcon size={15} aria-hidden="true" />
                    {item.direction === "incoming" ? "Incoming" : "Outgoing"}
                    {item.type === "video" ? " video" : " voice"}
                  </p>

                  <p className="text-[13px] text-text-secondary">
                    {formatDateTime(item.createdAt)}
                  </p>
                </div>

                <span className="text-[13px] text-text-secondary">
                  {isMissed
                    ? "Missed"
                    : item.status === "rejected"
                      ? "Rejected"
                      : formatDuration(item.duration)}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
