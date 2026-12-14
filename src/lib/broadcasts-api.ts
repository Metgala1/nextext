import { apiRequest } from "./api-client";
import type { BroadcastList } from "@/data/broadcast";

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