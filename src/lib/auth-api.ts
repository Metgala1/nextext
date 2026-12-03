import { apiRequest } from "@/lib/api-client";

export type VerificationPurpose = "registration" | "login";

export type UserResponse = {
  id: string;
  username: string;
  phone_number: string;
  display_name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type OtpRequestResponse = {
  verification_id: string;
  message: string;
  expires_in_seconds: number;
  development_code?: string;
};

export type OtpConfirmResponse = {
  verified: boolean;
  message: string;
  attempts_remaining: number;
};

// The session token is now stored in an HttpOnly cookie.
// It is deliberately absent from this response type.
export type AuthResponse = {
  expires_at: string;
  user: UserResponse;
};

export type UserProfileUpdate = {
  username?: string;
  display_name?: string | null;
};

export async function requestOtp(
  phoneNumber: string,
  purpose: VerificationPurpose,
) {
  return apiRequest<OtpRequestResponse>("/api/v1/auth/request-otp", {
    method: "POST",
    body: JSON.stringify({
      phone_number: phoneNumber,
      purpose,
    }),
  });
}

export async function confirmOtp(verificationId: string, code: string) {
  return apiRequest<OtpConfirmResponse>("/api/v1/auth/confirm-otp", {
    method: "POST",
    body: JSON.stringify({
      verification_id: verificationId,
      code,
    }),
  });
}

export async function registerUser(
  verificationId: string,
  username: string,
  displayName?: string,
) {
  return apiRequest<UserResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify({
      verification_id: verificationId,
      username,
      display_name: displayName ?? null,
    }),
  });
}

export async function loginUser(verificationId: string) {
  return apiRequest<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({
      verification_id: verificationId,
    }),
  });
}

export async function getCurrentUser() {
  return apiRequest<UserResponse>("/api/v1/auth/me", {
    method: "GET",
  });
}

export async function logoutUser() {
  return apiRequest<void>("/api/v1/auth/logout", {
    method: "POST",
  });
}

export async function updateMyProfile(data: UserProfileUpdate) {
  return apiRequest<UserResponse>("/api/v1/users/me", {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}
