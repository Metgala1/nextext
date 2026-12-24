import { useState } from "react";
import type { MessageAttachment } from "@/data/messages";

type MessageAttachmentsProps = {
  attachments: MessageAttachment[];
  isMine: boolean;
};

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  const kilobytes = bytes / 1024;
  if (kilobytes < 1024) {
    return `${kilobytes.toFixed(1)} KB`;
  }

  return `${(kilobytes / 1024).toFixed(1)} MB`;
}

function DocumentIcon({ className = "" }: { className?: string }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
      <path d="M14 3v5h5" />
      <path d="M9 13h6" />
      <path d="M9 17h6" />
    </svg>
  );
}

function AttachmentItem({
  attachment,
  isMine,
}: {
  attachment: MessageAttachment;
  isMine: boolean;
}) {
  const [mediaFailed, setMediaFailed] = useState(false);

  const fileStyle = isMine ? "bg-black/10" : "bg-surface";

  if (!attachment.downloadUrl || mediaFailed) {
    return (
      <div
        className={`flex min-w-0 items-center gap-3 rounded-[10px] border border-border/50 p-3 ${fileStyle}`}
      >
        <div className="min-w-0 flex-1">
          <p className="text-xs opacity-70">
            {mediaFailed ? "Preview unavailable" : "File not available"}
            {" · "}
            {formatFileSize(attachment.sizeBytes)}
          </p>
        </div>
      </div>
    );
  }

  if (attachment.mediaType === "image") {
    return (
     <div className="w-[360px] max-w-full overflow-hidden rounded-[10px]">
      <img
        src={attachment.downloadUrl}
        alt={attachment.fileName}
        onError={() => setMediaFailed(true)}
        className="block h-auto w-full object-contain"
      />
    </div>
    );
  }

  if (attachment.mediaType === "video") {
    return (
     <div className="max-w-full overflow-hidden rounded-[10px]">
        <video
          src={attachment.downloadUrl}
          controls
          preload="metadata"
          onError={() => setMediaFailed(true)}
          className="max-h-80 max-w-full"
        />
      </div>
    );
  }

  if (attachment.mediaType === "audio") {
    return (
      <div className={`min-w-56 rounded-[10px] p-3 ${fileStyle}`}>
        <audio
          src={attachment.downloadUrl}
          controls
          preload="metadata"
          onError={() => setMediaFailed(true)}
          className="max-w-full"
        />
      </div>
    );
  }

  return (
    <a
      href={attachment.downloadUrl}
      target="_blank"
      rel="noopener noreferrer"
     className={`flex min-w-0 items-center gap-3 rounded-[10px] border border-border/50 p-3 transition-colors duration-[180ms] hover:opacity-80 ${fileStyle}`}
    >
      <DocumentIcon className="h-8 w-8 shrink-0 opacity-80" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">Open document</p>
        <p className="text-xs opacity-70">
          {formatFileSize(attachment.sizeBytes)}
        </p>
      </div>
    </a>
  );
}

export default function MessageAttachments({
  attachments,
  isMine,
}: MessageAttachmentsProps) {
  if (attachments.length === 0) return null;

  return (
    <div className="mb-1 flex max-w-full flex-col gap-1">
      {attachments.map((attachment) => (
        <AttachmentItem
          key={attachment.id}
          attachment={attachment}
          isMine={isMine}
        />
      ))}
    </div>
  );
}