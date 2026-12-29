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

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

const glassCard =
  "rounded-2xl border border-foreground/10 bg-foreground/5 ring-1 ring-inset ring-white/5 backdrop-blur-xl";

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
      className="relative isolate flex h-full w-80 shrink-0 flex-col overflow-y-auto border-l border-foreground/10 bg-surface/50 backdrop-blur-2xl backdrop-saturate-150"
    >
      {/* Soft colour behind the glass, so the effect shows on a plain background */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-72 bg-[radial-gradient(ellipse_at_top,var(--color-accent),transparent_70%)] opacity-25" />

      <header className="flex h-[76px] shrink-0 items-center justify-between border-b border-foreground/10 px-5">
        <div>
          <h2 className="text-[15px] font-bold text-foreground">Contact information</h2>
          <p className="text-xs text-text-secondary">Profile and details</p>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close contact details"
          className="flex size-10 items-center justify-center rounded-xl bg-foreground/5 text-text-secondary transition-colors hover:bg-foreground/10 hover:text-foreground"
        >
          <X size={18} />
        </button>
      </header>

      <div className="flex shrink-0 flex-col items-center px-5 py-7">
        <div
          className={`mb-4 flex size-24 items-center justify-center rounded-full text-3xl font-bold shadow-xl shadow-black/30 ring-4 ring-foreground/10 ${
            AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length]
          }`}
        >
          {initials}
        </div>

        <h3 className="max-w-full truncate text-[22px] font-bold text-foreground">{name}</h3>

        <p className="max-w-full truncate text-[13px] text-text-secondary">
          {phoneNumber || "Not available"}
        </p>
      </div>

      <div className="flex shrink-0 flex-col gap-2 px-4">
        <h3 className="px-2 text-[13px] font-semibold text-text-secondary">Contact details</h3>

        <div className={`divide-y divide-foreground/10 overflow-hidden ${glassCard}`}>
          <div className="flex items-center gap-3 px-4 py-3.5">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent/15 text-accent">
              <Phone size={17} />
            </div>

            <div className="min-w-0">
              <p className="text-xs text-text-secondary">Phone number</p>
              <p className="truncate text-sm text-foreground">{phoneNumber || "Not available"}</p>
            </div>
          </div>

          <div className="flex items-center gap-3 px-4 py-3.5">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent/15 text-accent">
              <Mail size={17} />
            </div>

            <div className="min-w-0">
              <p className="text-xs text-text-secondary">Email address</p>
              <p className="text-sm text-text-secondary">Not available</p>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-auto shrink-0 p-4">
        {onRemove && (
          <div className="mb-4">
            {!isConfirmingRemoval ? (
              <button
                type="button"
                onClick={() => setIsConfirmingRemoval(true)}
                className="flex h-11 w-full items-center justify-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 text-sm font-semibold text-red-500 transition-colors hover:bg-red-500/20"
              >
                <Trash2 size={16} />
                Remove contact
              </button>
            ) : (
              <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-4 backdrop-blur-xl">
                <p className="text-sm font-bold text-foreground">Remove {name}?</p>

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
                    className="h-10 flex-1 rounded-xl border border-foreground/10 bg-foreground/5 text-sm font-semibold text-foreground transition-colors hover:bg-foreground/10 disabled:opacity-50"
                  >
                    Cancel
                  </button>

                  <button
                    type="button"
                    disabled={isRemoving}
                    onClick={handleRemove}
                    className="flex h-10 flex-1 items-center justify-center gap-2 rounded-xl bg-red-500 text-sm font-semibold text-white transition-colors hover:bg-red-600 disabled:cursor-not-allowed disabled:opacity-60"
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

        <div className={`flex items-start gap-3 p-4 ${glassCard}`}>
          <UserRound size={18} className="mt-0.5 shrink-0 text-text-secondary" />

          <div>
            <p className="text-sm font-semibold text-foreground">Personal information</p>
            <p className="text-xs leading-5 text-text-secondary">
              More profile information will be available when this contact
              shares it.
            </p>
          </div>
        </div>
      </div>
    </aside>
  );
}