const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

import { publishApiError } from "./api-error-events";

type ApiErrorResponse = {
  detail?: unknown;
};

function getErrorMessage(detail: unknown): string {
  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (
          typeof item === "object" &&
          item !== null &&
          "msg" in item &&
          typeof item.msg === "string"
        ) {
          return item.msg;
        }

        return null;
      })
      .filter((message): message is string => message !== null);

    if (messages.length > 0) {
      return messages.join(". ");
    }
  }

  if (
    typeof detail === "object" &&
    detail !== null &&
    "msg" in detail &&
    typeof detail.msg === "string"
  ) {
    return detail.msg;
  }

  return "Something went wrong.";
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<T> {
  const { headers, ...requestOptions } = options;

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...requestOptions,

    // Send the HttpOnly session cookie with API requests.
    credentials: "include",

    headers: {
      ...(requestOptions.body ? { "Content-Type": "application/json" } : {}),
      ...headers,
    },
  });

  if (!response.ok) {
    const errorData: ApiErrorResponse = await response.json().catch(() => ({}));

    const message = getErrorMessage(errorData.detail);

    publishApiError({
      message,
      status: response.status,
      endpoint,
      method: requestOptions.method ?? "GET",
    });

    throw new ApiError(message, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}
