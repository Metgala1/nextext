
"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Mic,
  MicOff,
  Phone,
  Video,
  VideoOff,
} from "lucide-react";

import type { CallRecord } from "@/data/call";

type ActiveCallScreenProps = {
  call: CallRecord;
  onEnd: (duration: number) => void;
  localStream: MediaStream | null;
  remoteStream: MediaStream | null;
  mediaError: string | null;
  isMuted: boolean;
  isCameraEnabled: boolean;
  onToggleMute: () => void;
  onToggleCamera: () => void;
};

export default function ActiveCallScreen({
  call,
  onEnd,
  localStream,
  remoteStream,
  mediaError,
  isMuted,
  isCameraEnabled,
  onToggleMute,
  onToggleCamera,
}: ActiveCallScreenProps) {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const localVideoRef = useRef<HTMLVideoElement | null>(null);
  const remoteVideoRef = useRef<HTMLVideoElement | null>(null);

  const isVideoCall = call.type === "video";

  useEffect(() => {
    const interval = window.setInterval(() => {
      setElapsedSeconds((seconds) => seconds + 1);
    }, 1000);

    return () => window.clearInterval(interval);
  }, []);

  useEffect(() => {
    if (localVideoRef.current) {
      localVideoRef.current.srcObject = localStream;
    }
  }, [localStream]);

  useEffect(() => {
    if (remoteVideoRef.current) {
      remoteVideoRef.current.srcObject = remoteStream;
    }
  }, [remoteStream]);

  function formatDuration(seconds: number) {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;

    return `${minutes.toString().padStart(2, "0")}:${remainingSeconds
      .toString()
      .padStart(2, "0")}`;
  }

  return (
    <div className="relative flex h-full min-h-0 flex-col items-center justify-between overflow-y-auto bg-background px-6 py-8">
      <header className="flex w-full items-center justify-between">
        <button
          type="button"
          onClick={() => onEnd(elapsedSeconds)}
          aria-label="End call"
          className="flex size-10 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <ArrowLeft size={19} />
        </button>

        <span className="text-sm font-medium text-text-secondary">
          {isVideoCall ? "Video call" : "Voice call"}
        </span>

        <div className="size-10" />
      </header>

      <div className="flex w-full flex-col items-center text-center">
        {isVideoCall ? (
          <div className="relative mb-6 aspect-video w-full max-w-2xl overflow-hidden rounded-2xl border border-border bg-surface-elevated">
            {remoteStream ? (
              <video
                ref={remoteVideoRef}
                autoPlay
                playsInline
                muted
                className="size-full object-cover"
              />
            ) : (
              <div className="flex size-full flex-col items-center justify-center gap-3 text-text-secondary">
                <Video size={32} />
                <span className="text-sm">
                  Waiting for the other participant...
                </span>
              </div>
            )}

            <div className="absolute bottom-3 left-3 rounded-lg bg-black/60 px-3 py-1.5 text-sm text-white">
              {call.participantName}
            </div>

            {localStream && (
              <div className="absolute bottom-3 right-3 aspect-video w-1/4 min-w-24 overflow-hidden rounded-lg border border-white/30 bg-black">
                {isCameraEnabled ? (
                  <video
                    ref={localVideoRef}
                    autoPlay
                    playsInline
                    muted
                    className="size-full object-cover"
                  />
                ) : (
                  <div className="flex size-full items-center justify-center text-white">
                    <VideoOff size={20} />
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <div className="mb-6 flex size-28 items-center justify-center rounded-full bg-surface-elevated text-3xl font-semibold text-foreground">
            {call.participantInitials}
          </div>
        )}

        <h1 className="text-2xl font-semibold text-foreground">
          {call.participantName}
        </h1>

        <p className="mt-3 text-sm text-text-secondary">
          {mediaError
            ? "Connection problem"
            : remoteStream
              ? "Connected"
              : localStream
                ? "Waiting for connection..."
                : "Connecting..."}
        </p>

        {mediaError && (
          <p role="alert" className="mt-2 max-w-md text-sm text-red-500">
            {mediaError}
          </p>
        )}

        <p className="mt-1 font-mono text-sm text-text-secondary">
          {formatDuration(elapsedSeconds)}
        </p>
      </div>

      <div
        className={`flex w-full flex-col gap-8 ${
          isVideoCall ? "max-w-md" : "max-w-sm"
        }`}
      >
        <div
          className={`grid ${
            isVideoCall ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-2"
          } gap-4`}
        >
          <button
            type="button"
            onClick={onToggleMute}
            disabled={!localStream}
            aria-pressed={isMuted}
            className={`flex flex-col items-center gap-3 rounded-xl border border-border p-5 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
              isMuted
                ? "bg-accent text-white"
                : "bg-surface text-foreground hover:bg-surface-elevated"
            }`}
          >
            {isMuted ? <MicOff size={22} /> : <Mic size={22} />}
            <span className="text-sm">
              {isMuted ? "Unmute" : "Mute"}
            </span>
          </button>

          {isVideoCall && (
            <button
              type="button"
              onClick={onToggleCamera}
              disabled={!localStream}
              aria-pressed={!isCameraEnabled}
              className={`flex flex-col items-center gap-3 rounded-xl border border-border p-5 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
                !isCameraEnabled
                  ? "bg-accent text-white"
                  : "bg-surface text-foreground hover:bg-surface-elevated"
              }`}
            >
              {isCameraEnabled ? (
                <Video size={22} />
              ) : (
                <VideoOff size={22} />
              )}
              <span className="text-sm">
                {isCameraEnabled ? "Camera on" : "Camera off"}
              </span>
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={() => onEnd(elapsedSeconds)}
          className="mx-auto flex size-16 items-center justify-center rounded-full bg-red-600 text-white transition-colors hover:bg-red-700"
          aria-label="End call"
        >
          <Phone size={25} className="rotate-[135deg]" />
        </button>
      </div>
    </div>
  );
}
