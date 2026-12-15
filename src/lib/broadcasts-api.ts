import { apiRequest } from "./api-client";
import type { BroadcastList, BroadcastMessage } from "@/data/broadcast";

export type BroadcastListResponse = {
  id: string;
  owner_id: string;
  name: string;
  created_at: string;
  updated_at: string;
};

export type BroadcastListDetailResponse = BroadcastListResponse & {
  recipient_ids: string[];
};

export type BroadcastListCreateResponse = {
  broadcast_list: BroadcastListResponse;
  added_user_ids: string[];
  skipped_user_ids: string[];
};

export type CreateBroadcastListInput = {
  name: string;
  recipientIds: string[];
};

export type BroadcastRecipientsAddResponse = {
  added_user_ids: string[];
  skipped_user_ids: string[];
};

export type BroadcastRecipientsRemoveResponse = {
  removed_user_ids: string[];
};

export type BroadcastSendResponse = {
  send_id: string;
  broadcast_list_id: string;
  delivered_count: number;
  deliveries: {
    recipient_id: string;
    message: {
      id: string;
      content: string | null;
      created_at: string;
    };
  }[];
  skipped_user_ids: string[];
};

export type BroadcastMessageHistoryResponse = {
  messages: {
    id: string;
    broadcast_list_id: string;
    content: string | null;
    created_at: string;
    recipient_ids: string[];
  }[];
};

function mapBroadcastList(
  response: BroadcastListResponse,
  recipientIds: string[] = [],
): BroadcastList {
  return {
    id: response.id,
    name: response.name,
    recipientIds,
    createdAt: response.created_at,
  };
}

export async function getBroadcastLists(): Promise<BroadcastList[]> {
  const response =
    await apiRequest<BroadcastListResponse[]>("/api/v1/broadcasts");

  const detailedLists = await Promise.all(
    response.map((broadcast) =>
      apiRequest<BroadcastListDetailResponse>(
        `/api/v1/broadcasts/${broadcast.id}`,
      ),
    ),
  );

  return detailedLists.map((broadcast) =>
    mapBroadcastList(broadcast, broadcast.recipient_ids),
  );
}

export async function createBroadcastListApi(
  data: CreateBroadcastListInput,
): Promise<{
  broadcast: BroadcastList;
  addedUserIds: string[];
  skippedUserIds: string[];
}> {
  const response = await apiRequest<BroadcastListCreateResponse>(
    "/api/v1/broadcasts",
    {
      method: "POST",
      body: JSON.stringify({
        name: data.name.trim(),
        recipient_ids: data.recipientIds,
      }),
    },
  );

  return {
    broadcast: mapBroadcastList(
      response.broadcast_list,
      response.added_user_ids,
    ),
    addedUserIds: response.added_user_ids,
    skippedUserIds: response.skipped_user_ids,
  };
}

export async function renameBroadcastListApi(
  broadcastId: string,
  name: string,
): Promise<BroadcastListResponse> {
  return apiRequest<BroadcastListResponse>(
    `/api/v1/broadcasts/${broadcastId}`,
    {
      method: "PATCH",
      body: JSON.stringify({
        name: name.trim(),
      }),
    },
  );
}

export async function addBroadcastRecipientsApi(
  broadcastId: string,
  recipientIds: string[],
): Promise<BroadcastRecipientsAddResponse> {
  return apiRequest<BroadcastRecipientsAddResponse>(
    `/api/v1/broadcasts/${broadcastId}/recipients`,
    {
      method: "POST",
      body: JSON.stringify({
        recipient_ids: recipientIds,
      }),
    },
  );
}

export async function removeBroadcastRecipientsApi(
  broadcastId: string,
  recipientIds: string[],
): Promise<BroadcastRecipientsRemoveResponse> {
  return apiRequest<BroadcastRecipientsRemoveResponse>(
    `/api/v1/broadcasts/${broadcastId}/recipients/remove`,
    {
      method: "POST",
      body: JSON.stringify({
        recipient_ids: recipientIds,
      }),
    },
  );
}

export async function deleteBroadcastListApi(
  broadcastId: string,
): Promise<void> {
  await apiRequest<void>(`/api/v1/broadcasts/${broadcastId}`, {
    method: "DELETE",
  });
}

export async function sendBroadcastMessageApi(
  broadcastId: string,
  content: string,
): Promise<BroadcastSendResponse> {
  return apiRequest<BroadcastSendResponse>(
    `/api/v1/broadcasts/${broadcastId}/messages`,
    {
      method: "POST",
      body: JSON.stringify({ content }),
    },
  );
}

export async function getBroadcastMessageHistoryApi(
  broadcastId: string,
): Promise<BroadcastMessage[]> {
  const response = await apiRequest<BroadcastMessageHistoryResponse>(
    `/api/v1/broadcasts/${broadcastId}/messages`,
  );

  return response.messages.map((message) => ({
    id: message.id,
    broadcastId: message.broadcast_list_id,
    text: message.content ?? "",
    timestamp: message.created_at,
    recipientIds: message.recipient_ids,
  }));
}