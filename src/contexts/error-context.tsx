"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useReducer,
  type ReactNode,
} from "react";

import { subscribeToApiErrors } from "@/lib/api-error-events";

export type ApiErrorRecord = {
  id: string;
  message: string;
  status: number;
  endpoint: string;
  method: string;
  timestamp: number;
};

type ErrorState = {
  errors: ApiErrorRecord[];
  notifications: ApiErrorRecord[];
};

const initialState: ErrorState = {
  errors: [],
  notifications: [],
};

type ErrorAction =
  | {
      type: "ADD_ERROR";
      payload: ApiErrorRecord;
    }
  | {
      type: "DISMISS_NOTIFICATION";
      payload: string;
    }
  | {
      type: "CLEAR_ERRORS";
    }
  | {
      type: "CLEAR_NOTIFICATIONS"; // Added for granular control
    };

function errorReducer(
  state: ErrorState,
  action: ErrorAction,
): ErrorState {
  switch (action.type) {
    case "ADD_ERROR":
      return {
        // Keep only the last 100 errors in the log
        errors: [action.payload, ...state.errors].slice(0, 100),
        // Add to active notifications
        notifications: [...state.notifications, action.payload],
      };

    case "DISMISS_NOTIFICATION":
      return {
        ...state,
        notifications: state.notifications.filter(
          (error) => error.id !== action.payload,
        ),
      };

    case "CLEAR_ERRORS":
      // Only clear the log, keep active notifications
      return {
        ...state,
        errors: [],
      };

    case "CLEAR_NOTIFICATIONS":
      // Clear active notifications only
      return {
        ...state,
        notifications: [],
      };

    default:
      return state;
  }
}

type ErrorContextType = {
  errors: ApiErrorRecord[];
  notifications: ApiErrorRecord[];
  addError: (error: ApiErrorRecord) => void;
  dismissNotification: (id: string) => void;
  clearErrors: () => void;
  clearNotifications: () => void; // Added
};

const ErrorContext = createContext<ErrorContextType | null>(null);

export function ErrorProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(errorReducer, initialState);

  // 1. Fix: Ensure cleanup happens to prevent memory leaks
  useEffect(() => {
    const unsubscribe = subscribeToApiErrors((error) => {
      dispatch({
        type: "ADD_ERROR",
        payload: {
          id: crypto.randomUUID(),
          message: error.message,
          status: error.status,
          endpoint: error.endpoint,
          method: error.method,
          timestamp: Date.now(),
        },
      });
    });

    return () => {
      unsubscribe();
    };
  }, []);

  // 2. Fix: Include 'dispatch' in dependencies
  const addError = useCallback((error: ApiErrorRecord) => {
    dispatch({
      type: "ADD_ERROR",
      payload: error,
    });
  }, [dispatch]);

  const dismissNotification = useCallback((id: string) => {
    dispatch({
      type: "DISMISS_NOTIFICATION",
      payload: id,
    });
  }, [dispatch]);

  const clearErrors = useCallback(() => {
    dispatch({
      type: "CLEAR_ERRORS",
    });
  }, [dispatch]);

  const clearNotifications = useCallback(() => {
    dispatch({
      type: "CLEAR_NOTIFICATIONS",
    });
  }, [dispatch]);

  return (
    <ErrorContext.Provider
      value={{
        errors: state.errors,
        notifications: state.notifications,
        addError,
        dismissNotification,
        clearErrors,
        clearNotifications,
      }}
    >
      {children}
    </ErrorContext.Provider>
  );
}

export function useErrors() {
  const context = useContext(ErrorContext);

  if (!context) {
    throw new Error("useErrors must be used within an ErrorProvider");
  }

  return context;
}