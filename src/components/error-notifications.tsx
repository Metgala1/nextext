
"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import { AlertCircle, X } from "lucide-react";
import { useErrors, type ApiErrorRecord } from "@/contexts/error-context";

type ErrorNotificationItemProps = {
  error: ApiErrorRecord;
  onDismiss: (id: string) => void;
};

function ErrorNotificationItem({
  error,
  onDismiss,
}: ErrorNotificationItemProps) {
  const [isExiting, setIsExiting] = useState(false);

  const isDismissing = useRef(false);
  const exitTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const dismiss = useCallback(() => {
    if (isDismissing.current) return;

    isDismissing.current = true;
    setIsExiting(true);

    exitTimer.current = setTimeout(() => {
      onDismiss(error.id);
    }, 220);
  }, [error.id, onDismiss]);

  useEffect(() => {
    const timer = setTimeout(dismiss, 5000);

    return () => {
      clearTimeout(timer);

      if (exitTimer.current) {
        clearTimeout(exitTimer.current);
      }
    };
  }, [dismiss]);

  return (
    <div
      className={`error-notification ${isExiting ? "is-exiting" : ""}`}
      role="alert"
    >
      <AlertCircle
        size={19}
        className="error-notification-icon"
      />

      <div className="error-notification-content">
        <p className="error-notification-message">
          {error.message}
        </p>

        <p className="error-notification-meta">
          {error.method} · {error.status} · {error.endpoint}
        </p>
      </div>

      <button
        type="button"
        className="error-notification-dismiss"
        onClick={dismiss}
        aria-label="Dismiss notification"
      >
        <X size={16} />
      </button>
    </div>
  );
}

export default function ErrorNotifications() {
  const { notifications, dismissNotification } = useErrors();

  if (notifications.length === 0) {
    return null;
  }

  return (
    <div
      className="error-notification-container"
      aria-label="Application errors"
    >
      {notifications.map((error) => (
        <ErrorNotificationItem
          key={error.id}
          error={error}
          onDismiss={dismissNotification}
        />
      ))}
    </div>
  );
}
