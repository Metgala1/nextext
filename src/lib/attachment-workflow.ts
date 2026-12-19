import {
  prepareAttachmentUpload,
  confirmAttachmentUpload,
} from "./attachments-api";

import {
  uploadAttachment,
  type AttachmentUploadProgress,
} from "./attachment-uploader";

export async function uploadAndConfirmAttachment(
  file: File,
  onProgress?: (progress: AttachmentUploadProgress) => void,
) {
  // 1. Ask FastAPI to prepare the upload.
  const preparation = await prepareAttachmentUpload({
    file_name: file.name,
    mime_type: file.type,
    size_bytes: file.size,
  });

  // 2. Upload the actual file directly to Supabase.
  await uploadAttachment(file, preparation, onProgress);

  // 3. Ask FastAPI to verify the uploaded object.
  const attachment = await confirmAttachmentUpload(preparation.attachment.id);

  return attachment;
}
