import {
  Send,
  Paperclip,
  Image as ImageIcon,
  Mic,
  X,
  Save,
  File as FileIcon,
  FileText,
  FileSpreadsheet,
  Film,
  Music,
  Play,
  Pause,
  Square,
  Smile,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import type { Message } from "@/data/messages";

type MessageComposerProps = {
  onSend: (
  text: string,
  files: File[],
  onUploadProgress: (fileIndex: number, percentage: number) => void,
  ) => Promise<void>;
  disabled?: boolean;
  replyingTo?: Message | null;
  onCancelReply?: () => void;
  contactName: string;
  editingMessage?: Message | null;
  onSaveEdit: (messageId: string, newText: string) => void;
  onCancelEdit: () => void;
  onTypingChange: (isTyping: boolean) => void;
};

const MAX_FILE_SIZE = 50 * 1024 * 1024;

const ALLOWED_FILE_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
  "image/gif",
  "video/mp4",
  "video/quicktime",
  "video/webm",
  "audio/mpeg",
  "audio/mp4",
  "audio/ogg",
  "audio/wav",
  "audio/webm",
  "application/pdf",
  "text/plain",
  "text/csv",
  "application/msword",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation",
]);

const ACCEPTED_FILE_TYPES = [...ALLOWED_FILE_TYPES].join(",");

function formatFileSize(size: number) {
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function getFileExtension(name: string) {
  const parts = name.split(".");
  return parts.length > 1 ? parts.pop()!.toUpperCase() : "FILE";
}

function getTypeIcon(type: string) {
  if (type.startsWith("audio/")) return Music;
  if (type.startsWith("video/")) return Film;
  if (type === "application/pdf" || type === "text/plain") return FileText;
  if (type === "text/csv" || type.includes("spreadsheetml")) {
    return FileSpreadsheet;
  }
  return FileIcon;
}

function FilePreviewCard({
  file,
  onRemove,
  progress,
  isSending,
}: {
  file: File;
  onRemove: () => void;
  progress?: number;
  isSending: boolean;
}) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const isImage = file.type.startsWith("image/");
  const isVideo = file.type.startsWith("video/");


  // Create the object URL once per file and release it on cleanup.
  useEffect(() => {
  const url = URL.createObjectURL(file);
  setPreviewUrl(url);

  return () => URL.revokeObjectURL(url);
}, [file]);

  const Icon = getTypeIcon(file.type);

  return (
    <div className="group relative flex w-60 shrink-0 items-center gap-3 rounded-default border border-border bg-surface-elevated p-2 pr-8">
      <div className="relative flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-md bg-surface">
        
      {isImage && previewUrl ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={previewUrl}
          alt={file.name}
          className="size-full object-cover"
        />
      ) : isVideo && previewUrl ? (
        <>
          <video
            src={previewUrl}
            preload="metadata"
            muted
            className="size-full object-cover"
          />
          <span className="absolute inset-0 flex items-center justify-center bg-black/30">
            <Play size={18} className="text-white" fill="white" />
          </span>
        </>
      ) : file.type.startsWith("audio/") && previewUrl ? (
        <audio
          src={previewUrl}
          controls
          className="h-10 w-full"
        />
      ) : (
        <div className="flex flex-col items-center gap-0.5 text-text-secondary">
          <Icon size={22} strokeWidth={1.6} />
          <span className="text-[10px] font-semibold">
            {getFileExtension(file.name)}
          </span>
        </div>
      )}

      </div>

      <div className="min-w-0 flex-1">
        <p
          className="truncate text-sm font-medium text-foreground"
          title={file.name}
        >
          {file.name}
        </p>
        <p className="text-xs text-text-secondary">
          {getFileExtension(file.name)} · {formatFileSize(file.size)}
        </p>
      </div>

      <button
        type="button"
        aria-label={`Remove ${file.name}`}
        onClick={onRemove}
        disabled={isSending}
        className="absolute right-1.5 top-1.5 rounded-full p-1 text-text-secondary transition-colors hover:bg-surface hover:text-foreground"
      >
        <X size={14} />
      </button>
      {isSending && progress !== undefined && (
        <div className="absolute inset-x-2 bottom-0">
          <div className="h-1 overflow-hidden rounded-full bg-border">
            <div
              className="h-full rounded-full bg-accent transition-all duration-200"
              style={{ width: `${progress}%` }}
            />
          </div>
          <p className="mt-1 text-[10px] text-text-secondary">
            Uploading {progress}%
          </p>
        </div>
      )}
    </div>
  );
}

function formatDuration(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;

  return `${String(minutes).padStart(2, "0")}:${String(
    remainingSeconds,
  ).padStart(2, "0")}`;
}

