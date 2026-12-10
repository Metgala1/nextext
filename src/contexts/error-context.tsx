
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
    };

function errorReducer(
  state: ErrorState,
  action: ErrorAction,
): ErrorState {
  switch (action.type) {
    case "ADD_ERROR":
      return {
        errors: [action.payload, ...state.errors].slice(0, 100),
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
      return initialState;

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
};

const ErrorContext = createContext<ErrorContextType | null>(null);

export function ErrorProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(errorReducer, initialState);

  useEffect(() => {
    return subscribeToApiErrors((error) => {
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
  }, []);

  const addError = useCallback((error: ApiErrorRecord) => {
  dispatch({
    type: "ADD_ERROR",
    payload: error,
  });
}, []);

const dismissNotification = useCallback((id: string) => {
  dispatch({
    type: "DISMISS_NOTIFICATION",
    payload: id,
  });
}, []);

const clearErrors = useCallback(() => {
  dispatch({
    type: "CLEAR_ERRORS",
  });
}, []);

  return (
    <ErrorContext.Provider
      value={{
        errors: state.errors,
        notifications: state.notifications,
        addError,
        dismissNotification,
        clearErrors,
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
