
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import AuthLayout from "@/components/auth/auth-layout";
import PhoneEntryForm from "@/components/auth/phone-entry-form";
import OtpVerificationForm from "@/components/auth/otp-verification-form";

import { requestOtp, confirmOtp } from "@/lib/auth-api";
import { useAuth } from "@/contexts/auth-context";

type LoginStep = "phone" | "otp";

export default function LoginPage() {
  const router = useRouter();
  const { login, isAuthenticated, isLoading } = useAuth();

  const [step, setStep] = useState<LoginStep>("phone");
  const [verificationId, setVerificationId] = useState<string | null>(null);
  const [phoneNumber, setPhoneNumber] = useState("");
  const [message, setMessage] = useState("");

  async function handlePhoneSubmit(phone: string) {
    const response = await requestOtp(phone, "login");

    setPhoneNumber(phone);
    setVerificationId(response.verification_id);
    setStep("otp");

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

    const result = await confirmOtp(verificationId, code);

    if (!result.verified) {
      throw new Error(result.message);
    }

    await login(verificationId);
    setStep("phone");
    setVerificationId(null);
    setPhoneNumber("");
    setMessage("");

    router.replace("/");
  }

  useEffect(() => {
  if (!isAuthenticated) {
    setStep("phone");
    setVerificationId(null);
    setPhoneNumber("");
    setMessage("");
  }
}, [isAuthenticated]);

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
      title="Welcome back"
      description="Sign in to continue your conversations."
      footer={
        <>
          Don't have an account?{" "}
          <Link
            href="/register"
            className="font-medium text-accent hover:underline"
          >
            Create account
          </Link>
        </>
      }
    >
      {step === "phone" && (
        <PhoneEntryForm purpose="login" onSubmit={handlePhoneSubmit} />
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
    </AuthLayout>
  );
}
