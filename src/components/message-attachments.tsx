"use client";

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileText,
  ImageOff,
  Pause,
  Play,
  X,
} from "lucide-react";
import type { MessageAttachment } from "@/data/messages";

type MessageAttachmentsProps = {
  attachments: MessageAttachment[];
  isMine: boolean;
};

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  const kilobytes = bytes / 1024;
  if (kilobytes < 1024) return `${kilobytes.toFixed(1)} KB`;

  return `${(kilobytes / 1024).toFixed(1)} MB`;
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return "0:00";

  const rest = Math.floor(seconds % 60).toString().padStart(2, "0");
  return `${Math.floor(seconds / 60)}:${rest}`;
}

function getExtension(fileName: string): string {
  const parts = fileName.split(".");
  return parts.length > 1 ? parts[parts.length - 1].slice(0, 4).toUpperCase() : "FILE";
}

// Translucent surface that works on both your own and received bubbles
function glass(isMine: boolean) {
  return `rounded-2xl border backdrop-blur-xl ${
    isMine ? "border-white/20 bg-black/15" : "border-foreground/10 bg-foreground/5"
  }`;
}

const focusRing = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current";

function Unavailable({ attachment, isMine, failed }: {
  attachment: MessageAttachment;
  isMine: boolean;
  failed: boolean;
}) {
  return (
    <div className={`flex w-64 max-w-full items-center gap-3 p-3 ${glass(isMine)}`}>
      <ImageOff size={22} aria-hidden="true" className="shrink-0 opacity-60" />
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{attachment.fileName}</p>
        <p className="text-xs opacity-70">
          {failed ? "Preview unavailable" : "File not available"} · {formatFileSize(attachment.sizeBytes)}
        </p>
      </div>
    </div>
  );
}

function ImageTile({ attachment, isMine, isGrid, extraCount, onOpen }: {
  attachment: MessageAttachment;
  isMine: boolean;
  isGrid: boolean;
  extraCount: number;
  onOpen: () => void;
}) {
  const [isLoaded, setIsLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  if (!attachment.downloadUrl || failed) {
    return <Unavailable attachment={attachment} isMine={isMine} failed={failed} />;
  }

  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`View ${attachment.fileName}`}
      className={`group relative block overflow-hidden rounded-2xl bg-black/20 ${focusRing} ${
        isGrid ? "aspect-square w-full" : "min-h-32 w-full"
      }`}
    >
      {!isLoaded && <span aria-hidden="true" className="absolute inset-0 animate-pulse bg-foreground/10" />}

      <img
        // A cached image can finish loading before React attaches onLoad
        ref={(node) => {
          if (node?.complete && node.naturalWidth > 0) setIsLoaded(true);
        }}
        src={attachment.downloadUrl}
        alt={attachment.fileName}
        loading="lazy"
        onLoad={() => setIsLoaded(true)}
        onError={() => setFailed(true)}
        className={`block w-full object-cover transition duration-300 group-hover:scale-[1.03] ${
          isGrid ? "h-full" : "max-h-96"
        } ${isLoaded ? "opacity-100" : "opacity-0"}`}
      />

      {extraCount > 0 && (
        <span className="absolute inset-0 flex items-center justify-center bg-black/55 text-2xl font-bold text-white backdrop-blur-sm">
          +{extraCount}
        </span>
      )}
    </button>
  );
}

