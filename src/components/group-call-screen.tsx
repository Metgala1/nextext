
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
import { ConnectionState } from "livekit-client";

import type { CallApiRecord } from "@/data/call";
import type { LiveKitCallParticipant } from "@/hooks/use-livekit-call";

type GroupCallScreenProps = {
  call: CallApiRecord;
  participants: LiveKitCallParticipant[];
  connectionState: ConnectionState;
  mediaError: string | null;
  isMuted: boolean;
  isCameraEnabled: boolean;
  onToggleMute: () => void;
  onToggleCamera: () => void;
  onLeave: () => void;
};

type ParticipantTileProps = {
  participant: LiveKitCallParticipant;
};

function getInitials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function ParticipantTile({ participant }: ParticipantTileProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const videoElement = videoRef.current;
    const videoTrack = participant.videoTrack;

    if (
      !videoElement ||
      !videoTrack ||
      !participant.isCameraEnabled
    ) {
      return;
    }

    videoTrack.attach(videoElement);

    return () => {
      videoTrack.detach(videoElement);
    };
  }, [participant.videoTrack, participant.isCameraEnabled]);

  useEffect(() => {
    const audioElement = audioRef.current;
    const audioTrack = participant.audioTrack;

    if (participant.isLocal || !audioElement || !audioTrack) {
      return;
    }

    audioTrack.attach(audioElement);

    return () => {
      audioTrack.detach(audioElement);
    };
  }, [participant.audioTrack, participant.isLocal]);

  const hasVideo =
    participant.isCameraEnabled && Boolean(participant.videoTrack);

  return (
    <div
      className={`relative flex aspect-video min-h-0 items-center justify-center overflow-hidden rounded-xl border bg-surface-elevated transition-all duration-200 ${
        participant.isSpeaking
          ? "border-accent ring-2 ring-accent/40"
          : "border-border"
      }`}
    >
      {hasVideo ? (
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted={participant.isLocal}
          className="absolute inset-0 size-full object-cover"
        />
      ) : (
        <div className="flex flex-col items-center gap-3">
          <div
            className={`flex size-20 items-center justify-center rounded-full text-2xl font-semibold text-foreground ${
              participant.isSpeaking
                ? "bg-accent/15"
                : "bg-surface"
            }`}
          >
            {getInitials(participant.isLocal ? "You" : participant.name)}
          </div>

          <span className="text-sm text-text-secondary">
            {participant.isLocal
              ? "Your camera is off"
              : "Camera is off"}
          </span>
        </div>
      )}

      {!participant.isLocal && (
        <audio ref={audioRef} autoPlay />
      )}

      <div className="absolute bottom-3 left-3 flex items-center gap-2 rounded-lg bg-black/65 px-3 py-1.5 text-sm text-white">
        {participant.isSpeaking && (
          <Mic size={14} className="text-green-400" />
        )}

        <span>
          {participant.isLocal ? "You" : participant.name}
        </span>
      </div>

      {!participant.isMicrophoneEnabled && (
        <div
          className="absolute right-3 top-3 flex size-9 items-center justify-center rounded-full bg-black/65 text-white"
          title="Microphone muted"
          aria-label="Microphone muted"
        >
          <MicOff size={17} />
        </div>
      )}
    </div>
  );
}

