"use client";

import { useEffect, useRef, useState } from "react";
import type { CallRecord } from "@/data/call";
import { websocketClient } from "@/lib/websocket/client";
import { getIceServers } from "@/lib/calls-api";

type UseWebRTCCallOptions = {
  call: CallRecord | null;
};

export function useWebRTCCall({ call }: UseWebRTCCallOptions) {
  const peerConnectionRef = useRef<RTCPeerConnection | null>(null);

  const [localStream, setLocalStream] = useState<MediaStream | null>(null);
  const [remoteStream, setRemoteStream] = useState<MediaStream | null>(null);
  const [mediaError, setMediaError] = useState<string | null>(null);

  const [isMuted, setIsMuted] = useState(false);
  const [isCameraEnabled, setIsCameraEnabled] = useState(true);

  useEffect(() => {
    if (!call || call.status !== "ongoing") {
      return;
    }

    const activeCall = call;

    let isCancelled = false;
    let stream: MediaStream | null = null;
    let peerConnection: RTCPeerConnection | null = null;

    let pendingOffer: RTCSessionDescriptionInit | null = null;
    const pendingCandidates: RTCIceCandidateInit[] = [];

    let isProcessingOffer = false;

    async function addPendingCandidates(peer: RTCPeerConnection) {
      if (!peer.remoteDescription) return;

      while (pendingCandidates.length > 0) {
        const candidate = pendingCandidates.shift();

        if (candidate) {
          await peer.addIceCandidate(new RTCIceCandidate(candidate));
        }
      }
    }

    async function processOffer(
      peer: RTCPeerConnection,
      description: RTCSessionDescriptionInit,
    ) {
      if (isProcessingOffer || peer.remoteDescription) return;

      isProcessingOffer = true;

      try {
        await peer.setRemoteDescription(new RTCSessionDescription(description));

        await addPendingCandidates(peer);

        const answer = await peer.createAnswer();
        await peer.setLocalDescription(answer);

        const localDescription = peer.localDescription;

        if (!localDescription?.sdp) {
          throw new Error("Could not create the call answer.");
        }

        const sent = websocketClient.send({
          event: "call.answer",
          call_id: call!.id,
          description: {
            type: "answer",
            sdp: localDescription.sdp,
          },
        });

        if (!sent) {
          throw new Error(
            "Could not send the call answer. Check your connection.",
          );
        }
      } finally {
        isProcessingOffer = false;
      }
    }

    async function startMedia() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error(
            "Your browser does not support microphone and camera access.",
          );
        }

        // Retrieve temporary STUN/TURN configuration from our backend.
        const iceServers = await getIceServers();

        if (isCancelled) return;

        // Request microphone and camera access.
        const media = await navigator.mediaDevices.getUserMedia({
          audio: true,
          video: activeCall.type === "video",
        });

        if (isCancelled) {
          media.getTracks().forEach((track) => track.stop());
          return;
        }

        stream = media;
        setLocalStream(media);
        setMediaError(null);

       const peer = new RTCPeerConnection({
         iceServers: [
           {
             urls: "stun:stun.l.google.com:19302",
           },
           ...iceServers,
         ],
       });

        peerConnection = peer;
        peerConnectionRef.current = peer;

        media.getTracks().forEach((track) => {
          peer.addTrack(track, media);
        });

        peer.ontrack = (event) => {
          if (event.streams[0]) {
            setRemoteStream(event.streams[0]);
          }
        };

        peer.onicecandidate = (event) => {
          if (!event.candidate || isCancelled) return;

          const browserCandidate = event.candidate.toJSON();

          const sent = websocketClient.send({
            event: "call.ice_candidate",
            call_id: call!.id,
            candidate: {
              candidate: browserCandidate.candidate ?? "",
              sdpMid: browserCandidate.sdpMid,
              sdpMLineIndex: browserCandidate.sdpMLineIndex,
              usernameFragment: browserCandidate.usernameFragment,
            },
          });

          if (!sent) {
            setMediaError(
              "Connection interrupted. Could not send network information.",
            );
          }
        };

        peer.onconnectionstatechange = () => {
          if (
            peer.connectionState === "failed" ||
            peer.connectionState === "disconnected"
          ) {
            setMediaError(
              "The connection to the other participant was interrupted.",
            );
          }

          if (peer.connectionState === "connected") {
            setMediaError(null);
          }
        };

        if (pendingOffer) {
          const offer = pendingOffer;
          pendingOffer = null;

          await processOffer(peer, offer);
        }

        if (activeCall.direction === "outgoing") {
          const offer = await peer.createOffer();
          await peer.setLocalDescription(offer);

          const localDescription = peer.localDescription;

          if (!localDescription?.sdp) {
            throw new Error("Could not create the call offer.");
          }

          const sent = websocketClient.send({
            event: "call.offer",
            call_id: activeCall.id,
            description: {
              type: "offer",
              sdp: localDescription.sdp,
            },
          });

          if (!sent) {
            throw new Error(
              "Could not send the call offer. Check your connection.",
            );
          }
        }
      } catch (error) {
        if (isCancelled) return;

        setMediaError(
          error instanceof Error
            ? error.message
            : "Could not establish the call connection.",
        );
      }
    }

    const unsubscribe = websocketClient.onEvent((event) => {
      if (event.event === "error") {
        if (
          event.code === "call_participant_disconnected" ||
          event.code === "call_signaling_delivery_failed"
        ) {
          setMediaError(
            "The other participant is not connected. Please try again.",
          );
        }

        return;
      }

      if (!("call_id" in event) || event.call_id !== call.id) {
        return;
      }

      if (event.event === "call.offer") {
        if (call.direction !== "incoming") return;

        const description = event.description;
        const peer = peerConnectionRef.current;

        if (!peer) {
          pendingOffer = description;
          return;
        }

        void processOffer(peer, description).catch((error) => {
          setMediaError(
            error instanceof Error
              ? error.message
              : "Could not process the incoming call offer.",
          );
        });
      }

      if (event.event === "call.answer") {
        if (call.direction !== "outgoing") return;

        const peer = peerConnectionRef.current;

        if (!peer || peer.remoteDescription) return;

        void peer
          .setRemoteDescription(new RTCSessionDescription(event.description))
          .then(() => addPendingCandidates(peer))
          .catch(() => {
            setMediaError("Could not establish the call connection.");
          });
      }

      if (event.event === "call.ice_candidate") {
        const candidate = event.candidate;
        const peer = peerConnectionRef.current;

        if (!peer || !peer.remoteDescription) {
          pendingCandidates.push(candidate);
          return;
        }

        void peer.addIceCandidate(new RTCIceCandidate(candidate)).catch(() => {
          setMediaError("Could not process a network candidate.");
        });
      }
    });

    void startMedia();

    return () => {
      isCancelled = true;
      unsubscribe();

      peerConnection?.close();

      if (peerConnectionRef.current === peerConnection) {
        peerConnectionRef.current = null;
      }

      stream?.getTracks().forEach((track) => track.stop());

      setLocalStream(null);
      setRemoteStream(null);
      setIsMuted(false);
      setIsCameraEnabled(true);
    };
  }, [call?.id, call?.status, call?.type, call?.direction]);

  function toggleMute() {
    if (!localStream) return;

    const nextMuted = !isMuted;

    localStream.getAudioTracks().forEach((track) => {
      track.enabled = !nextMuted;
    });

    setIsMuted(nextMuted);
  }

  function toggleCamera() {
    if (!localStream) return;

    const nextEnabled = !isCameraEnabled;

    localStream.getVideoTracks().forEach((track) => {
      track.enabled = nextEnabled;
    });

    setIsCameraEnabled(nextEnabled);
  }

  return {
    localStream,
    remoteStream,
    mediaError,
    isMuted,
    isCameraEnabled,
    toggleMute,
    toggleCamera,
  };
}
