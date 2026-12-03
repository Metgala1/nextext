
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/contexts/auth-context";
import Link from "next/link";

import AuthLayout from "@/components/auth/auth-layout";
import PhoneEntryForm from "@/components/auth/phone-entry-form";
import OtpVerificationForm from "@/components/auth/otp-verification-form";
import RegistrationDetailsForm from "@/components/auth/registration-details-form";

import {
  requestOtp,
  confirmOtp,
  registerUser,
} from "@/lib/auth-api";

type RegistrationStep = "phone" | "otp" | "details" | "complete";

export default function RegisterPage() {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();

  const [step, setStep] = useState<RegistrationStep>("phone");
  const [verificationId, setVerificationId] = useState<string | null>(null);
  const [phoneNumber, setPhoneNumber] = useState("");
  const [message, setMessage] = useState("");

  async function handlePhoneSubmit(phone: string) {
    const response = await requestOtp(phone, "registration");

    setPhoneNumber(phone);
    setVerificationId(response.verification_id);
    setStep("otp");

    // Development only: the backend may return the OTP for local testing.
    if (response.development_code) {
      setMessage(`Development code: ${response.development_code}`);
    } else {
      setMessage("A verification code has been sent to your phone.");
    }
  }

  async function handleOtpSubmit(code: string) {
    if (!verificationId) {
      throw new Error("Verification session not found. Please start again.");
    }

    const response = await confirmOtp(verificationId, code);

    if (!response.verified) {
      throw new Error(response.message);
    }

    setMessage("");
    setStep("details");
  }

  async function handleRegistrationSubmit(
    username: string,
    displayName?: string,
  ) {
    if (!verificationId) {
      throw new Error("Verification session not found. Please start again.");
    }

    await registerUser(verificationId, username, displayName);

    setMessage("Your account has been created. You can now sign in.");
    setStep("complete");
  }

  useEffect(() => {
  if (!isLoading && isAuthenticated) {
    router.replace("/");
  }
}, [isLoading, isAuthenticated, router]);

if (isLoading || isAuthenticated) {
  return (
    <AuthLayout
      title="Checking your session"
      description="Please wait while we verify your account."
    >
      <p className="text-center text-sm text-text-secondary">
        Redirecting to your conversations...
      </p>
    </AuthLayout>
  );
}

  return (
    <AuthLayout
      title="Create your NexText account"
      description="Connect with people who matter."
      footer={
        step === "complete" ? (
          <Link href="/login" className="font-medium text-accent hover:underline">
            Go to sign in
          </Link>
        ) : (
          <>
            Already have an account?{" "}
            <Link href="/login" className="font-medium text-accent hover:underline">
              Sign in
            </Link>
          </>
        )
      }
    >
      {step === "phone" && (
        <PhoneEntryForm
          purpose="registration"
          onSubmit={handlePhoneSubmit}
        />
      )}

      {step === "otp" && (
        <div className="space-y-5">
          <p className="text-sm text-text-secondary">
            Verification for {phoneNumber}
          </p>

          {message && (
            <p className="rounded-xl border border-border bg-surface-elevated p-3 text-sm">
              {message}
            </p>
          )}

          <OtpVerificationForm onSubmit={handleOtpSubmit} />

          <button
            type="button"
            onClick={() => {
              setStep("phone");
              setVerificationId(null);
              setMessage("");
            }}
            className="w-full text-sm text-text-secondary hover:text-foreground"
          >
            Use a different phone number
          </button>
        </div>
      )}

      {step === "details" && (
        <RegistrationDetailsForm onSubmit={handleRegistrationSubmit} />
      )}

      {step === "complete" && (
        <div className="space-y-3 text-center">
          <h2 className="text-lg font-semibold">Account created</h2>
          <p className="text-sm text-text-secondary">{message}</p>
        </div>
      )}
    </AuthLayout>
  );
}
