import { apiRequest } from "./api-client";
import type { AttachmentResponse } from "./messages-api";

export type AttachmentUploadRequest = {
  file_name: string;
  mime_type: string;
  size_bytes: number;
};

export type AttachmentUploadPreparationResponse = {
  attachment: AttachmentResponse;
  upload_url: string;
  bucket: string;
  storage_key: string;
};

export async function prepareAttachmentUpload(
  request: AttachmentUploadRequest,
): Promise<AttachmentUploadPreparationResponse> {
  return apiRequest<AttachmentUploadPreparationResponse>(
    "/api/v1/attachments/uploads",
    {
      method: "POST",
      body: JSON.stringify(request),
    },
  );
}

export async function confirmAttachmentUpload(
  attachmentId: string,
): Promise<AttachmentResponse> {
  return apiRequest<AttachmentResponse>(
    `/api/v1/attachments/uploads/${attachmentId}/confirm`,
    {
      method: "POST",
    },
  );
}
