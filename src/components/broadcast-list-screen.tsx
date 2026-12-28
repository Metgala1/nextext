"use client";

import { useState } from "react";
import { RadioTower, Plus, Search } from "lucide-react";
import type { BroadcastList } from "@/data/broadcast";

type BroadcastListScreenProps = {
  broadcastLists: BroadcastList[];
  onCreateBroadcast: () => void;
  onSelectBroadcast: (broadcastId: string) => void;
};

function pluralize(count: number, word: string) {
  return `${count} ${count === 1 ? word : `${word}s`}`;
}

export default function BroadcastListScreen({
  broadcastLists,
  onCreateBroadcast,
  onSelectBroadcast,
}: BroadcastListScreenProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  const query = searchQuery.trim().toLowerCase();
  const visibleLists = broadcastLists.filter((list) =>
    list.name.toLowerCase().includes(query),
  );

  return (
    <section
      aria-labelledby="broadcasts-heading"
      className="flex h-full min-h-0 w-full shrink-0 flex-col border-r border-border bg-background md:w-[420px]"
    >
      <header className="px-4 pt-6">
        <div className="flex items-center justify-between gap-3 px-2">
          <div>
            <h1 id="broadcasts-heading" className="text-[26px] font-bold leading-tight text-foreground">
              Broadcasts
            </h1>
            <p className="text-[13px] text-text-secondary">
              {pluralize(broadcastLists.length, "list")}
            </p>
          </div>

          <button
            type="button"
            onClick={onCreateBroadcast}
            className="flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-accent px-4 text-sm font-semibold text-[#08161c] hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <Plus size={17} aria-hidden="true" />
            New broadcast
          </button>
        </div>

        <div className="relative my-5">
          <Search
            size={17}
            aria-hidden="true"
            className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-text-secondary"
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search broadcasts"
            aria-label="Search broadcasts"
            className="h-[46px] w-full rounded-xl border border-border bg-surface pl-11 pr-4 text-sm text-foreground outline-none placeholder:text-text-secondary focus:border-accent"
          />
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">
        {visibleLists.length > 0 ? (
          <ul className="space-y-1">
            {visibleLists.map((list) => (
              <li key={list.id}>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedId(list.id);
                    onSelectBroadcast(list.id);
                  }}
                  aria-current={selectedId === list.id ? "true" : undefined}
                  className={`flex w-full items-center gap-3.5 rounded-[14px] p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                    selectedId === list.id ? "bg-accent/20" : "hover:bg-surface"
                  }`}
                >
                  <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-accent/25 text-accent">
                    <RadioTower size={21} aria-hidden="true" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold text-foreground">
                      {list.name}
                    </span>
                    <span className="block text-[13px] text-text-secondary">
                      {pluralize(list.recipientIds.length, "recipient")}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <div className="flex h-full flex-col items-center justify-center px-6 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-full bg-surface text-text-secondary">
              <RadioTower size={26} aria-hidden="true" />
            </div>
            <h2 className="text-base font-semibold text-foreground">
              {broadcastLists.length === 0 ? "No broadcast lists yet" : "No lists found"}
            </h2>
            <p className="mt-2 max-w-xs text-sm text-text-secondary">
              {broadcastLists.length === 0
                ? "Create a list to send the same message privately to several contacts."
                : "Try a different list name."}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}