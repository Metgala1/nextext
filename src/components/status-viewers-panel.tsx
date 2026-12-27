
"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, Eye } from "lucide-react";
import type { StatusUpdate } from "@/data/status";
import {
  getStatusViewers,
  type StatusViewerResponse,
} from "@/lib/statuses-api";



type StatusViewersPanelProps = {
  status: StatusUpdate;
  onBack: () => void;
};

export default function StatusViewersPanel({
  status,
  onBack,
}: StatusViewersPanelProps) {
  const [viewers, setViewers] = useState<StatusViewerResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function loadViewers() {
      setIsLoading(true);
      setError(null);

      try {
        const result = await getStatusViewers(status.id);

        if (isMounted) {
          setViewers(result);
        }
      } catch (error) {
        console.error("Failed to load status viewers:", error);

        if (isMounted) {
          setError("Couldn't load viewers. Please try again.");
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    void loadViewers();

    return () => {
      isMounted = false;
    };
  }, [status.id]);

  function formatViewedAt(value: string) {
    return new Intl.DateTimeFormat(undefined, {
      hour: "numeric",
      minute: "2-digit",
      day: "numeric",
      month: "short",
    }).format(new Date(value));
  }

  return (
    <div className="flex h-full min-h-0 flex-col bg-background">
      <header className="flex items-center gap-3 border-b border-border px-5 py-4">
        <button
          type="button"
          onClick={onBack}
          aria-label="Back to status"
          className="rounded-lg p-2 text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <ArrowLeft size={19} />
        </button>

        <div>
          <h2 className="text-sm font-semibold text-foreground">
            Viewed by
          </h2>

          <p className="mt-0.5 text-xs text-text-secondary">
            {isLoading
              ? "Loading viewers..."
              : `${viewers.length} ${
                  viewers.length === 1 ? "viewer" : "viewers"
                }`}
          </p>
        </div>
      </header>

      <div className="flex-1 overflow-y-auto p-4">
        {isLoading ? (
          <div className="flex h-full items-center justify-center">
            <p className="text-sm text-text-secondary">
              Loading viewers...
            </p>
          </div>
        ) : error ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <p className="text-sm text-text-secondary">{error}</p>

            <button
              type="button"
              onClick={() => {
                setError(null);
                setIsLoading(true);

                void getStatusViewers(status.id)
                  .then(setViewers)
                  .catch((error) => {
                    console.error(
                      "Failed to reload status viewers:",
                      error
                    );
                    setError("Couldn't load viewers. Please try again.");
                  })
                  .finally(() => setIsLoading(false));
              }}
              className="mt-3 text-sm font-medium text-foreground underline"
            >
              Try again
            </button>
          </div>
        ) : viewers.length > 0 ? (
          <div className="space-y-2">
            {viewers.map((viewer) => {
              const name =
                viewer.display_name?.trim() || viewer.username;

              const initials = name
                .split(/\s+/)
                .filter(Boolean)
                .slice(0, 2)
                .map((part) => part[0])
                .join("")
                .toUpperCase();

              return (
                <div
                  key={viewer.id}
                  className="flex items-center gap-3 rounded-xl px-3 py-3"
                >
                  <div className="flex size-10 items-center justify-center rounded-full bg-surface-elevated text-xs font-semibold text-foreground">
                    {initials || "?"}
                  </div>

                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-foreground">
                      {name}
                    </p>

                    <p className="text-xs text-text-secondary">
                      {formatViewedAt(viewer.viewed_at)}
                    </p>
                  </div>

                  <Eye
                    size={16}
                    className="text-text-secondary"
                  />
                </div>
              );
            })}
          </div>
        ) : (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="flex size-12 items-center justify-center rounded-full bg-surface-elevated">
              <Eye size={21} className="text-text-secondary" />
            </div>

            <p className="mt-4 text-sm font-medium text-foreground">
              No views yet
            </p>

            <p className="mt-1 max-w-xs text-xs text-text-secondary">
              When someone views this update, they'll appear here.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