export default function MessageComposer({
  onSend,
  disabled = false,
  onCancelReply,
  replyingTo,
  contactName,
  editingMessage,
  onSaveEdit,
  onCancelEdit,
  onTypingChange,
}: MessageComposerProps) {
  const [draft, setDraft] = useState("");
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const typingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isTypingRef = useRef(false);

  const [isSending, setIsSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<Record<number, number>>({});

  const [isRecording, setIsRecording] = useState(false);
  const [isRecordingPaused, setIsRecordingPaused] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [recordingError, setRecordingError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);


  function handleFileSelection(event: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);

    setFileError(null);

    const invalidFile = files.find(
      (file) =>
        !ALLOWED_FILE_TYPES.has(file.type) ||
        file.size > MAX_FILE_SIZE ||
        file.size === 0,
    );

    if (invalidFile) {
      setFileError(
        `${invalidFile.name} is unsupported, empty, or larger than 50 MB.`,
      );
      event.target.value = "";
      return;
    }

    setSelectedFiles((previous) => {
      const newFiles = files.filter(
        (file) =>
          !previous.some(
            (existing) =>
              existing.name === file.name &&
              existing.size === file.size &&
              existing.lastModified === file.lastModified,
          ),
      );

      return [...previous, ...newFiles];
    });

    event.target.value = "";
  }

  function removeSelectedFile(index: number) {
    setSelectedFiles((previous) =>
      previous.filter((_, fileIndex) => fileIndex !== index),
    );
  }

  function clearSelectedFiles() {
    setSelectedFiles([]);
    setFileError(null);
  }


function releaseMicrophone() {
  mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
  mediaStreamRef.current = null;
}

async function startRecording() {
  if (disabled || isSending || isRecording) return;

  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    setRecordingError("Audio recording is not supported by this browser.");
    return;
  }

  try {
    setRecordingError(null);
    setRecordingSeconds(0);
    audioChunksRef.current = [];

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
    });

    mediaStreamRef.current = stream;

    const supportedTypes = [
      "audio/webm;codecs=opus",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];

    const mimeType = supportedTypes.find((type) =>
      MediaRecorder.isTypeSupported(type),
    );

    const recorder = mimeType
      ? new MediaRecorder(stream, { mimeType })
      : new MediaRecorder(stream);

    mediaRecorderRef.current = recorder;

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        audioChunksRef.current.push(event.data);
      }
    };

    recorder.onerror = () => {
      setRecordingError("Recording failed. Please try again.");
      releaseMicrophone();
      setIsRecording(false);
      setIsRecordingPaused(false);
    };

    recorder.onstop = () => {
      const actualMimeType = recorder.mimeType || mimeType || "audio/webm";
      const baseMimeType = actualMimeType.split(";")[0].trim().toLowerCase();

      const extension = baseMimeType === "audio/ogg"
        ? "ogg"
        : baseMimeType === "audio/mp4"
          ? "m4a"
          : "webm";

      const audioBlob = new Blob(audioChunksRef.current, {
        type: baseMimeType,
      });

      if (audioBlob.size > 0) {
        const audioFile = new File(
          [audioBlob],
          `voice-message-${Date.now()}.${extension}`,
          {
            type: baseMimeType,
          },
        );

        if (audioFile.size > MAX_FILE_SIZE) {
          setRecordingError("Recording exceeds the 50 MB limit.");
        } else {
          setSelectedFiles((previous) => [...previous, audioFile]);
        }
      }

      audioChunksRef.current = [];
      releaseMicrophone();
      setIsRecording(false);
      setIsRecordingPaused(false);
      setRecordingSeconds(0);
    };

    recorder.start(250);
    setIsRecording(true);
    setIsRecordingPaused(false);
  } catch (error) {
    releaseMicrophone();

    setRecordingError(
      error instanceof Error && error.name === "NotAllowedError"
        ? "Microphone permission was denied."
        : "Could not access the microphone. Check your microphone settings.",
    );
  }
}

function pauseRecording() {
  const recorder = mediaRecorderRef.current;

  if (!recorder || recorder.state !== "recording") return;

  recorder.pause();
  setIsRecordingPaused(true);
}

function resumeRecording() {
  const recorder = mediaRecorderRef.current;

  if (!recorder || recorder.state !== "paused") return;

  recorder.resume();
  setIsRecordingPaused(false);
}