function Lightbox({ images, index, onChange, onClose }: {
  images: MessageAttachment[];
  index: number;
  onChange: (index: number) => void;
  onClose: () => void;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const image = images[index];
  const count = images.length;

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    return () => previous?.focus();
  }, []);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
      if (event.key === "ArrowRight") onChange((index + 1) % count);
      if (event.key === "ArrowLeft") onChange((index - 1 + count) % count);
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [index, count, onChange, onClose]);

  const control =
    "flex size-11 shrink-0 items-center justify-center rounded-xl border border-white/15 bg-white/10 text-white backdrop-blur-xl hover:bg-white/20 focus-visible:outline-2 focus-visible:outline-white";

  // Portal, so a blurred or transformed bubble can't trap the overlay
  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={image.fileName}
      className="fixed inset-0 z-[120] flex flex-col bg-black/80 p-4 backdrop-blur-2xl"
      onClick={(event) => event.stopPropagation()}
    >
      <div className="flex items-center gap-3 text-white">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">{image.fileName}</p>
          <p className="text-xs text-white/60">
            {formatFileSize(image.sizeBytes)}
            {count > 1 && ` · ${index + 1} of ${count}`}
          </p>
        </div>

        <a
          href={image.downloadUrl ?? undefined}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Open original"
          className={control}
        >
          <ExternalLink size={18} />
        </a>
        <button ref={closeRef} type="button" onClick={onClose} aria-label="Close" className={control}>
          <X size={19} />
        </button>
      </div>

      <div className="flex min-h-0 flex-1 items-center justify-center gap-3 pt-4">
        {count > 1 && (
          <button type="button" aria-label="Previous image" onClick={() => onChange((index - 1 + count) % count)} className={control}>
            <ChevronLeft size={20} />
          </button>
        )}

        <div className="flex h-full min-w-0 flex-1 items-center justify-center">
          <img src={image.downloadUrl ?? undefined} alt={image.fileName} className="max-h-full max-w-full rounded-2xl object-contain" />
        </div>

        {count > 1 && (
          <button type="button" aria-label="Next image" onClick={() => onChange((index + 1) % count)} className={control}>
            <ChevronRight size={20} />
          </button>
        )}
      </div>
    </div>,
    document.body,
  );
}

function AudioPlayer({ attachment, isMine }: { attachment: MessageAttachment; isMine: boolean }) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [failed, setFailed] = useState(false);

  if (!attachment.downloadUrl || failed) {
    return <Unavailable attachment={attachment} isMine={isMine} failed={failed} />;
  }

  function togglePlay() {
    const audio = audioRef.current;
    if (!audio) return;

    if (audio.paused) void audio.play().catch(() => setIsPlaying(false));
    else audio.pause();
  }

  function cycleSpeed() {
    const next = speed === 1 ? 1.5 : speed === 1.5 ? 2 : 1;
    setSpeed(next);
    if (audioRef.current) audioRef.current.playbackRate = next;
  }

  // Some recorded voice notes report no duration until they have played through
  const canSeek = Number.isFinite(duration) && duration > 0;

  return (
    <div className={`flex w-72 max-w-full items-center gap-3 p-3 ${glass(isMine)}`}>
      <audio
        ref={audioRef}
        src={attachment.downloadUrl}
        preload="metadata"
        onPlay={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        onEnded={() => setCurrent(0)}
        onTimeUpdate={(event) => setCurrent(event.currentTarget.currentTime)}
        onDurationChange={(event) => setDuration(event.currentTarget.duration)}
        onError={() => setFailed(true)}
      />

      <button
        type="button"
        onClick={togglePlay}
        aria-label={isPlaying ? "Pause" : "Play"}
        className={`flex size-11 shrink-0 items-center justify-center rounded-full shadow-lg transition active:scale-95 ${focusRing} ${
          isMine ? "bg-white text-[#08161c]" : "bg-accent text-[#08161c]"
        }`}
      >
        {isPlaying ? <Pause size={18} className="fill-current" /> : <Play size={18} className="ml-0.5 fill-current" />}
      </button>

      <div className="min-w-0 flex-1">
        <input
          type="range"
          min={0}
          max={canSeek ? duration : 1}
          step={0.1}
          value={canSeek ? current : 0}
          disabled={!canSeek}
          onChange={(event) => {
            const time = Number(event.target.value);
            setCurrent(time);
            if (audioRef.current) audioRef.current.currentTime = time;
          }}
          aria-label="Seek"
          className="h-1 w-full cursor-pointer accent-current"
        />
        <p className="flex justify-between text-[11px] tabular-nums opacity-70">
          <span>{formatTime(current)}</span>
          <span>{canSeek ? formatTime(duration) : formatFileSize(attachment.sizeBytes)}</span>
        </p>
      </div>

      <button
        type="button"
        onClick={cycleSpeed}
        aria-label={`Playback speed ${speed} times`}
        className={`h-7 w-10 shrink-0 rounded-full bg-current/10 text-[11px] font-bold ${focusRing}`}
      >
        {speed}×
      </button>
    </div>
  );
}

