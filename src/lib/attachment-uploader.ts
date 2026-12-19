import type { AttachmentUploadPreparationResponse } from "./attachments-api";

export type AttachmentUploadProgress = {
  bytesUploaded: number;
  bytesTotal: number;
  percentage: number;
};

export function uploadAttachment(
  file: File,
  preparation: AttachmentUploadPreparationResponse,
  onProgress?: (progress: AttachmentUploadProgress) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();

    xhr.open("PUT", preparation.upload_url);
    xhr.setRequestHeader("Content-Type", file.type);

    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable) {
        return;
      }

      onProgress?.({
        bytesUploaded: event.loaded,
        bytesTotal: event.total,
        percentage: Math.round((event.loaded / event.total) * 100),
      });
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve();
        return;
      }

      reject(new Error(`Upload failed (${xhr.status}).`));
    };

    xhr.onerror = () => {
      reject(new Error("Network error while uploading file."));
    };

    xhr.onabort = () => {
      reject(new Error("File upload was cancelled."));
    };

    xhr.send(file);
  });
}