export default function GroupCallScreen({
  call,
  participants,
  connectionState,
  mediaError,
  isMuted,
  isCameraEnabled,
  onToggleMute,
  onToggleCamera,
  onLeave,
}: GroupCallScreenProps) {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const isVideoCall = call.call_type === "video";
  const isConnected = connectionState === ConnectionState.Connected;

  useEffect(() => {
    const interval = window.setInterval(() => {
      setElapsedSeconds((seconds) => seconds + 1);
    }, 1000);

    return () => window.clearInterval(interval);
  }, []);

  function formatDuration(seconds: number) {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;

    return `${minutes.toString().padStart(2, "0")}:${remainingSeconds
      .toString()
      .padStart(2, "0")}`;
  }

  const connectionLabel = mediaError
    ? "Connection problem"
    : isConnected
      ? "Connected"
      : connectionState === ConnectionState.Connecting
        ? "Connecting..."
        : "Disconnected";

  const participantGridClass =
    participants.length === 1
      ? "mx-auto w-full max-w-3xl grid-cols-1"
      : participants.length === 2
        ? "mx-auto w-full max-w-5xl grid-cols-1 md:grid-cols-2"
        : participants.length === 4
          ? "mx-auto w-full max-w-5xl grid-cols-1 md:grid-cols-2"
          : "grid-cols-1 md:grid-cols-2 xl:grid-cols-3";

  return (
    <div className="flex h-full min-h-0 flex-col overflow-y-auto bg-background px-6 py-6">
      <header className="flex items-center justify-between">
        <button
          type="button"
          onClick={onLeave}
          aria-label="Leave group call"
          className="flex size-10 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <ArrowLeft size={19} />
        </button>

        <div className="text-center">
          <h1 className="text-sm font-semibold text-foreground">
            Group {isVideoCall ? "video" : "voice"} call
          </h1>

          <p className="mt-1 text-xs text-text-secondary">
            {participants.length}{" "}
            {participants.length === 1 ? "participant" : "participants"}
          </p>
        </div>

        <div className="w-10" />
      </header>

      <div className="my-6 flex flex-col items-center gap-2">
        <span className="text-sm text-text-secondary">
          {connectionLabel}
        </span>

        <span className="font-mono text-sm text-text-secondary">
          {formatDuration(elapsedSeconds)}
        </span>

        {mediaError && (
          <p
            role="alert"
            className="mt-2 max-w-md text-center text-sm text-red-500"
          >
            {mediaError}
          </p>
        )}
      </div>

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col justify-center">
        {participants.length > 0 ? (
          <div className={`grid w-full gap-4 ${participantGridClass}`}>
            {participants.map((participant) => (
              <ParticipantTile
                key={participant.identity}
                participant={participant}
              />
            ))}
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center gap-3 py-16 text-text-secondary">
            <div className="flex size-20 items-center justify-center rounded-full bg-surface-elevated">
              <Video size={30} />
            </div>

            <p className="text-sm">
              Waiting for participants...
            </p>
          </div>
        )}
      </main>

      <footer className="mx-auto mt-8 flex w-full max-w-md items-center justify-center gap-5">
        <button
          type="button"
          onClick={onToggleMute}
          disabled={!isConnected}
          aria-pressed={isMuted}
          className={`flex flex-1 flex-col items-center gap-2 rounded-xl border border-border p-4 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
            isMuted
              ? "bg-accent text-white"
              : "bg-surface text-foreground hover:bg-surface-elevated"
          }`}
        >
          {isMuted ? <MicOff size={22} /> : <Mic size={22} />}

          <span className="text-xs">
            {isMuted ? "Unmute" : "Mute"}
          </span>
        </button>

        {isVideoCall && (
          <button
            type="button"
            onClick={onToggleCamera}
            disabled={!isConnected}
            aria-pressed={!isCameraEnabled}
            className={`flex flex-1 flex-col items-center gap-2 rounded-xl border border-border p-4 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
              !isCameraEnabled
                ? "bg-accent text-white"
                : "bg-surface text-foreground hover:bg-surface-elevated"
            }`}
          >
            {isCameraEnabled ? <Video size={22} /> : <VideoOff size={22} />}

            <span className="text-xs">
              {isCameraEnabled ? "Camera on" : "Camera off"}
            </span>
          </button>
        )}

        <button
          type="button"
          onClick={onLeave}
          aria-label="Leave group call"
          className="flex size-16 shrink-0 items-center justify-center rounded-full bg-red-600 text-white transition-colors hover:bg-red-700"
        >
          <Phone size={25} className="rotate-[135deg]" />
        </button>
      </footer>
    </div>
  );
}