function stopRecording() {
  const recorder = mediaRecorderRef.current;

  if (recorder && recorder.state !== "inactive") {
    recorder.stop();
  }
}


  const totalSize = selectedFiles.reduce((sum, file) => sum + file.size, 0);

  const stopTyping = useCallback(() => {
    if (typingTimerRef.current) {
      clearTimeout(typingTimerRef.current);
      typingTimerRef.current = null;
    }

    if (isTypingRef.current) {
      isTypingRef.current = false;
      onTypingChange(false);
    }
  }, [onTypingChange]);

  function handleDraftChange(value: string) {
    if (disabled) return;

    setDraft(value);

    if (editingMessage) return;

    if (!value.trim()) {
      stopTyping();
      return;
    }

    if (!isTypingRef.current) {
      isTypingRef.current = true;
      onTypingChange(true);
    }

    if (typingTimerRef.current) {
      clearTimeout(typingTimerRef.current);
    }

    typingTimerRef.current = setTimeout(stopTyping, 2000);
  }

  // Focus the input when starting a reply.
  useEffect(() => {
    if (replyingTo && !disabled) {
      inputRef.current?.focus();
    }
  }, [replyingTo, disabled]);

  // Load the message text when editing starts.
  useEffect(() => {
    if (editingMessage) {
      setDraft(editingMessage.text);

      if (!disabled) {
        inputRef.current?.focus();
      }
    }
  }, [editingMessage, disabled]);

  async function handleSend() {
  if (disabled || isSending) return;

  const trimmedMessage = draft.trim();

  if (!trimmedMessage && selectedFiles.length === 0) return;

  if (editingMessage) {
    onSaveEdit(editingMessage.id, trimmedMessage);
    setDraft("");
    return;
  }

  setIsSending(true);
  setSendError(null);
  setUploadProgress({});

  try {
    await onSend(trimmedMessage, selectedFiles, (fileIndex, percentage) => {
      setUploadProgress((previous) => ({
        ...previous,
        [fileIndex]: percentage,
      }));
    });

    setDraft("");
    setSelectedFiles([]);
    setFileError(null);
    setUploadProgress({});
  } catch (error) {
    console.error("Failed to send message:", error);

    setSendError(
      error instanceof Error
        ? error.message
        : "Failed to send message. Please try again.",
    );
  } finally {
    setIsSending(false);
  }
}

  function handleCancelEdit() {
    setDraft("");
    onCancelEdit();
  }

  // Stop typing notifications when disabled or when the component unmounts.
  useEffect(() => {
    if (disabled) {
      stopTyping();
    }

    return () => stopTyping();
  }, [disabled, stopTyping]);

  
  useEffect(() => {
  if (!isRecording || isRecordingPaused) return;

  const interval = window.setInterval(() => {
    setRecordingSeconds((previous) => previous + 1);
  }, 1000);

  return () => window.clearInterval(interval);
}, [isRecording, isRecordingPaused]);

