
"use client";

import { useState, type FormEvent } from "react";

type RegistrationDetailsFormProps = {
  onSubmit: (username: string, displayName?: string) => Promise<void>;
};

export default function RegistrationDetailsForm({
  onSubmit,
}: RegistrationDetailsFormProps) {
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const normalizedUsername = username.trim();
    const normalizedDisplayName = displayName.trim();

    if (normalizedUsername.length < 3) {
      setError("Your username must contain at least 3 characters.");
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      await onSubmit(
        normalizedUsername,
        normalizedDisplayName || undefined,
      );
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Account creation failed. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="w-full space-y-5">
      <div className="space-y-2">
        <label htmlFor="username" className="block text-sm font-medium">
          Username
        </label>

        <input
          id="username"
          type="text"
          autoComplete="username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          placeholder="Choose a username"
          disabled={isSubmitting}
          className="w-full rounded-[var(--app-radius)] border border-border bg-surface px-4 py-3 text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent disabled:opacity-60"
        />
      </div>

      <div className="space-y-2">
        <label htmlFor="display-name" className="block text-sm font-medium">
          Display name <span className="font-normal text-text-secondary">(optional)</span>
        </label>

        <input
          id="display-name"
          type="text"
          autoComplete="name"
          value={displayName}
          onChange={(event) => setDisplayName(event.target.value)}
          placeholder="How should people see you?"
          disabled={isSubmitting}
          className="w-full rounded-[var(--app-radius)] border border-border bg-surface px-4 py-3 text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent disabled:opacity-60"
        />
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={isSubmitting || username.trim().length < 3}
        className="w-full rounded-[var(--app-radius)] bg-accent px-4 py-3 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isSubmitting ? "Creating account..." : "Create account"}
      </button>
    </form>
  );
}
