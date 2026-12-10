export type ApiErrorEvent = {
  message: string;
  status: number;
  endpoint: string;
  method: string;
};

type ApiErrorListener = (error: ApiErrorEvent) => void;

const listeners = new Set<ApiErrorListener>();

export function subscribeToApiErrors(listener: ApiErrorListener) {
  listeners.add(listener);

  return () => {
    listeners.delete(listener);
  };
}

export function publishApiError(error: ApiErrorEvent) {
  listeners.forEach((listener) => {
    listener(error);
  });
}
