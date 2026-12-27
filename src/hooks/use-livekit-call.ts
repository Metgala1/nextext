"use client";

import { useEffect, useRef, useState } from "react";
import { ConnectionState, Room, RoomEvent, Track } from "livekit-client";
import type { Participant, Track as LiveKitTrack } from "livekit-client";

import type { CallType, LiveKitTokenResponse } from "@/data/call";

export type LiveKitCallParticipant = {
  identity: string;
  name: string;
  isLocal: boolean;
  isSpeaking: boolean;
  isMicrophoneEnabled: boolean;
  isCameraEnabled: boolean;
  audioTrack: LiveKitTrack | null;
  videoTrack: LiveKitTrack | null;
};

type UseLiveKitCallOptions = {
  callId: string | null;
  callType: CallType;
  credentials: LiveKitTokenResponse | null;
};

function getParticipantTracks(
  participant: Participant,
): LiveKitCallParticipant {
  const audioPublication = participant.getTrackPublication(
    Track.Source.Microphone,
  );

  const videoPublication = participant.getTrackPublication(Track.Source.Camera);

  return {
    identity: participant.identity,
    name: participant.name || participant.identity,
    isLocal: participant.isLocal,
    isSpeaking: participant.isSpeaking,
    isMicrophoneEnabled: Boolean(audioPublication && !audioPublication.isMuted),
    isCameraEnabled: Boolean(videoPublication && !videoPublication.isMuted),
    audioTrack: audioPublication?.track ?? null,
    videoTrack: videoPublication?.track ?? null,
  };
}

export function useLiveKitCall({
  callId,
  callType,
  credentials,
}: UseLiveKitCallOptions) {
  const roomRef = useRef<Room | null>(null);

  const liveKitUrl = credentials?.url;
  const liveKitToken = credentials?.token;

  const [participants, setParticipants] = useState<LiveKitCallParticipant[]>(
    [],
  );

  const [connectionState, setConnectionState] = useState<ConnectionState>(
    ConnectionState.Disconnected,
  );

  const [mediaError, setMediaError] = useState<string | null>(null);

  const [isMuted, setIsMuted] = useState(false);
  const [isCameraEnabled, setIsCameraEnabled] = useState(callType === "video");

  useEffect(() => {
    if (!callId || !liveKitUrl || !liveKitToken) {
      return;
    }

    const connectionUrl = liveKitUrl;
    const connectionToken = liveKitToken;

    const room = new Room();
    roomRef.current = room;

    let isCancelled = false;

    function refreshParticipants() {
      if (isCancelled) return;

      const currentParticipants = [
        room.localParticipant,
        ...room.remoteParticipants.values(),
      ];

      setParticipants(currentParticipants.map(getParticipantTracks));
    }

    room.on(RoomEvent.ParticipantConnected, refreshParticipants);
    room.on(RoomEvent.ParticipantDisconnected, refreshParticipants);
    room.on(RoomEvent.TrackSubscribed, refreshParticipants);
    room.on(RoomEvent.TrackUnsubscribed, refreshParticipants);
    room.on(RoomEvent.TrackPublished, refreshParticipants);
    room.on(RoomEvent.TrackUnpublished, refreshParticipants);
    room.on(RoomEvent.LocalTrackPublished, refreshParticipants);
    room.on(RoomEvent.LocalTrackUnpublished, refreshParticipants);
    room.on(RoomEvent.TrackMuted, refreshParticipants);
    room.on(RoomEvent.TrackUnmuted, refreshParticipants);
    room.on(RoomEvent.ActiveSpeakersChanged, refreshParticipants);

    room.on(RoomEvent.ConnectionStateChanged, (state) => {
      if (!isCancelled) {
        setConnectionState(state);
      }
    });

    room.on(RoomEvent.Disconnected, () => {
      if (!isCancelled) {
        setConnectionState(ConnectionState.Disconnected);
      }
    });

    async function connect() {
      try {
        setMediaError(null);

        await room.connect(connectionUrl, connectionToken);

        if (isCancelled) {
          await room.disconnect();
          return;
        }

        setConnectionState(room.state);

        await room.localParticipant.setMicrophoneEnabled(true);

        if (callType === "video") {
          await room.localParticipant.setCameraEnabled(true);
        }

        if (isCancelled) {
          await room.disconnect();
          return;
        }

        setIsMuted(false);
        setIsCameraEnabled(callType === "video");

        refreshParticipants();
      } catch (error) {
        if (isCancelled) return;

        setMediaError(
          error instanceof Error
            ? error.message
            : "Could not connect to the group call.",
        );
      }
    }

    void connect();

    return () => {
      isCancelled = true;

      room.removeAllListeners();
      void room.disconnect();

      if (roomRef.current === room) {
        roomRef.current = null;
      }

      setParticipants([]);
      setConnectionState(ConnectionState.Disconnected);
      setIsMuted(false);
      setIsCameraEnabled(callType === "video");
    };
  }, [callId, callType, liveKitUrl, liveKitToken]);

  async function toggleMute() {
    const room = roomRef.current;

    if (!room || room.state !== ConnectionState.Connected) {
      return;
    }

    try {
      const nextEnabled = isMuted;

      await room.localParticipant.setMicrophoneEnabled(nextEnabled);
      setIsMuted(!nextEnabled);
    } catch (error) {
      setMediaError(
        error instanceof Error
          ? error.message
          : "Could not change microphone settings.",
      );
    }
  }

  async function toggleCamera() {
    const room = roomRef.current;

    if (
      !room ||
      room.state !== ConnectionState.Connected ||
      callType !== "video"
    ) {
      return;
    }

    try {
      const nextEnabled = !isCameraEnabled;

      await room.localParticipant.setCameraEnabled(nextEnabled);
      setIsCameraEnabled(nextEnabled);
    } catch (error) {
      setMediaError(
        error instanceof Error
          ? error.message
          : "Could not change camera settings.",
      );
    }
  }

  return {
    participants,
    connectionState,
    mediaError,
    isMuted,
    isCameraEnabled,
    toggleMute,
    toggleCamera,
  };
}