useEffect(() => {
  return () => {
    const recorder = mediaRecorderRef.current;

    if (recorder && recorder.state !== "inactive") {
      recorder.ondataavailable = null;
      recorder.onstop = null;
      recorder.stop();
    }

    releaseMicrophone();
  };
}, []);

  const disabledControlClass =
    "disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <form
      className="flex shrink-0 flex-col gap-2 border-t border-border p-3"
      onSubmit={(event) => {
        event.preventDefault();
        void handleSend();
      }}
    >
      <input
        ref={fileInputRef}
        type="file"
        accept={ACCEPTED_FILE_TYPES}
        multiple
        className="hidden"
        onChange={handleFileSelection}
      />

      <input
        ref={imageInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/gif"
        multiple
        className="hidden"
        onChange={handleFileSelection}
      />

      {/* Editing banner */}
      {editingMessage && (
        <div className="mb-2 flex items-center justify-between rounded-lg border border-border bg-surface-elevated px-3 py-2">
          <div className="flex flex-col">
            <span className="text-sm font-medium text-foreground">
              Editing message
            </span>

            <span className="text-xs text-text-secondary">
              Make your changes and save them.
            </span>
          </div>

          <button
            type="button"
            onClick={handleCancelEdit}
            className="text-sm text-text-secondary transition-colors hover:text-foreground"
          >
            Cancel
          </button>
        </div>
      )}

      {/* Reply preview */}
      {replyingTo && (
        <div className="flex items-center gap-3 rounded-default border border-border bg-surface-elevated p-3">
          <div className="h-10 w-1 shrink-0 rounded-full bg-accent" />

          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold text-accent">
              Replying to{" "}
              {replyingTo.sender === "me" ? "yourself" : contactName}
            </p>

            <p className="truncate text-sm text-text-secondary">
              {replyingTo.text}
            </p>
          </div>

          <button
            type="button"
            onClick={onCancelReply}
            aria-label="Cancel reply"
            className="rounded-md p-1.5 text-text-secondary transition-colors hover:bg-surface hover:text-foreground"
          >
            <X size={16} />
          </button>
        </div>
      )}

      {/* Selected file previews */}
      {selectedFiles.length > 0 && (
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between px-1 text-xs text-text-secondary">
            <span>
              {selectedFiles.length}{" "}
              {selectedFiles.length === 1 ? "file" : "files"} ·{" "}
              {formatFileSize(totalSize)}
            </span>

            <button
              type="button"
              onClick={clearSelectedFiles}
              className="transition-colors hover:text-foreground"
            >
              Clear all
            </button>
          </div>

          <div className="flex gap-2 overflow-x-auto pb-1">
            {selectedFiles.map((file, index) => (
              <FilePreviewCard
              key={`${file.name}-${file.size}-${file.lastModified}`}
              file={file}
              progress={uploadProgress[index]}
              isSending={isSending}
              onRemove={() => removeSelectedFile(index)}
            />
            ))}
          </div>
        </div>
      )}

      {fileError && <p className="text-sm text-red-500">{fileError}</p>}
      {sendError && (
        <p role="alert" className="text-sm text-red-500">
          {sendError}
        </p>
      )}
      {recordingError && (
        <p role="alert" className="text-sm text-red-500">
          {recordingError}
        </p>
      )}

      <div className="flex items-end gap-2">
        <div className="flex min-w-0 flex-1 items-end gap-2">
          {/* Attachment and utility controls */}
          <div className="flex items-center gap-1 pb-1">
            <button
              type="button"
              aria-label="Attach a file"
              disabled={disabled || Boolean(editingMessage)}
              onClick={() => fileInputRef.current?.click()}
              className={`flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
            >
              <Paperclip size={19} strokeWidth={1.8} />
            </button>

            <button
              type="button"
              aria-label="Add an image"
              disabled={disabled || Boolean(editingMessage)}
              onClick={() => imageInputRef.current?.click()}
              className={`flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
            >
              <ImageIcon size={19} strokeWidth={1.8} />
            </button>

            <button
            type="button"
            aria-label="Add an emoji"
            disabled={disabled}
            className={`flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
          >
            <Smile size={19} strokeWidth={1.8} />
          </button>
          </div>

          {/* Message input */}
          <label className="flex min-h-12 min-w-0 flex-1 items-center rounded-default border border-border bg-surface px-4 focus-within:border-accent">
            <span className="sr-only">Write a message</span>

            <input
              ref={inputRef}
              type="text"
              placeholder={
                disabled ? "Messaging is disabled" : "Write a message..."
              }
              className="w-full min-w-0 bg-transparent py-3 text-sm text-foreground outline-none placeholder:text-text-secondary disabled:cursor-not-allowed"
              value={draft}
              onChange={(event) => handleDraftChange(event.target.value)}
              disabled={disabled}
            />
          </label>

          
        {/* Voice message controls */}
        {!isRecording ? (
          <button
            type="button"
            aria-label="Record a voice message"
            disabled={disabled || isSending || Boolean(editingMessage)}
            onClick={() => void startRecording()}
            className={`mb-1 flex size-9 shrink-0 items-center justify-center rounded-default text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground ${disabledControlClass}`}
          >
            <Mic size={19} strokeWidth={1.8} />
          </button>
        ) : (
          <div className="mb-1 flex shrink-0 items-center gap-2 rounded-default border border-red-500/30 bg-surface-elevated px-3 py-2">
            <span className="size-2 animate-pulse rounded-full bg-red-500" />

            <span className="min-w-[42px] font-mono text-sm text-foreground">
              {formatDuration(recordingSeconds)}
            </span>

            {isRecordingPaused ? (
              <button
                type="button"
                aria-label="Resume recording"
                onClick={resumeRecording}
                className="text-text-secondary hover:text-foreground"
              >
                <Play size={17} />
              </button>
            ) : (
              <button
                type="button"
                aria-label="Pause recording"
                onClick={pauseRecording}
                className="text-text-secondary hover:text-foreground"
              >
                <Pause size={17} />
              </button>
            )}

            <button
              type="button"
              aria-label="Stop recording"
              onClick={stopRecording}
              className="text-red-500 hover:text-red-400"
            >
              <Square size={16} fill="currentColor" />
            </button>
          </div>
        )}

        </div>

        {/* Send or save */}
        <button
          type="submit"
          disabled={
            disabled ||
            isSending ||
            (!draft.trim() && selectedFiles.length === 0)
          }
          className="flex size-12 shrink-0 items-center justify-center rounded-default bg-accent text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          aria-label={editingMessage ? "Save changes" : "Send message"}
        >
          {editingMessage ? (
            <Save size={18} />
          ) : isSending ? (
            <span className="size-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
          ) : (
            <Send size={18} />
          )}
        </button>
      </div>
    </form>
  );
}