function VideoItem({ attachment, isMine }: { attachment: MessageAttachment; isMine: boolean }) {
  const [failed, setFailed] = useState(false);

  if (!attachment.downloadUrl || failed) {
    return <Unavailable attachment={attachment} isMine={isMine} failed={failed} />;
  }

  return (
    <div className="w-[360px] max-w-full overflow-hidden rounded-2xl bg-black ring-1 ring-white/10">
      <video
        src={attachment.downloadUrl}
        controls
        playsInline
        preload="metadata"
        onError={() => setFailed(true)}
        className="block max-h-96 w-full"
      />
    </div>
  );
}

function DocumentItem({ attachment, isMine }: { attachment: MessageAttachment; isMine: boolean }) {
  if (!attachment.downloadUrl) {
    return <Unavailable attachment={attachment} isMine={isMine} failed={false} />;
  }

  return (
    <a
      href={attachment.downloadUrl}
      target="_blank"
      rel="noopener noreferrer"
      className={`group flex w-72 max-w-full items-center gap-3 p-3 transition hover:brightness-110 ${glass(isMine)} ${focusRing}`}
    >
      <span className="relative flex h-12 w-11 shrink-0 items-center justify-center rounded-xl bg-current/10">
        <FileText size={24} strokeWidth={1.6} aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold">{attachment.fileName}</span>
        <span className="block text-xs opacity-70">
          {getExtension(attachment.fileName)} · {formatFileSize(attachment.sizeBytes)}
        </span>
      </span>
      <Download size={18} aria-hidden="true" className="shrink-0 opacity-60 transition group-hover:opacity-100" />
    </a>
  );
}

export default function MessageAttachments({ attachments, isMine }: MessageAttachmentsProps) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  if (attachments.length === 0) return null;

  // Images are grouped into one gallery; everything else is listed below it
  const images = attachments.filter((item) => item.mediaType === "image");
  const others = attachments.filter((item) => item.mediaType !== "image");
  const viewable = images.filter((item) => item.downloadUrl);
  const isGrid = images.length > 1;

  return (
    <div className="mb-1 flex max-w-full flex-col gap-1.5">
      {images.length > 0 && (
        <div className={`w-[360px] max-w-full ${isGrid ? "grid grid-cols-2 gap-1" : ""}`}>
          {images.slice(0, 4).map((image, position) => (
            <ImageTile
              key={image.id}
              attachment={image}
              isMine={isMine}
              isGrid={isGrid}
              extraCount={position === 3 ? images.length - 4 : 0}
              onOpen={() => setOpenIndex(viewable.indexOf(image))}
            />
          ))}
        </div>
      )}

      {others.map((attachment) => {
        const props = { attachment, isMine };

        if (attachment.mediaType === "video") return <VideoItem key={attachment.id} {...props} />;
        if (attachment.mediaType === "audio") return <AudioPlayer key={attachment.id} {...props} />;
        return <DocumentItem key={attachment.id} {...props} />;
      })}

      {openIndex !== null && viewable[openIndex] && (
        <Lightbox
          images={viewable}
          index={openIndex}
          onChange={setOpenIndex}
          onClose={() => setOpenIndex(null)}
        />
      )}
    </div>
  );
}