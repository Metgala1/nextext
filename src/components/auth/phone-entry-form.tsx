"use client";

import { useState, type FormEvent } from "react";

type PhoneEntryFormProps = {
  purpose: "registration" | "login";
  onSubmit: (phoneNumber: string) => Promise<void>;
};

export default function PhoneEntryForm({
  purpose,
  onSubmit,
}: PhoneEntryFormProps) {
  const [phoneNumber, setPhoneNumber] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const normalizedPhone = phoneNumber.trim();

    if (!/^\+[1-9]\d{7,14}$/.test(normalizedPhone)) {
      setError("Enter a valid international phone number.");
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      await onSubmit(normalizedPhone);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  const isRegistration = purpose === "registration";

  return (
    <form onSubmit={handleSubmit} className="w-full space-y-5">
      <div className="space-y-2">
        <label
          htmlFor="phone-number"
          className="block text-sm font-medium"
        >
          Phone number
        </label>

        <input
          id="phone-number"
          type="tel"
          autoComplete="tel"
          value={phoneNumber}
          onChange={(event) => setPhoneNumber(event.target.value)}
          placeholder="+237 6XX XXX XXX"
          disabled={isSubmitting}
          className="w-full rounded-[var(--app-radius)] border border-border bg-surface px-4 py-3 text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent disabled:opacity-60"
        />

        <p className="text-xs text-text-secondary">
          Include your country code, for example +237.
        </p>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={isSubmitting || !phoneNumber.trim()}
        className="w-full rounded-[var(--app-radius)] bg-accent px-4 py-3 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isSubmitting
          ? "Please wait..."
          : isRegistration
            ? "Create account"
            : "Continue"}
      </button>
    </form>
  );
}