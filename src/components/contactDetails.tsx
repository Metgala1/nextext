
"use client";

import { useState } from "react";
import { Mail, Phone, UserRound, X, Trash2, LoaderCircle } from "lucide-react";

type ContactDetailsProps = {
  name: string;
  username?: string;
  phoneNumber?: string;
  initials: string;
  onClose: () => void;
  onRemove?: () => Promise<void>;
};

export default function ContactDetails({
  name,
  username,
  phoneNumber,
  initials,
  onClose,
  onRemove,
}: ContactDetailsProps) {
  const [isConfirmingRemoval, setIsConfirmingRemoval] = useState(false);
  const [isRemoving, setIsRemoving] = useState(false);
  const [removeError, setRemoveError] = useState<string | null>(null);

  async function handleRemove() {
    if (!onRemove) return;

    try {
      setIsRemoving(true);
      setRemoveError(null);

      await onRemove();
    } catch (error) {
      setRemoveError(
        error instanceof Error
          ? error.message
          : "Unable to remove this contact.",
      );
    } finally {
      setIsRemoving(false);
    }
  }

  return (
    <aside
      aria-label="Contact details"
      className="flex h-full w-80 shrink-0 flex-col border-l border-border bg-background"
    >
      <header className="flex h-[76px] shrink-0 items-center justify-between border-b border-border px-5">
        <div>
          <h2 className="text-sm font-semibold text-foreground">
            Contact information
          </h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            Profile and details
          </p>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close contact details"
          className="flex size-9 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <X size={18} />
        </button>
      </header>

      <div className="flex flex-col items-center border-b border-border px-5 py-9">
        <div className="relative mb-4 flex size-24 items-center justify-center rounded-full border border-accent/20 bg-accent/10 text-2xl font-semibold tracking-wide text-accent">
          {initials}
        </div>

        <h3 className="max-w-full truncate text-lg font-semibold text-foreground">
          {name}
        </h3>

        <p className="mt-1 truncate text-sm text-foreground">
          {phoneNumber || "Not available"}
        </p>
      </div>

      <div className="flex flex-col gap-4 p-5">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
          Contact details
        </h3>

        <div className="overflow-hidden rounded-xl border border-border bg-surface">
          <div className="flex items-center gap-3 px-4 py-4">
            <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-surface-elevated text-text-secondary">
              <Phone size={17} />
            </div>

            <div className="min-w-0">
              <p className="text-xs text-text-secondary">Phone number</p>
              <p className="mt-1 truncate text-sm text-foreground">
                {phoneNumber || "Not available"}
              </p>
            </div>
          </div>

          <div className="mx-4 border-t border-border" />

          <div className="flex items-center gap-3 px-4 py-4">
            <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-surface-elevated text-text-secondary">
              <Mail size={17} />
            </div>

            <div className="min-w-0">
              <p className="text-xs text-text-secondary">Email address</p>
              <p className="mt-1 text-sm text-text-secondary">
                Not available
              </p>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-auto border-t border-border p-5">
        {onRemove && (
          <div className="mb-5">
            {!isConfirmingRemoval ? (
              <button
                type="button"
                onClick={() => setIsConfirmingRemoval(true)}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-red-500/20 px-4 py-3 text-sm font-medium text-red-500 transition-colors hover:bg-red-500/10"
              >
                <Trash2 size={16} />
                Remove contact
              </button>
            ) : (
              <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4">
                <p className="text-sm font-semibold text-foreground">
                  Remove {name}?
                </p>

                <p className="mt-1 text-xs leading-5 text-text-secondary">
                  This removes the contact from your contact list. It does not
                  delete their NexText account or your conversation history.
                </p>

                {removeError && (
                  <p role="alert" className="mt-3 text-xs text-red-500">
                    {removeError}
                  </p>
                )}

                <div className="mt-4 flex gap-2">
                  <button
                    type="button"
                    disabled={isRemoving}
                    onClick={() => {
                      setIsConfirmingRemoval(false);
                      setRemoveError(null);
                    }}
                    className="flex-1 rounded-lg border border-border px-3 py-2 text-sm text-foreground transition-colors hover:bg-surface-elevated disabled:opacity-50"
                  >
                    Cancel
                  </button>

                  <button
                    type="button"
                    disabled={isRemoving}
                    onClick={handleRemove}
                    className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-red-500 px-3 py-2 text-sm font-medium text-white transition-colors hover:bg-red-600 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {isRemoving ? (
                      <>
                        <LoaderCircle size={15} className="animate-spin" />
                        Removing
                      </>
                    ) : (
                      "Remove"
                    )}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="flex items-start gap-3">
          <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-surface-elevated text-text-secondary">
            <UserRound size={17} />
          </div>

          <div>
            <p className="text-sm font-medium text-foreground">
              Personal information
            </p>
            <p className="mt-1 text-xs leading-5 text-text-secondary">
              More profile information will be available when this contact
              shares it.
            </p>
          </div>
        </div>
      </div>
    </aside>
  );
}
