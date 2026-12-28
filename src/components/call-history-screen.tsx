"use client";

import { ArrowDownLeft, ArrowUpRight, Phone, Video, PhoneCall, Search } from "lucide-react";
import { useState } from "react";
import type { CallRecord } from "@/data/call";

type CallFilter = "all" | "missed" | "incoming" | "outgoing";

type CallHistoryScreenProps = {
  calls: CallRecord[];
  isLoading: boolean;
  hasMore: boolean;
  onLoadMore: () => void;
  onCall: (call: CallRecord) => void;
  onViewDetails: (call: CallRecord) => void;
  selectedCallId: string | null;
};

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

// Same name, same colour as on the contacts screen
function getAvatarColor(name: string) {
  return AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length];
}

function formatCallTime(timestamp: string) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return "Unknown time";

  const now = new Date();
  const yesterday = new Date();
  yesterday.setDate(yesterday.getDate() - 1);

  if (date.toDateString() === now.toDateString()) {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  if (date.toDateString() === yesterday.toDateString()) return "Yesterday";

  return date.toLocaleDateString([], { day: "numeric", month: "short" });
}

function formatDuration(seconds?: number) {
  if (seconds === undefined) return "";

  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;

  return minutes > 0 ? `${minutes} min ${rest} sec` : `${rest} sec`;
}

function getCallDateGroup(timestamp: string) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return "Earlier";

  const startOfDay = (value: Date) =>
    new Date(value.getFullYear(), value.getMonth(), value.getDate());

  const days = Math.floor(
    (startOfDay(new Date()).getTime() - startOfDay(date).getTime()) / 86_400_000,
  );

  if (days < 0) return "Upcoming";
  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return "This week";

  return "Earlier";
}

const groupOrder = ["Upcoming", "Today", "Yesterday", "This week", "Earlier"];

const filters = [
  { label: "All", value: "all" },
  { label: "Missed", value: "missed" },
  { label: "Incoming", value: "incoming" },
  { label: "Outgoing", value: "outgoing" },
] as const;

function matchesFilter(call: CallRecord, filter: CallFilter) {
  if (filter === "missed") return call.status === "missed";
  if (filter === "all") return true;
  return call.direction === filter;
}

