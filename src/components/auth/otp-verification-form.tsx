
"use client";

import { useState, type FormEvent } from "react";

type OtpVerificationFormProps = {
  onSubmit: (code: string) => Promise<void>;
};

export default function OtpVerificationForm({
  onSubmit,
}: OtpVerificationFormProps) {
  const [code, setCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!/^\d{6}$/.test(code)) {
      setError("Enter the six-digit verification code.");
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      await onSubmit(code);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Verification failed. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="w-full space-y-5">
      <div className="space-y-2">
        <label
          htmlFor="verification-code"
          className="block text-sm font-medium"
        >
          Verification code
        </label>

        <input
          id="verification-code"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          value={code}
          onChange={(event) =>
            setCode(event.target.value.replace(/\D/g, "").slice(0, 6))
          }
          placeholder="000000"
          disabled={isSubmitting}
          className="w-full rounded-[var(--app-radius)] border border-border bg-surface px-4 py-4 text-center text-2xl font-semibold tracking-[0.5em] text-foreground outline-none transition-colors placeholder:text-text-secondary focus:border-accent disabled:opacity-60"
        />
        <p className="text-xs text-text-secondary">
          Enter the six-digit code sent to your phone.
        </p>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={isSubmitting || code.length !== 6}
        className="w-full rounded-[var(--app-radius)] bg-accent px-4 py-3 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isSubmitting ? "Verifying..." : "Verify code"}
      </button>
    </form>
  );
}