export default function CallHistoryScreen({
  calls,
  isLoading,
  hasMore,
  onLoadMore,
  onCall,
  onViewDetails,
  selectedCallId,
}: CallHistoryScreenProps) {
  const [activeFilter, setActiveFilter] = useState<CallFilter>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const query = searchQuery.trim().toLowerCase();

  const filteredCalls = calls.filter(
    (call) =>
      call.participantName.toLowerCase().includes(query) &&
      matchesFilter(call, activeFilter),
  );

  const groups = groupOrder
    .map((title) => ({
      title,
      calls: filteredCalls.filter((call) => getCallDateGroup(call.createdAt) === title),
    }))
    .filter((group) => group.calls.length > 0);

  return (
    <div className="flex h-full w-full shrink-0 flex-col border-r border-border bg-background md:w-[420px]">
      <header className="px-6 pt-6">
        <h1 className="text-[26px] font-bold leading-tight text-foreground">Calls</h1>
        <p className="text-[13px] text-text-secondary">Your recent calls</p>
      </header>

      <div className="px-4 pb-4">
        <div className="relative mt-5">
          <Search
            size={17}
            aria-hidden="true"
            className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-text-secondary"
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search call history"
            aria-label="Search call history"
            className="h-[46px] w-full rounded-xl border border-border bg-surface pl-11 pr-4 text-sm text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent"
          />
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {filters.map((filter) => (
            <button
              key={filter.value}
              type="button"
              onClick={() => setActiveFilter(filter.value)}
              aria-pressed={activeFilter === filter.value}
              className={`flex h-9 items-center gap-1.5 rounded-xl border border-border px-2.5 text-[13px] font-semibold text-foreground transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                activeFilter === filter.value ? "bg-accent/20" : "bg-surface hover:bg-surface-elevated"
              }`}
            >
              {filter.label}
              <span className="font-normal tabular-nums text-text-secondary">
                {calls.filter((call) => matchesFilter(call, filter.value)).length}
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">
        {isLoading && calls.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm text-text-secondary" role="status">
            Loading call history...
          </div>
        ) : filteredCalls.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center px-6 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-full bg-surface">
              <PhoneCall size={24} className="text-text-secondary" aria-hidden="true" />
            </div>
            <h2 className="text-base font-semibold text-foreground">
              {calls.length === 0 ? "No calls yet" : "No matching calls"}
            </h2>
            <p className="mt-2 max-w-xs text-sm text-text-secondary">
              {calls.length === 0
                ? "Your voice and video call history will appear here."
                : "No calls match your search or selected filter. Try another search or filter."}
            </p>
          </div>
        ) : (
          groups.map((group) => (
            <section key={group.title} className="mb-4">
              <h2 className="sticky top-0 z-10 bg-background px-3 py-1.5 text-[13px] font-semibold text-text-secondary">
                {group.title}
              </h2>

              <ul className="space-y-1">
                {group.calls.map((call) => {
                  const isMissed = call.status === "missed";
                  const DirectionIcon = call.direction === "incoming" ? ArrowDownLeft : ArrowUpRight;
                  const CallIcon = call.type === "video" ? Video : Phone;

                  return (
                    <li
                      key={call.id}
                      className={`group relative rounded-[14px] transition-colors ${
                        selectedCallId === call.id ? "bg-accent/20" : "hover:bg-surface"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => onViewDetails(call)}
                        aria-label={`View call details for ${call.participantName}`}
                        className="flex w-full items-center gap-3.5 rounded-[14px] p-3 text-left focus-visible:outline-2 focus-visible:outline-accent"
                      >
                        <span
                          className={`flex size-11 shrink-0 items-center justify-center rounded-full text-[15px] font-bold ${getAvatarColor(call.participantName)}`}
                        >
                          {call.participantInitials}
                        </span>

                        <span className="min-w-0 flex-1">
                          <span className={`block truncate font-semibold ${isMissed ? "text-red-500" : "text-foreground"}`}>
                            {call.participantName}
                          </span>
                          <span className="flex items-center gap-1 text-[13px] text-text-secondary">
                            <DirectionIcon size={14} aria-hidden="true" className={isMissed ? "text-red-500" : ""} />
                            {call.direction === "incoming" ? "Incoming" : "Outgoing"},{" "}
                            {isMissed
                              ? "Missed"
                              : call.status === "rejected"
                                ? "Rejected"
                                : formatDuration(call.duration)}
                            {call.type === "video" && <Video size={14} aria-label="Video call" />}
                          </span>
                        </span>

                        {/* Time gives way to the call button on hover (desktop) */}
                        <span className="shrink-0 pr-11 text-[13px] text-text-secondary md:pr-0 md:group-focus-within:opacity-0 md:group-hover:opacity-0">
                          {formatCallTime(call.createdAt)}
                        </span>
                      </button>

                      <button
                        type="button"
                        onClick={() => onCall(call)}
                        aria-label={`Call ${call.participantName}`}
                        className="absolute right-2 top-1/2 flex size-10 -translate-y-1/2 items-center justify-center rounded-xl text-accent hover:bg-surface-elevated focus-visible:outline-2 focus-visible:outline-accent md:opacity-0 md:group-focus-within:opacity-100 md:group-hover:opacity-100"
                      >
                        <CallIcon size={18} aria-hidden="true" />
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        )}

        {calls.length > 0 && hasMore && (
          <div className="flex justify-center pt-2">
            <button
              type="button"
              onClick={onLoadMore}
              disabled={isLoading}
              className="h-11 rounded-xl border border-border bg-surface px-6 text-sm font-semibold text-foreground hover:bg-surface-elevated disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isLoading ? "Loading..." : "Load more"}
            </button>
          </div>
        )}

        {calls.length > 0 && isLoading && (
          <p className="pt-3 text-center text-xs text-text-secondary" role="status">
            Updating call history...
          </p>
        )}
      </div>
    </div>
  );
}