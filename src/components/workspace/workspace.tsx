"use client";

import AppShell from "@/components/app-shell";
import NavigationRail from "@/components/navigation-rail";
import ConversationList from "@/components/conversation-list";
import { MessageSquareText, Pin, X, Video, Phone, ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useState, useRef } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/contexts/auth-context";

import { removeContact } from "@/lib/contacts-api";
import { getMyContacts, type ContactResponse } from "@/lib/contacts-api";

import {
  createOrGetDirectConversation,
  getConversations,
  deleteConversation,
  clearConversation as clearConversationRequest,
  updateConversationMute,
  createGroupConversationApi,
  leaveGroupConversation,
  addGroupMembers,
  getConversationDetails,
  makeAdmin,
  removeGroupMember,
  demoteGroupAdmin,
  updateGroupConversation,
} from "@/lib/conversations-api";

import {
  getBroadcastLists,
  createBroadcastListApi,
  renameBroadcastListApi,
  addBroadcastRecipientsApi,
  removeBroadcastRecipientsApi,
  deleteBroadcastListApi,
  sendBroadcastMessageApi,
  getBroadcastMessageHistoryApi,
} from "@/lib/broadcasts-api";

import { useWebRTCCall } from "@/hooks/use-webrtc-call";
import { useLiveKitCall } from "@/hooks/use-livekit-call";

import {
  createCall,
  getCallHistory,
  acceptCall,
  rejectCall,
  cancelCall,
  endCall,
  createGroupCall,
  getActiveGroupCall,
  joinGroupCall,
  leaveGroupCall,
  getGroupCallLiveKitToken,
  declineGroupCall,
} from "@/lib/calls-api";

import type {
  CallApiRecord,
  CallHistoryApiRecord,
  CallType,
  CallRecord,
  LiveKitTokenResponse,
} from "@/data/call";

import { uploadAndConfirmAttachment } from "@/lib/attachment-workflow";

import { getBlockedUsers, blockUser, unblockUser } from "@/lib/blocks-api";

import {
  sendMessage,
  getConversationMessages,
  editMessage,
  MessageHistoryItem,
  deleteMessage,
  forwardMessage,
  toggleMessageReaction,
  starMessage,
  unstarMessage,
  getPinnedMessages,
  pinMessage,
  unpinMessage,
  type StarredMessageResponse,
  type PinScope,
} from "@/lib/messages-api";

import { websocketClient } from "@/lib/websocket/client";

import { mapApiMessageToUI } from "@/lib/message-mappers";

import {
  getDirectParticipants,
  type Conversation,
  type ConversationParticipant,
} from "@/data/conversation";

import { mapApiConversationToUI } from "@/lib/conversation-mappers";

import BroadcastListScreen from "@/components/broadcast-list-screen";
import CreateBroadcastDialog from "@/components/create-broadcast-dialog";

import { type BroadcastList, type BroadcastMessage } from "@/data/broadcast";

import type { DirectConversation } from "@/data/conversation";

import ActiveCallScreen from "@/components/active-call-screen";
import CallHistoryScreen from "@/components/call-history-screen";

import StatusListScreen from "@/components/status-list-screen";

import {
  getMyStatuses,
  getStatusFeed,
  createStatus,
  recordStatusView,
  deleteStatus,
  replyToStatus,
  reactToStatus,
  removeStatusReaction,
} from "@/lib/statuses-api";

import { mapStatusToUI } from "@/lib/status-mappers";

import { groupStatusUpdates } from "@/lib/status-utils";
import CreateTextStatus from "@/components/create-text-status";
import type {
  StatusUpdate,
  StatusBackground,
  StatusReaction,
  UserStatusGroup,
  StatusPrivacySettings,
} from "@/data/status";

import { sampleUsers } from "@/data/users";

import { canViewStatus } from "@/lib/status-privacy";
import StatusViewer from "@/components/status-viewer";

import ChatHeader from "@/components/chat-header";
import MessageList from "@/components/message-list";
import MessageComposer from "@/components/message-composer";
import MessageLoadingIndicator from "@/components/loaders/message-loading-indicator";
import ContactDetails from "../contactDetails";
import ConfirmationModal from "@/components/confirmation-modal";
import MessageSearch from "@/components/message-search";
import ForwardMessageDialog from "@/components/forward-message-dialog";
import PinnedMessagesPanel from "@/components/pinned-message-panel";
import CreateGroupDialog from "@/components/create-group-dialog";
import NewConversationDialog from "@/components/new-conversation-dialog";
import NewDirectConversationDialog from "@/components/new-direct-conversation";
import GroupDetails from "@/components/group-details";
import AddGroupMembersDialog from "@/components/add-group-members-dialog";
import EditGroupDescriptionDialog from "@/components/edit-group-description-dialog";
import EditGroupPhotoDialog from "@/components/edit-photo-dialog";
import EditGroupNameDialog from "@/components/edit-group-name-dialog";
import BroadcastDetailScreen from "@/components/broadcast-detail-screen";
import RenameBroadcastDialog from "@/components/rename-broadcast-dialog";
import EditBroadcastRecipientsDialog from "@/components/edit-broadcast-recipients-dialog";
import DeleteBroadcastDialog from "@/components/delete-broadcast-dialog";
import StatusPrivacyScreen from "@/components/status-privacy-screen";
import { removeExpiredStatuses } from "@/lib/status-utils";
import IncomingCallScreen from "@/components/incoming-call-screen";
import CallDetailsScreen from "@/components/call-details-screen";
import ContactsScreen from "@/components/contacts-screen";
import SettingsScreen from "@/components/settings-screen";
import WorkSpaceLoader from "../loaders/workspace-loader";
import GroupCallScreen from "@/components/group-call-screen";
import ContactProfile from "@/components/contact-profile";

import { type Message, type MessageStatus } from "@/data/messages";
import StarredMessages from "@/components/starred-messages";

type ConfirmationAction = "clear" | "block" | "unblock" | "delete";
type MessageToForward = {
  message: Message;
  conversationId: string;
};

export default function Workspace() {
  const router = useRouter();
  const pathname = usePathname();

  const routeConversationId =
    pathname.match(/^\/messages\/([^/]+)\/?$/)?.[1] ?? null;

  const routeToNavigationItem: Record<string, string> = {
    "/messages": "Messages",
    "/contacts": "Contacts",
    "/calls": "Calls",
    "/status": "Status",
    "/broadcast": "Broadcast",
    "/starred": "Starred Messages",
    "/settings": "Settings",
  };

  const activeNavigationItem = routeToNavigationItem[pathname] ?? "Messages";

  function navigateToSection(label: string) {
    const routes: Record<string, string> = {
      Messages: "/messages",
      Contacts: "/contacts",
      Calls: "/calls",
      Status: "/status",
      Broadcast: "/broadcast",
      "Starred Messages": "/starred",
      Settings: "/settings",
    };

    const path = routes[label];

    if (path) {
      router.push(path);
    }
  }

  const { user, isAuthenticated, isLoading } = useAuth();

  const currentUser = user ?? {
    id: "",
    name: "",
    initials: "",
  };

  const currentUserId = currentUser.id;
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const conversationsRef = useRef(conversations);
  conversationsRef.current = conversations;
  const [starredMessageResponses, setStarredMessageResponses] = useState<
    StarredMessageResponse[]
  >([]);
  const [isConversationsLoading, setIsConversationsLoading] = useState(true);
  const [conversationsError, setConversationsError] = useState<string | null>(
    null,
  );
  const [selectedDraftContact, setSelectedDraftContact] =
    useState<ContactResponse | null>(null);
  const [onlineUserIds, setOnlineUserIds] = useState<Set<string>>(
    () => new Set(),
  );
  const [reconnectCount, setReconnectCount] = useState(0);
  const [messageHistoryRefreshCount, setMessageHistoryRefreshCount] =
    useState(0);
  const [typingUsersByConversation, setTypingUsersByConversation] = useState<
    Record<string, string[]>
  >({});

  const typingTimeoutsRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(
    new Map(),
  );

  const [selectedConversationId, setSelectedConversationId] = useState<
    string | null
  >(null);

  const selectedConversationIdRef = useRef<string | null>(
    selectedConversationId,
  );
  const [isCreatingGroup, setIsCreatingGroup] = useState(false);

  selectedConversationIdRef.current = selectedConversationId;

  const selectedConversation = conversations.find(
    (chat) => chat.id === selectedConversationId,
  );

  useEffect(() => {
    if (!selectedConversationId || selectedConversation?.type !== "group") {
      setOngoingGroupCall(null);
      return;
    }

    const conversationId = selectedConversationId;
    let isCurrent = true;

    setOngoingGroupCall(null);

    async function loadOngoingGroupCall() {
      try {
        const call = await getActiveGroupCall(conversationId);

        if (isCurrent) {
          setOngoingGroupCall(call);
        }
      } catch (error) {
        if (isCurrent) {
          console.error("Failed to load ongoing group call:", error);
          setOngoingGroupCall(null);
        }
      }
    }

    void loadOngoingGroupCall();

    return () => {
      isCurrent = false;
    };
  }, [selectedConversationId, selectedConversation?.type]);

  const selectedDraftName = selectedDraftContact
    ? selectedDraftContact.display_name?.trim() || selectedDraftContact.username
    : "";

  const selectedDraftInitials = selectedDraftName
    ? getInitials(selectedDraftName)
    : "";

  const hasActiveChat = Boolean(selectedConversation || selectedDraftContact);

  async function handleLoadOlderMessages(): Promise<void> {
    if (!selectedConversationId) return;
    if (isMessagesLoading || isLoadingOlderMessages) return;

    const conversationId = selectedConversationId;
    const cursor = messageCursors[conversationId];

    if (!cursor || !messageHasMore[conversationId]) return;

    setIsLoadingOlderMessages(true);

    try {
      const response = await getConversationMessages(
        conversationId,
        50,
        cursor,
      );

      const olderMessages = response.messages.map((message) =>
        mapApiMessageToUI(message, currentUserId),
      );

      setConversationMessages((previous) => {
        const existingMessages = previous[conversationId] ?? [];

        const existingIds = new Set(
          existingMessages.map((message) => message.id),
        );

        const uniqueOlderMessages = olderMessages.filter(
          (message) => !existingIds.has(message.id),
        );

        return {
          ...previous,
          [conversationId]: [...uniqueOlderMessages, ...existingMessages],
        };
      });

      setMessageCursors((previous) => ({
        ...previous,
        [conversationId]: response.next_cursor,
      }));

      setMessageHasMore((previous) => ({
        ...previous,
        [conversationId]: response.has_more,
      }));
    } catch (error) {
      console.error("Failed to load older messages:", error);
    } finally {
      setIsLoadingOlderMessages(false);
    }
  }

  const [isEditGroupNameOpen, setIsEditGroupNameOpen] = useState(false);
  const selectedConversationParticipants = selectedConversation
    ? selectedConversation.type === "group"
      ? (selectedConversation.participants ?? [])
      : getDirectParticipants(selectedConversation)
    : [];

  const [isEditGroupDescriptionOpen, setIsEditGroupDescriptionOpen] =
    useState(false);

  async function handleSaveGroupDescription(description: string) {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    if (!isCurrentUserAdmin) {
      return;
    }

    const conversationId = selectedConversation.id;

    try {
      await updateGroupConversation(conversationId, {
        description: description.trim() || null,
      });

      setConversations((previous) =>
        previous.map((conversation) =>
          conversation.id === conversationId && conversation.type === "group"
            ? {
                ...conversation,
                description: description.trim(),
              }
            : conversation,
        ),
      );

      setIsEditGroupDescriptionOpen(false);
    } catch (error) {
      console.error("Failed to update group description:", error);
      window.alert("Could not update the group description. Please try again.");
    }
  }

  const [isCreateGroupOpen, setIsCreateGroupOpen] = useState(false);
  const [availableContacts, setAvailableContacts] = useState<ContactResponse[]>(
    [],
  );

  const availableContactParticipants: ConversationParticipant[] =
    availableContacts.map((contact) => {
      const name = contact.display_name?.trim() || contact.username;

      return {
        id: contact.contact_user_id,
        name,
        initials: getInitials(name),
      };
    });

  const [isNewConversationOpen, setIsNewConversationOpen] = useState(false);

  const [isEditGroupPhotoOpen, setIsEditGroupPhotoOpen] = useState(false);

  const [isContactDetailsOpen, setIsContactDetailsOpen] = useState(false);

  const [replyingToMessage, setReplyingToMessage] = useState<Message | null>(
    null,
  );

  const [blockedUserIds, setBlockedUserIds] = useState<string[]>([]);

  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const [confirmationAction, setConfirmationAction] =
    useState<ConfirmationAction | null>(null);

  function requestDeleteConversation() {
    if (!selectedConversation || selectedConversation.type !== "direct") {
      return;
    }

    setConfirmationAction("delete");
  }

  const [currentSearchResultIndex, setCurrentSearchResultIndex] = useState(0);

  const [conversationMessages, setConversationMessages] = useState<
    Record<string, Message[]>
  >({});

  const [messageCursors, setMessageCursors] = useState<
    Record<string, string | null>
  >({});

  const [messageHasMore, setMessageHasMore] = useState<Record<string, boolean>>(
    {},
  );

  const [isLoadingOlderMessages, setIsLoadingOlderMessages] = useState(false);

  const [isMessagesLoading, setIsMessagesLoading] = useState(false);

  // Starred messages screen state
  const [isStarredMessagesOpen, setIsStarredMessagesOpen] = useState(false);

  const starredMessageIds = new Set(
    starredMessageResponses.map((item) => item.message.id),
  );

  const messages = selectedConversation
    ? (conversationMessages[selectedConversation.id] ?? []).map((message) => {
        const isStarred = starredMessageIds.has(message.id);

        return {
          ...message,
          status: message.status ?? "sent",
          starredBy: isStarred
            ? [currentUserId]
            : (message.starredBy ?? []).filter(
                (userId) => userId !== currentUserId,
              ),
        };
      })
    : [];

  const matchingMessages = messages.filter((message) =>
    message.text.toLowerCase().includes(searchQuery.trim().toLowerCase()),
  );

  const [isPinnedMessagesOpen, setIsPinnedMessagesOpen] = useState(false);

  const pinnedMessages = messages
    .filter((message) => Boolean(message.pinnedAt))
    .sort(
      (a, b) =>
        new Date(b.pinnedAt!).getTime() - new Date(a.pinnedAt!).getTime(),
    );

  const [isLeaveGroupConfirmationOpen, setIsLeaveGroupConfirmationOpen] =
    useState(false);

  const [pendingMessageId, setPendingMessageId] = useState<string | null>(null);

  const [messageToForward, setMessageToForward] =
    useState<MessageToForward | null>(null);

  const [messageToDelete, setMessageToDelete] = useState<{
    message: Message;
    conversationId: string;
  } | null>(null);

  const [messageBeingEdited, setMessageBeingEdited] = useState<Message | null>(
    null,
  );

  const [editingConversationId, setEditingConversationId] = useState<
    string | null
  >(null);

  const [isNewDirectConversationOpen, setIsNewDirectConversationOpen] =
    useState(false);

  const [memberToRemove, setMemberToRemove] =
    useState<ConversationParticipant | null>(null);

  const [isAddGroupMembersOpen, setIsAddGroupMembersOpen] = useState(false);
  const [isAddingGroupMembers, setIsAddingGroupMembers] = useState(false);

  const [broadcastLists, setBroadcastLists] = useState<BroadcastList[]>([]);
  const [isBroadcastsLoading, setIsBroadcastsLoading] = useState(true);
  const [broadcastsError, setBroadcastsError] = useState<string | null>(null);
  const [isCreateBroadcastOpen, setIsCreateBroadcastOpen] = useState(false);
  const [selectedBroadcastId, setSelectedBroadcastId] = useState<string | null>(
    null,
  );

  const selectedBroadcast = broadcastLists.find(
    (broadcast) => broadcast.id === selectedBroadcastId,
  );

  const selectedBroadcastRecipients = selectedBroadcast
    ? availableContactParticipants.filter((contact) =>
        selectedBroadcast.recipientIds.includes(contact.id),
      )
    : [];
  const [isDeleteBroadcastOpen, setIsDeleteBroadcastOpen] = useState(false);

  async function handleDeleteBroadcast() {
    if (!selectedBroadcast) return;

    const broadcastId = selectedBroadcast.id;

    try {
      await deleteBroadcastListApi(broadcastId);

      setBroadcastLists((previous) =>
        previous.filter((broadcast) => broadcast.id !== broadcastId),
      );

      setBroadcastMessages((previous) => {
        const updatedMessages = { ...previous };
        delete updatedMessages[broadcastId];
        return updatedMessages;
      });

      setSelectedBroadcastId(null);
      setIsDeleteBroadcastOpen(false);
    } catch (error) {
      console.error("Failed to delete broadcast list:", error);

      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to delete broadcast list. Please try again.",
      );

      throw error;
    }
  }

  function handleMarkMessageRead(messageId: string): boolean {
    return websocketClient.send({
      event: "message.read",
      message_id: messageId,
    });
  }

  const [broadcastMessages, setBroadcastMessages] = useState<
    Record<string, BroadcastMessage[]>
  >({});
  const [isRenameBroadcastOpen, setIsRenameBroadcastOpen] = useState(false);
  const [isEditBroadcastRecipientsOpen, setIsEditBroadcastRecipientsOpen] =
    useState(false);
  const [statusUpdates, setStatusUpdates] = useState<StatusUpdate[]>([]);

  const [isCreatingTextStatus, setIsCreatingTextStatus] = useState(false);
  const [currentTime, setCurrentTime] = useState<number | null>(null);

  const [selectedStatusGroup, setSelectedStatusGroup] =
    useState<UserStatusGroup | null>(null);

  const statusGroups =
    currentTime === null
      ? []
      : groupStatusUpdates(statusUpdates, currentUserId, currentTime);

  const activeStatusGroup = selectedStatusGroup
    ? (statusGroups.find(
        (group) => group.authorId === selectedStatusGroup.authorId,
      ) ?? null)
    : null;

  const [statusPrivacy, setStatusPrivacy] = useState<StatusPrivacySettings>({
    mode: "my-contacts",
    excludedContactIds: [],
    allowedContactIds: [],
  });

  const activeStatusMediaUrlsRef = useRef<Set<string>>(new Set());

  const [isStatusPrivacyOpen, setIsStatusPrivacyOpen] = useState(false);

  const [activeCall, setActiveCall] = useState<CallRecord | null>(null);
  const [callHistory, setCallHistory] = useState<CallRecord[]>([]);
  const [callHistoryTotal, setCallHistoryTotal] = useState(0);
  const [callHistoryOffset, setCallHistoryOffset] = useState(0);
  const [isCallHistoryLoading, setIsCallHistoryLoading] = useState(false);

  // Group-call backend state.
  const [activeGroupCall, setActiveGroupCall] = useState<CallApiRecord | null>(
    null,
  );
  const [ongoingGroupCall, setOngoingGroupCall] =
    useState<CallApiRecord | null>(null);
  const [groupCallCredentials, setGroupCallCredentials] =
    useState<LiveKitTokenResponse | null>(null);
  const [unavailableGroupCallUserIds, setUnavailableGroupCallUserIds] =
    useState<string[]>([]);
  const [isGroupCallStarting, setIsGroupCallStarting] = useState(false);
  const ongoingGroupCallRef = useRef<CallApiRecord | null>(null);
  const activeGroupCallRef = useRef<CallApiRecord | null>(null);
  const groupCallRefreshRequestRef = useRef(0);

  useEffect(() => {
    ongoingGroupCallRef.current = ongoingGroupCall;
  }, [ongoingGroupCall]);

  useEffect(() => {
    activeGroupCallRef.current = activeGroupCall;
  }, [activeGroupCall]);

  const [incomingCall, setIncomingCall] = useState<CallRecord | null>(null);
  const [selectedCallDetails, setSelectedCallDetails] =
    useState<CallRecord | null>(null);

  const refreshCallHistory = useCallback(async () => {
    setIsCallHistoryLoading(true);

    try {
      const response = await getCallHistory({
        limit: 20,
        offset: 0,
      });

      const mappedCalls = response.items
        .map(mapCallHistoryToUI)
        .filter((call): call is CallRecord => call !== null);

      setCallHistory(mappedCalls);
      setCallHistoryTotal(response.total);
      setCallHistoryOffset(response.items.length);
    } catch (error) {
      console.error("Failed to load call history:", error);
    } finally {
      setIsCallHistoryLoading(false);
    }
  }, []);

  const loadMoreCallHistory = useCallback(async () => {
    if (isCallHistoryLoading || callHistoryOffset >= callHistoryTotal) {
      return;
    }

    setIsCallHistoryLoading(true);

    try {
      const response = await getCallHistory({
        limit: 20,
        offset: callHistoryOffset,
      });

      const mappedCalls = response.items
        .map(mapCallHistoryToUI)
        .filter((call): call is CallRecord => call !== null);

      setCallHistory((previous) => {
        const existingIds = new Set(previous.map((call) => call.id));

        return [
          ...previous,
          ...mappedCalls.filter((call) => !existingIds.has(call.id)),
        ];
      });

      setCallHistoryTotal(response.total);
      setCallHistoryOffset((previous) => previous + response.items.length);
    } catch (error) {
      console.error("Failed to load more call history:", error);
    } finally {
      setIsCallHistoryLoading(false);
    }
  }, [isCallHistoryLoading, callHistoryOffset, callHistoryTotal]);

  useEffect(() => {
    if (activeNavigationItem === "Calls") {
      void refreshCallHistory();
    }
  }, [activeNavigationItem, refreshCallHistory]);

  const {
    localStream,
    remoteStream,
    mediaError,
    isMuted,
    isCameraEnabled,
    toggleMute,
    toggleCamera,
  } = useWebRTCCall({ call: activeCall });

  const {
    participants: groupCallParticipants,
    connectionState: groupCallConnectionState,
    mediaError: groupCallMediaError,
    isMuted: isGroupCallMuted,
    isCameraEnabled: isGroupCallCameraEnabled,
    toggleMute: toggleGroupCallMute,
    toggleCamera: toggleGroupCallCamera,
  } = useLiveKitCall({
    callId: activeGroupCall?.id ?? null,
    callType: activeGroupCall?.call_type ?? "audio",
    credentials: groupCallCredentials,
  });

  const remoteAudioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const audioElement = remoteAudioRef.current;

    if (!audioElement) return;

    audioElement.srcObject = remoteStream;

    if (remoteStream) {
      void audioElement.play().catch(() => {});
    }

    return () => {
      audioElement.srcObject = null;
    };
  }, [remoteStream]);

  const [selectedContactDetails, setSelectedContactDetails] =
    useState<ContactResponse | null>(null);
  const [contactsRefreshKey, setContactsRefreshKey] = useState(0);

  function getInitials(name: string) {
    return name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part.charAt(0))
      .join("")
      .toUpperCase();
  }

  function mapCallHistoryToUI(call: CallHistoryApiRecord): CallRecord | null {
    const participant = call.other_participant;

    if (!participant) return null;

    const participantName =
      participant.display_name?.trim() || participant.username;

    const duration =
      call.started_at && call.ended_at
        ? Math.max(
            0,
            Math.floor(
              (new Date(call.ended_at).getTime() -
                new Date(call.started_at).getTime()) /
                1000,
            ),
          )
        : undefined;

    return {
      id: call.id,
      conversationId: call.conversation_id,
      participantId: participant.id,
      participantName,
      participantInitials: getInitials(participantName),
      type: call.call_type,
      direction: call.direction,
      status: call.status,
      createdAt: call.created_at,
      startedAt: call.started_at,
      endedAt: call.ended_at,
      duration,
    };
  }

  function mapCallToUI(
    call: CallApiRecord,
    direction: "incoming" | "outgoing",
  ): CallRecord | null {
    const conversation = conversationsRef.current.find(
      (item) => item.id === call.conversation_id,
    );

    if (!conversation || conversation.type !== "direct") {
      return null;
    }

    const participant = getDirectParticipants(conversation).find(
      (item) => item.id !== currentUserId,
    );

    if (!participant) return null;

    const startedAt = call.started_at;
    const endedAt = call.ended_at;

    const duration =
      startedAt && endedAt
        ? Math.max(
            0,
            Math.floor(
              (new Date(endedAt).getTime() - new Date(startedAt).getTime()) /
                1000,
            ),
          )
        : undefined;

    return {
      id: call.id,
      conversationId: call.conversation_id,
      participantId: participant.id,
      participantName: participant.name,
      participantInitials: participant.initials,
      type: call.call_type,
      direction,
      status: call.status,
      createdAt: call.created_at,
      startedAt,
      endedAt,
      duration,
    };
  }

  async function startCall(conversationId: string, type: CallType) {
    try {
      const response = await createCall({
        conversationId,
        callType: type,
      });

      const call = mapCallToUI(response, "outgoing");

      if (!call) {
        console.error("Could not identify the other call participant.");
        return;
      }

      setActiveCall(call);
      navigateToSection("Calls");
    } catch (error) {
      console.error("Failed to start call:", error);
    }
  }

  async function startContactCall(contactUserId: string, type: CallType) {
    try {
      const response = await createOrGetDirectConversation(contactUserId);
      await startCall(response.id, type);
    } catch (error) {
      console.error("Failed to start contact call:", error);
    }
  }

  function handleStartVoiceCall() {
    if (!selectedConversation) return;

    if (selectedConversation.type === "group") {
      void startGroupCall(selectedConversation.id, "audio");
      return;
    }

    void startCall(selectedConversation.id, "audio");
  }

  function handleStartVideoCall() {
    if (!selectedConversation) return;

    if (selectedConversation.type === "group") {
      void startGroupCall(selectedConversation.id, "video");
      return;
    }

    void startCall(selectedConversation.id, "video");
  }

  async function handleAcceptIncomingCall() {
    if (!incomingCall) return;

    try {
      const response = await acceptCall(incomingCall.id);
      const call = mapCallToUI(response, "incoming");

      if (!call) return;

      setActiveCall(call);
      setIncomingCall(null);
      navigateToSection("Calls");
    } catch (error) {
      console.error("Failed to accept call:", error);
    }
  }

  async function handleDeclineIncomingCall() {
    if (!incomingCall) return;

    try {
      await rejectCall(incomingCall.id);
      setIncomingCall(null);
      await refreshCallHistory();
    } catch (error) {
      console.error("Failed to reject call:", error);
    }
  }

  async function handleEndCall(_duration: number) {
    if (!activeCall) return;

    try {
      if (activeCall.status === "ringing") {
        await cancelCall(activeCall.id);
      } else if (activeCall.status === "ongoing") {
        await endCall(activeCall.id);
      }

      setActiveCall(null);
      await refreshCallHistory();
    } catch (error) {
      console.error("Failed to end call:", error);
    }
  }

  async function activateGroupCall(call: CallApiRecord) {
    try {
      const credentials = await getGroupCallLiveKitToken(call.id);

      setActiveGroupCall(call);
      setGroupCallCredentials(credentials);
      navigateToSection("Calls");
    } catch (error) {
      console.error("Failed to obtain group-call credentials:", error);

      // The backend has already joined this participant.
      // Release that membership if LiveKit credentials cannot be obtained.
      try {
        await leaveGroupCall(call.id);
      } catch (leaveError) {
        console.error(
          "Failed to leave group call after token error:",
          leaveError,
        );
      }

      setActiveGroupCall(null);
      setGroupCallCredentials(null);
    }
  }

  async function startGroupCall(conversationId: string, callType: CallType) {
    if (isGroupCallStarting) return;

    setIsGroupCallStarting(true);

    try {
      const response = await createGroupCall({
        conversationId,
        callType,
      });

      setUnavailableGroupCallUserIds(response.unavailable_user_ids);

      // The creator is already joined by the backend.
      await activateGroupCall(response.call);
    } catch (error) {
      console.error("Failed to start group call:", error);
    } finally {
      setIsGroupCallStarting(false);
    }
  }

  async function handleJoinGroupCall(call: CallApiRecord) {
    try {
      const joinedCall = await joinGroupCall(call.id);

      await activateGroupCall(joinedCall);
    } catch (error) {
      console.error("Failed to join group call:", error);
    }
  }

  async function handleLeaveGroupCall() {
    if (!activeGroupCall) return;

    try {
      await leaveGroupCall(activeGroupCall.id);

      setActiveGroupCall(null);
      setGroupCallCredentials(null);
      setUnavailableGroupCallUserIds([]);

      await refreshCallHistory();
    } catch (error) {
      console.error("Failed to leave group call:", error);
    }
  }

  const handlePublishTextStatus = useCallback(
    async (
      content: string,
      background: StatusBackground,
      media: File | null,
    ) => {
      try {
        const mediaType = media
          ? media.type.startsWith("video/")
            ? "video"
            : "image"
          : "text";

        // Translate frontend privacy settings into backend values.
        const audienceMode =
          statusPrivacy.mode === "my-contacts"
            ? "contacts"
            : statusPrivacy.mode === "my-contacts-except"
              ? "contacts_except"
              : "only_share_with";

        const audienceUserIds =
          statusPrivacy.mode === "my-contacts-except"
            ? statusPrivacy.excludedContactIds
            : statusPrivacy.mode === "only-share-with"
              ? statusPrivacy.allowedContactIds
              : [];

        // Upload and confirm media before publishing the status.
        let attachmentId: string | null = null;

        if (media) {
          const attachment = await uploadAndConfirmAttachment(media);
          attachmentId = attachment.id;
        }

        const publishedStatus = await createStatus({
          media_type: mediaType,
          content: content.trim() || null,
          attachment_id: attachmentId,
          audience_mode: audienceMode,
          audience_user_ids: audienceUserIds,
        });

        // Convert the API response into the frontend status model.
        const newStatus = mapStatusToUI(publishedStatus, {
          id: currentUserId,
          name: currentUser.name,
          initials: currentUser.initials,
        });

        // Preserve the selected background for this local session.
        if (!media) {
          newStatus.background = background;
        }

        setStatusUpdates((previous) => [
          ...previous.filter((status) => status.id !== newStatus.id),
          newStatus,
        ]);

        setIsCreatingTextStatus(false);
      } catch (error) {
        console.error("Failed to publish status:", error);

        window.alert(
          error instanceof Error
            ? error.message
            : "Failed to publish status. Please try again.",
        );
      }
    },
    [statusPrivacy, currentUserId, currentUser.name, currentUser.initials],
  );

  const handleDeleteStatus = useCallback(
    async (statusId: string): Promise<boolean> => {
      const status = statusUpdates.find((item) => item.id === statusId);

      if (!status || status.authorId !== currentUserId) {
        return false;
      }

      const confirmed = window.confirm(
        "Delete this status? Your contacts will no longer be able to see it.",
      );

      if (!confirmed) return false;

      try {
        await deleteStatus(statusId);

        setStatusUpdates((previous) =>
          previous.filter((item) => item.id !== statusId),
        );

        return true;
      } catch (error) {
        console.error("Failed to delete status:", error);

        window.alert(
          error instanceof Error
            ? error.message
            : "Failed to delete status. Please try again.",
        );

        return false;
      }
    },
    [statusUpdates, currentUserId],
  );

  const viewedStatusRequests = useRef(new Set<string>());

  const handleViewStatus = useCallback(
    async (statusId: string) => {
      const status = statusUpdates.find((update) => update.id === statusId);

      if (
        !currentUserId ||
        !status ||
        status.authorId === currentUserId ||
        status.viewedBy.includes(currentUserId) ||
        viewedStatusRequests.current.has(statusId)
      ) {
        return;
      }

      // Prevent duplicate requests while this view is being recorded.
      viewedStatusRequests.current.add(statusId);

      try {
        await recordStatusView(statusId);

        // Update the UI only after the backend confirms the view.
        setStatusUpdates((previous) =>
          previous.map((update) =>
            update.id === statusId
              ? {
                  ...update,
                  viewedBy: [...new Set([...update.viewedBy, currentUserId])],
                }
              : update,
          ),
        );
      } catch (error) {
        // Allow a future attempt if the request failed.
        viewedStatusRequests.current.delete(statusId);

        console.error("Failed to record status view:", error);
      }
    },
    [statusUpdates, currentUserId],
  );

  const getVisibleMyStatuses = useCallback(
    (viewerId: string) => {
      return statusUpdates.filter((status) => {
        if (status.authorId !== currentUserId) {
          return false;
        }

        // Existing sample statuses without snapshots use the default audience.
        const audience = status.audience ?? {
          mode: "my-contacts" as const,
          excludedContactIds: [],
          allowedContactIds: [],
        };

        return canViewStatus(viewerId, audience);
      });
    },
    [statusUpdates],
  );

  const handleStatusReaction = useCallback(
    async (statusId: string, emoji: string) => {
      const status = statusUpdates.find((item) => item.id === statusId);

      if (!status || status.myReaction?.emoji === emoji) {
        return;
      }

      try {
        const reaction = await reactToStatus(statusId, emoji);

        const updatedReaction = {
          userId: reaction.user_id,
          emoji: reaction.emoji,
        };

        setStatusUpdates((previousUpdates) =>
          previousUpdates.map((item) => {
            if (item.id !== statusId) {
              return item;
            }

            const updatedReactions =
              item.authorId === currentUserId
                ? [
                    ...(item.reactions ?? []).filter(
                      (existing) => existing.userId !== reaction.user_id,
                    ),
                    updatedReaction,
                  ]
                : item.reactions;

            return {
              ...item,
              myReaction: updatedReaction,
              reactions: updatedReactions,
            };
          }),
        );
      } catch (error) {
        console.error("Failed to react to status:", error);
        window.alert("Could not update status reaction. Please try again.");
      }
    },
    [currentUserId, statusUpdates],
  );

  const handleRemoveStatusReaction = useCallback(
    async (statusId: string) => {
      const status = statusUpdates.find((item) => item.id === statusId);

      if (!status?.myReaction) {
        return;
      }

      try {
        await removeStatusReaction(statusId);

        setStatusUpdates((previousUpdates) =>
          previousUpdates.map((item) => {
            if (item.id !== statusId) {
              return item;
            }

            return {
              ...item,
              myReaction: null,
              reactions:
                item.authorId === currentUserId
                  ? (item.reactions ?? []).filter(
                      (reaction) => reaction.userId !== currentUserId,
                    )
                  : item.reactions,
            };
          }),
        );
      } catch (error) {
        console.error("Failed to remove status reaction:", error);
        window.alert("Could not remove status reaction. Please try again.");
      }
    },
    [currentUserId, statusUpdates],
  );

  async function handleUpdateBroadcastRecipients(recipientIds: string[]) {
    if (!selectedBroadcast) return;

    const currentRecipientIds = selectedBroadcast.recipientIds;

    const toAdd = recipientIds.filter(
      (id) => !currentRecipientIds.includes(id),
    );

    const toRemove = currentRecipientIds.filter(
      (id) => !recipientIds.includes(id),
    );

    try {
      if (toRemove.length > 0) {
        await removeBroadcastRecipientsApi(selectedBroadcast.id, toRemove);
      }

      if (toAdd.length > 0) {
        const result = await addBroadcastRecipientsApi(
          selectedBroadcast.id,
          toAdd,
        );

        if (result.skipped_user_ids.length > 0) {
          window.alert(
            `${result.skipped_user_ids.length} recipients could not be added because they are not eligible contacts.`,
          );
        }
      }

      const updatedBroadcast = await getBroadcastLists();

      setBroadcastLists(updatedBroadcast);
      setIsEditBroadcastRecipientsOpen(false);
    } catch (error) {
      console.error("Failed to update broadcast recipients:", error);

      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to update broadcast recipients. Please try again.",
      );
    }
  }

  async function handleRenameBroadcast(name: string) {
    if (!selectedBroadcast) return;

    try {
      const updatedBroadcast = await renameBroadcastListApi(
        selectedBroadcast.id,
        name,
      );

      setBroadcastLists((previous) =>
        previous.map((broadcast) =>
          broadcast.id === updatedBroadcast.id
            ? { ...broadcast, name: updatedBroadcast.name }
            : broadcast,
        ),
      );

      setIsRenameBroadcastOpen(false);
    } catch (error) {
      console.error("Failed to rename broadcast list:", error);
      alert(
        error instanceof Error
          ? error.message
          : "Failed to rename broadcast list.",
      );
    }
  }

  async function handleSendBroadcastMessage(
    messageText: string,
  ): Promise<void> {
    if (!selectedBroadcast) return;

    const broadcastId = selectedBroadcast.id;

    // First, send the message through the backend.
    const result = await sendBroadcastMessageApi(broadcastId, messageText);

    // Sending succeeded. Now refresh the saved broadcast history.
    try {
      const history = await getBroadcastMessageHistoryApi(broadcastId);

      setBroadcastMessages((previous) => ({
        ...previous,
        [broadcastId]: history,
      }));
    } catch (error) {
      console.error(
        "Message was sent, but broadcast history could not be refreshed:",
        error,
      );

      window.alert(
        "Your message was sent, but the broadcast history couldn't refresh. Reopen this list to try again.",
      );
    }

    // Inform the user if some recipients were skipped.
    if (result.skipped_user_ids.length > 0) {
      window.alert(
        `Message sent to ${result.delivered_count} recipients. ${result.skipped_user_ids.length} recipients were skipped.`,
      );
    }
  }

  function handleCancelEditing() {
    setMessageBeingEdited(null);
  }
  const handleSaveGroupName = async (name: string) => {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    if (!isCurrentUserAdmin) {
      return;
    }

    const conversationId = selectedConversation.id;
    const trimmedName = name.trim();

    try {
      await updateGroupConversation(conversationId, {
        title: trimmedName,
      });

      setConversations((prev) =>
        prev.map((conversation) =>
          conversation.id === conversationId && conversation.type === "group"
            ? {
                ...conversation,
                name: trimmedName,
                initials: trimmedName.slice(0, 2).toUpperCase(),
              }
            : conversation,
        ),
      );

      setIsEditGroupNameOpen(false);
    } catch (error) {
      console.error("Failed to update group title:", error);
      window.alert("Could not update the group title. Please try again.");
    }
  };

  const handleToggleGroupMute = () => {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    setConversations((prev) =>
      prev.map((conversation) =>
        conversation.id === selectedConversation.id &&
        conversation.type === "group"
          ? {
              ...conversation,
              isMuted: !conversation.isMuted,
            }
          : conversation,
      ),
    );
  };

  function handleSaveGroupPhoto(photo: File) {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    if (selectedConversation.createdBy !== currentUserId) {
      return;
    }

    const reader = new FileReader();

    reader.onload = () => {
      if (typeof reader.result !== "string") return;

      setConversations((previous) =>
        previous.map((conversation) =>
          conversation.id === selectedConversation.id &&
          conversation.type === "group"
            ? { ...conversation, photoUrl: reader.result as string }
            : conversation,
        ),
      );

      setIsEditGroupPhotoOpen(false);
    };

    reader.readAsDataURL(photo);
  }

  async function handleLeaveGroup() {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    const conversationId = selectedConversation.id;

    try {
      // 1. Ask the backend to leave the group.
      await leaveGroupConversation(conversationId);

      // 2. Remove the group from the local conversation list.
      setConversations((previous) =>
        previous.filter((conversation) => conversation.id !== conversationId),
      );

      // 3. Remove cached messages for this group.
      setConversationMessages((previous) => {
        const updated = { ...previous };
        delete updated[conversationId];
        return updated;
      });

      // 4. Close the confirmation modal.
      setIsLeaveGroupConfirmationOpen(false);

      // 5. Find another conversation to display.
      const nextConversation = conversations.find(
        (conversation) => conversation.id !== conversationId,
      );

      // 6. Navigate to another conversation or clear selection.
      if (nextConversation) {
        handleSelectConversation(nextConversation.id);
      } else {
        setSelectedConversationId(null);
      }
    } catch (error) {
      console.error("Failed to leave group:", error);
    }
  }

  function handleRemoveGroupMember(participantId: string) {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    const participant = selectedConversation.participants.find(
      (member) => member.id === participantId,
    );

    if (!participant) return;

    if (
      participant.id === selectedConversation.createdBy ||
      participant.id === currentUserId
    ) {
      return;
    }

    setMemberToRemove(participant);
  }

  async function handleAddGroupMembers(
    participantIds: string[],
  ): Promise<{ skipped_user_ids: string[] }> {
    if (
      !selectedConversation ||
      selectedConversation.type !== "group" ||
      isAddingGroupMembers
    ) {
      return { skipped_user_ids: [] };
    }

    const conversationId = selectedConversation.id;

    setIsAddingGroupMembers(true);

    try {
      // Add the selected contacts through the backend.
      const result = await addGroupMembers(conversationId, participantIds);

      // Fetch the authoritative updated conversation.
      const updatedConversation = await getConversationDetails(conversationId);

      // Convert the API response into our frontend model.
      const mappedConversation = mapApiConversationToUI(
        updatedConversation,
        currentUserId,
      );

      // Replace the old conversation with the updated version.
      setConversations((previous) =>
        previous.map((conversation) =>
          conversation.id === conversationId
            ? mappedConversation
            : conversation,
        ),
      );

      setIsAddGroupMembersOpen(false);

      return { skipped_user_ids: result.skipped_user_ids };
    } catch (error) {
      console.error("Failed to add group members:", error);
      throw error;
    } finally {
      setIsAddingGroupMembers(false);
    }
  }

  function handleSelectConversationType(type: "direct" | "group") {
    setIsNewConversationOpen(false);

    if (type === "group") {
      setIsCreateGroupOpen(true);
    }

    if (type === "direct") {
      setIsNewDirectConversationOpen(true);
    }
  }

  async function confirmRemoveGroupMember() {
    if (
      !memberToRemove ||
      !selectedConversation ||
      selectedConversation.type !== "group"
    ) {
      return;
    }

    const conversationId = selectedConversation.id;
    const participantId = memberToRemove.id;

    const currentUser = selectedConversation.participants.find(
      (member) => member.id === currentUserId,
    );

    if (!currentUser || currentUser.role !== "admin") {
      return;
    }

    try {
      // 1. Ask the backend to remove the participant.
      await removeGroupMember(conversationId, participantId);

      // 2. Update the frontend only after backend success.
      setConversations((previous) =>
        previous.map((conversation) =>
          conversation.id === conversationId && conversation.type === "group"
            ? {
                ...conversation,
                participants: conversation.participants.filter(
                  (member) => member.id !== participantId,
                ),
              }
            : conversation,
        ),
      );

      // 3. Close the confirmation modal.
      setMemberToRemove(null);
    } catch (error) {
      console.error("Failed to remove group member:", error);
      // Keep the confirmation open if the request fails.
    }
  }

  async function handleCreateGroup(data: {
    name: string;
    description: string;
    participantIds: string[];
  }) {
    if (isCreatingGroup) return;

    setIsCreatingGroup(true);

    try {
      const response = await createGroupConversationApi({
        title: data.name,
        description: data.description,
        participantIds: data.participantIds,
      });

      const newGroup = mapApiConversationToUI(response, currentUserId);

      setConversations((previous) => [newGroup, ...previous]);

      setConversationMessages((previous) => ({
        ...previous,
        [newGroup.id]: [],
      }));

      setIsCreateGroupOpen(false);
      handleSelectConversation(newGroup.id);
      navigateToSection("Messages");
    } catch (error) {
      // apiRequest already publishes the server error
      // through the existing Error Context.
      console.error("Failed to create group:", error);
    } finally {
      setIsCreatingGroup(false);
    }
  }

  function handleSelectDirectContact(contactUserId: string) {
    // First, check whether this contact already has a conversation
    // in the user's current conversation list.
    const existingConversation = conversations.find(
      (conversation) =>
        conversation.type === "direct" &&
        conversation.participants.some(
          (participant) => participant.id === contactUserId,
        ),
    );

    // Reuse an existing conversation if we already have one.
    if (existingConversation) {
      setSelectedDraftContact(null);
      setIsNewDirectConversationOpen(false);
      handleSelectConversation(existingConversation.id);
      return;
    }

    // Otherwise, select the contact as a draft.
    const contact = availableContacts.find(
      (item) => item.contact_user_id === contactUserId,
    );

    if (!contact) {
      console.error("Selected contact was not found.");
      return;
    }

    setSelectedConversationId(null);
    setSelectedDraftContact(contact);
    setReplyingToMessage(null);
    setIsNewDirectConversationOpen(false);
    navigateToSection("Messages");
  }

  function handleStartEditing(message: Message) {
    if (!selectedConversation) return;

    const isOwnMessage = message.senderId
      ? message.senderId === currentUserId
      : message.sender === "me";

    if (!isOwnMessage) return;

    setMessageBeingEdited(message);
    setEditingConversationId(selectedConversation.id);
    setReplyingToMessage(null);
  }

  async function handleSaveEdit(
    messageId: string,
    newText: string,
  ): Promise<void> {
    if (!editingConversationId || !messageBeingEdited) return;

    const conversationId = editingConversationId;

    try {
      // 1. Persist the edit through the backend.
      const updatedMessage = await editMessage(
        conversationId,
        messageId,
        newText,
      );

      // 2. Update the frontend only after the backend confirms success.
      setConversationMessages((previousMessages) => {
        const existingMessages = previousMessages[conversationId] ?? [];

        return {
          ...previousMessages,
          [conversationId]: existingMessages.map((message) =>
            message.id === messageId
              ? {
                  ...message,
                  text: updatedMessage.content ?? newText,
                  ...(updatedMessage.edited_at
                    ? { editedAt: updatedMessage.edited_at }
                    : {}),
                }
              : message,
          ),
        };
      });

      // 3. Exit edit mode after successful saving.
      setMessageBeingEdited(null);
      setEditingConversationId(null);
    } catch (error) {
      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to edit message. Please try again.",
      );
    }
  }

  async function handleTogglePinMessage(message: Message) {
    if (!selectedConversation) return;

    const conversationId = selectedConversation.id;

    const defaultScope: PinScope =
      selectedConversation.type === "group" ? "group" : "personal";

    const existingMessages = conversationMessages[conversationId];

    const targetMessage = existingMessages.find(
      (item) => item.id === message.id,
    );

    if (!targetMessage) return;

    const scope: PinScope = targetMessage.pinnedScope ?? defaultScope;

    try {
      if (targetMessage.pinnedAt) {
        // Remove the existing pin from the backend first.
        await unpinMessage(conversationId, scope);

        // Update only the pin belonging to this scope.
        setConversationMessages((previous) => {
          const currentMessages = previous[conversationId] ?? [];

          return {
            ...previous,
            [conversationId]: currentMessages.map((item) => {
              if (item.id !== message.id) {
                return item;
              }

              const { pinnedAt, pinnedScope, ...rest } = item;
              return rest;
            }),
          };
        });
      } else {
        // Create a pin using the appropriate conversation scope.
        const response = await pinMessage(
          conversationId,
          message.id,
          defaultScope,
        );

        // Replace only the previous pin in the same scope.
        setConversationMessages((previous) => {
          const currentMessages = previous[conversationId] ?? [];

          return {
            ...previous,
            [conversationId]: currentMessages.map((item) => {
              if (item.id === message.id || item.pinnedScope === defaultScope) {
                const { pinnedAt, pinnedScope, ...rest } = item;

                if (item.id === message.id) {
                  return {
                    ...rest,
                    pinnedAt: response.pinned_at,
                    pinnedScope: response.scope,
                  };
                }

                return rest;
              }

              return item;
            }),
          };
        });
      }
    } catch (error) {
      console.error("Failed to update message pin:", error);

      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to update pinned message. Please try again.",
      );
    }
  }

  function handleRequestMessageDeletion(message: Message) {
    if (!selectedConversation) return;

    setMessageToDelete({
      message,
      conversationId: selectedConversation.id,
    });
  }

  async function handleDeleteMessage(): Promise<void> {
    if (!messageToDelete) return;

    const { message, conversationId } = messageToDelete;

    try {
      // 1. Delete the message through the backend.
      await deleteMessage(conversationId, message.id);

      // 2. Remove it from the frontend after successful deletion.
      setConversationMessages((previousMessages) => {
        const existingMessages = previousMessages[conversationId];

        return {
          ...previousMessages,
          [conversationId]: existingMessages.filter(
            (existingMessage) => existingMessage.id !== message.id,
          ),
        };
      });

      // 3. Close the delete confirmation.
      setMessageToDelete(null);
    } catch (error) {
      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to delete message. Please try again.",
      );
    }
  }

  function handleOpenForwardDialog(message: Message) {
    if (!selectedConversation) return;

    setMessageToForward({
      message,
      conversationId: selectedConversation.id,
    });
  }

  async function handleForwardMessage(contactUserIds: string[]): Promise<void> {
    if (!messageToForward || !currentUserId) return;

    const { message, conversationId: sourceConversationId } = messageToForward;

    const failedRecipients: string[] = [];

    for (const contactUserId of contactUserIds) {
      const contact = availableContacts.find(
        (item) => item.contact_user_id === contactUserId,
      );

      if (!contact) continue;

      try {
        const savedMessage = await forwardMessage(
          sourceConversationId,
          message.id,
          contact.contact_user_id,
        );

        // The server creates the actual message ID and conversation ID.
        const uiMessage = mapApiMessageToUI(
          {
            ...savedMessage,
            delivered_at: null,
            read_at: null,
            edited_at: null,
            reactions: [],
            attachments: savedMessage.attachments ?? [],
          },
          currentUserId,
        );

        const destinationConversationId = savedMessage.conversation_id;

        setConversationMessages((previous) => {
          const existing = previous[destinationConversationId] ?? [];

          if (existing.some((item) => item.id === uiMessage.id)) {
            return previous;
          }

          return {
            ...previous,
            [destinationConversationId]: [...existing, uiMessage],
          };
        });
      } catch {
        failedRecipients.push(contact.display_name?.trim() || contact.username);
      }
    }

    setMessageToForward(null);

    if (failedRecipients.length > 0) {
      window.alert(`Could not forward to: ${failedRecipients.join(", ")}`);
    }
  }

  // Open and close starred messages.
  function handleOpenStarredMessages() {
    navigateToSection("Starred Messages");
    setIsStarredMessagesOpen(true);
    setIsContactDetailsOpen(false);
    setIsSearchOpen(false);
  }

  function handleCloseStarredMessages() {
    setIsStarredMessagesOpen(false);
    navigateToSection("Messages");
  }

  function handleSearchQueryChange(value: string) {
    setSearchQuery(value);
    setCurrentSearchResultIndex(0);
  }

  async function handleReactToMessage(messageId: string, emoji: string) {
    if (!selectedConversation) return;

    const conversationId = selectedConversation.id;

    try {
      // Ask the backend to add, remove, or replace the reaction.
      const updatedReactions = await toggleMessageReaction(
        conversationId,
        messageId,
        emoji,
      );

      // Use the backend's response as the source of truth.
      setConversationMessages((previousMessages) => {
        const currentMessages = previousMessages[conversationId] ?? [];

        return {
          ...previousMessages,
          [conversationId]: currentMessages.map((message) => {
            if (message.id !== messageId) return message;

            return {
              ...message,
              reactions: updatedReactions.map((reaction) => ({
                emoji: reaction.emoji,
                userId: reaction.user_id,
              })),
            };
          }),
        };
      });
    } catch (error) {
      console.error("Failed to update message reaction:", error);
      window.alert("Could not update reaction. Please try again.");
    }
  }

  async function handleStarMessage(messageId: string) {
    if (!selectedConversation || !currentUserId) return;

    const conversationId = selectedConversation.id;

    // Only allow starring messages that actually exist in loaded API history.
    const messageExists = (conversationMessages[conversationId] ?? []).some(
      (message) => message.id === messageId,
    );

    if (!messageExists) return;

    const isAlreadyStarred = starredMessageResponses.some(
      (item) => item.message.id === messageId,
    );

    try {
      if (isAlreadyStarred) {
        // Remove the star from the backend.
        await unstarMessage(conversationId, messageId);

        setStarredMessageResponses((previous) =>
          previous.filter((item) => item.message.id !== messageId),
        );
      } else {
        // Save the star in the backend.
        const response = await starMessage(conversationId, messageId);

        setStarredMessageResponses((previous) => {
          // Prevent duplicate entries.
          const alreadyExists = previous.some(
            (item) => item.message.id === messageId,
          );

          if (alreadyExists) return previous;

          return [response, ...previous];
        });
      }
    } catch (error) {
      console.error("Failed to update starred message:", error);

      window.alert(
        error instanceof Error
          ? error.message
          : "Could not update starred message. Please try again.",
      );
    }
  }
  function handleNextSearchResult() {
    if (matchingMessages.length === 0) return;

    setCurrentSearchResultIndex(
      (current) => (current + 1) % matchingMessages.length,
    );
  }

  async function handlePromoteGroupMember(participantId: string) {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    const conversationId = selectedConversation.id;

    const currentUserIsAdmin = selectedConversation.participants.some(
      (participant) =>
        participant.id === currentUserId && participant.role === "admin",
    );

    if (!currentUserIsAdmin) {
      return;
    }

    try {
      // 1. Promote the member on the backend first.
      await makeAdmin(conversationId, participantId);

      // 2. Update the frontend only after backend success.
      setConversations((previous) =>
        previous.map((conversation) =>
          conversation.id === conversationId && conversation.type === "group"
            ? {
                ...conversation,
                participants: conversation.participants.map((participant) =>
                  participant.id === participantId
                    ? { ...participant, role: "admin" as const }
                    : participant,
                ),
              }
            : conversation,
        ),
      );
    } catch (error) {
      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to promote group member. Please try again.",
      );
    }
  }

  async function handleDemoteGroupAdmin(participantId: string) {
    if (!selectedConversation || selectedConversation.type !== "group") {
      return;
    }

    const conversationId = selectedConversation.id;

    const currentUser = selectedConversation.participants.find(
      (participant) => participant.id === currentUserId,
    );

    const targetParticipant = selectedConversation.participants.find(
      (participant) => participant.id === participantId,
    );

    if (
      !currentUser ||
      currentUser.role !== "admin" ||
      !targetParticipant ||
      targetParticipant.role !== "admin" ||
      participantId === currentUserId
    ) {
      return;
    }

    try {
      // 1. Demote the admin on the backend.
      await demoteGroupAdmin(conversationId, participantId);

      // 2. Update the frontend after backend success.
      setConversations((previous) =>
        previous.map((conversation) =>
          conversation.id === conversationId && conversation.type === "group"
            ? {
                ...conversation,
                participants: conversation.participants.map((participant) =>
                  participant.id === participantId
                    ? { ...participant, role: "member" as const }
                    : participant,
                ),
              }
            : conversation,
        ),
      );
    } catch (error) {
      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to demote group admin. Please try again.",
      );
    }
  }

  function handlePreviousSearchResult() {
    if (matchingMessages.length === 0) return;

    setCurrentSearchResultIndex((current) =>
      current === 0 ? matchingMessages.length - 1 : current - 1,
    );
  }

  function handleReplyToMessage(message: Message) {
    setReplyingToMessage(message);
  }

  async function toggleMuteConversation() {
    if (!selectedConversation || selectedConversation.type !== "direct") {
      return;
    }

    const conversationId = selectedConversation.id;
    const nextIsMuted = !(selectedConversation.isMuted ?? false);

    try {
      const response = await updateConversationMute(
        conversationId,
        nextIsMuted,
      );

      setConversations((current) =>
        current.map((conversation) =>
          conversation.id === conversationId
            ? { ...conversation, isMuted: response.is_muted }
            : conversation,
        ),
      );
    } catch (error) {
      console.error("Failed to update conversation mute status:", error);
    }
  }

  function clearConversation() {
    setConfirmationAction("clear");
  }

  function toggleBlockContact() {
    if (!selectedConversation || selectedConversation.type !== "direct") {
      return;
    }

    const otherParticipant = selectedConversation.participants.find(
      (participant) => participant.id !== currentUserId,
    );

    if (!otherParticipant) return;

    const isCurrentlyBlocked = blockedUserIds.includes(otherParticipant.id);

    setConfirmationAction(isCurrentlyBlocked ? "unblock" : "block");
  }

  async function handleConfirmAction() {
    if (!selectedConversation || !confirmationAction) return;

    const conversationId = selectedConversation.id;

    if (confirmationAction === "clear") {
      try {
        // 1. Clear this user's history on the backend.
        await clearConversationRequest(conversationId);

        // 2. Remove old messages from the local cache.
        setConversationMessages((current) => ({
          ...current,
          [conversationId]: [],
        }));

        // 3. Reset the old pagination cursor.
        setMessageCursors((current) => {
          const updated = { ...current };
          delete updated[conversationId];
          return updated;
        });

        // 4. Reset older-message availability.
        setMessageHasMore((current) => {
          const updated = { ...current };
          delete updated[conversationId];
          return updated;
        });

        // 5. Reload message history from the backend.
        setMessageHistoryRefreshCount((previous) => previous + 1);

        // 5. Reset the sidebar preview and unread count.
        setConversations((current) =>
          current.map((conversation) =>
            conversation.id === conversationId
              ? {
                  ...conversation,
                  lastMessage: "No messages yet",
                  unread: 0,
                }
              : conversation,
          ),
        );
      } catch (error) {
        window.alert(
          error instanceof Error
            ? error.message
            : "Failed to clear conversation. Please try again.",
        );

        return;
      }
    }

    if (confirmationAction === "block" || confirmationAction === "unblock") {
      if (selectedConversation.type !== "direct") return;

      const otherParticipant = selectedConversation.participants.find(
        (participant) => participant.id !== currentUserId,
      );

      if (!otherParticipant) return;

      try {
        if (confirmationAction === "block") {
          await blockUser(otherParticipant.id);

          setBlockedUserIds((current) =>
            current.includes(otherParticipant.id)
              ? current
              : [...current, otherParticipant.id],
          );
        } else {
          await unblockUser(otherParticipant.id);

          setBlockedUserIds((current) =>
            current.filter((id) => id !== otherParticipant.id),
          );
        }
      } catch (error) {
        window.alert(
          error instanceof Error
            ? error.message
            : "Failed to update block status. Please try again.",
        );

        return;
      }
    }

    if (confirmationAction === "delete") {
      if (selectedConversation.type !== "direct") return;

      try {
        // 1. Ask the backend to remove the current user's membership.
        await deleteConversation(conversationId);

        // 2. Find another conversation to display.
        const nextConversation = conversations.find(
          (conversation) => conversation.id !== conversationId,
        );

        // 3. Remove the deleted conversation from the list.
        setConversations((current) =>
          current.filter((conversation) => conversation.id !== conversationId),
        );

        // 4. Select the next conversation, if one exists.
        setSelectedConversationId(nextConversation?.id ?? null);
        setSelectedDraftContact(null);

        // 5. Clear any reply target from the previous conversation.
        setReplyingToMessage(null);

        // 6. Replace the URL so browser Back won't reopen the deleted chat.
        router.replace(
          nextConversation ? `/messages/${nextConversation.id}` : "/messages",
        );
      } catch (error) {
        window.alert(
          error instanceof Error
            ? error.message
            : "Failed to delete conversation. Please try again.",
        );

        return;
      }
    }

    setConfirmationAction(null);
  }

  async function handleCreateBroadcast(name: string, recipientIds: string[]) {
    try {
      const result = await createBroadcastListApi({
        name,
        recipientIds,
      });

      setBroadcastLists((previous) => [...previous, result.broadcast]);

      setSelectedBroadcastId(result.broadcast.id);
      setIsCreateBroadcastOpen(false);

      if (result.skippedUserIds.length > 0) {
        window.alert(
          `${result.addedUserIds.length} recipients added. ${result.skippedUserIds.length} recipients were skipped because they are not eligible contacts.`,
        );
      }
    } catch (error) {
      console.error("Failed to create broadcast list:", error);

      window.alert(
        error instanceof Error
          ? error.message
          : "Failed to create broadcast list. Please try again.",
      );
    }
  }

  async function handleSendMessage(
    text: string,
    files: File[],
    onUploadProgress: (fileIndex: number, percentage: number) => void,
  ): Promise<void> {
    let conversationId: string;
    let conversationName: string;

    if (selectedConversation) {
      // Existing conversation: reuse its ID.
      conversationId = selectedConversation.id;
      conversationName = selectedConversation.name;
    } else if (selectedDraftContact) {
      // Draft chat: create or retrieve the conversation only now.
      const response = await createOrGetDirectConversation(
        selectedDraftContact.contact_user_id,
      );

      const participants: ConversationParticipant[] = response.participants.map(
        (participant) => {
          const name = participant.display_name?.trim() || participant.username;

          return {
            id: participant.id,
            name,
            initials: getInitials(name),
          };
        },
      );

      const contact = participants.find(
        (participant) =>
          participant.id === selectedDraftContact.contact_user_id,
      );

      if (!contact) {
        throw new Error("Selected contact was not found in the conversation.");
      }

      const newConversation: Conversation = {
        id: response.id,
        type: "direct",
        name: contact.name,
        initials: contact.initials,
        participants,
        lastMessage: "No messages yet",
        timestamp: new Date(response.created_at).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
        unread: 0,
        isOnline: false,
        lastSeen: null,
      };

      // Add it only if it isn't already in the conversation list.
      setConversations((previous) => {
        const existing = previous.some(
          (conversation) => conversation.id === response.id,
        );

        if (existing) return previous;

        return [newConversation, ...previous];
      });

      conversationId = response.id;
      conversationName = contact.name;

      // Convert the draft into a real selected conversation.
      setSelectedConversationId(response.id);
      setSelectedDraftContact(null);

      // Update the URL to reflect the newly created conversation.
      router.push(`/messages/${response.id}`);
    } else {
      return;
    }

    // 1. Upload and confirm every selected file.
    const uploadedAttachments = [];

    for (const [index, file] of files.entries()) {
      const attachment = await uploadAndConfirmAttachment(file, (progress) => {
        onUploadProgress(index, progress.percentage);
      });

      uploadedAttachments.push(attachment);
    }

    // 2. Extract the attachment IDs returned by FastAPI.
    const attachmentIds = uploadedAttachments.map(
      (attachment) => attachment.id,
    );

    // 3. Persist the message with its text and attachments.
    const savedMessage = await sendMessage(
      conversationId,
      text,
      replyingToMessage?.id,
      attachmentIds,
    );
    // Convert the backend response into our frontend Message format.
    const newMessage = mapApiMessageToUI(savedMessage, currentUserId);

    // Clear the reply only after successful persistence.
    setReplyingToMessage(null);

    setConversationMessages((previousMessages) => {
      const existingMessages = previousMessages[conversationId] ?? [];

      return {
        ...previousMessages,
        [conversationId]: [...existingMessages, newMessage],
      };
    });

    setConversations((previousConversations) => {
      const updatedConversations = previousConversations.map((conversation) =>
        conversation.id === conversationId
          ? {
              ...conversation,
              lastMessage: `You: ${
                text.trim() ||
                (uploadedAttachments.length > 0 ? "Attachment" : "")
              }`,
              timestamp: newMessage.timestamp,
            }
          : conversation,
      );

      return updatedConversations.sort((a, b) => {
        if (a.id === conversationId) return -1;
        if (b.id === conversationId) return 1;
        return 0;
      });
    });
  }

  const handleTypingChange = useCallback(
    (isTyping: boolean) => {
      if (!selectedConversationId) return;

      websocketClient.send({
        event: isTyping ? "typing.start" : "typing.stop",
        conversation_id: selectedConversationId,
      });
    },
    [selectedConversationId],
  );

  const typingUserIds = selectedConversationId
    ? (typingUsersByConversation[selectedConversationId] ?? [])
    : [];

  const isContactTyping = typingUserIds.length > 0;

  const handleStatusReply = useCallback(
    async (status: StatusUpdate, message: string) => {
      const content = message.trim();

      if (!content) return;

      try {
        // 1. Get or create the direct conversation with the status owner.
        const conversationResponse = await createOrGetDirectConversation(
          status.authorId,
        );

        // 2. Find the status owner among the conversation participants.
        const participants: ConversationParticipant[] =
          conversationResponse.participants.map((participant) => {
            const name =
              participant.display_name?.trim() || participant.username;

            return {
              id: participant.id,
              name,
              initials: getInitials(name),
            };
          });

        const contact = participants.find(
          (participant) => participant.id === status.authorId,
        );

        if (!contact) {
          throw new Error(
            "The status owner was not found in the direct conversation.",
          );
        }

        // 3. Persist the status reply through the backend.
        const savedMessage = await replyToStatus(status.id, {
          content,
        });

        // 4. Convert the real backend message into the frontend format.
        const newMessage = mapApiMessageToUI(savedMessage, currentUserId);

        const conversationId = conversationResponse.id;

        // 5. Prepare a conversation for the UI if it isn't loaded yet.
        const newConversation: Conversation = {
          id: conversationId,
          type: "direct",
          name: contact.name,
          initials: contact.initials,
          participants,
          lastMessage: `You: ${content}`,
          timestamp: newMessage.timestamp,
          unread: 0,
          isOnline: false,
          lastSeen: null,
        };

        // 6. Insert the message without duplicating a WebSocket delivery.
        setConversationMessages((previousMessages) => {
          const existingMessages = previousMessages[conversationId] ?? [];

          if (
            existingMessages.some(
              (existingMessage) => existingMessage.id === newMessage.id,
            )
          ) {
            return previousMessages;
          }

          return {
            ...previousMessages,
            [conversationId]: [...existingMessages, newMessage],
          };
        });

        // 7. Add or update the conversation and move it to the top.
        setConversations((previousConversations) => {
          const existingConversation = previousConversations.find(
            (conversation) => conversation.id === conversationId,
          );

          const updatedConversation = existingConversation
            ? {
                ...existingConversation,
                lastMessage: `You: ${content}`,
                timestamp: newMessage.timestamp,
              }
            : newConversation;

          return [
            updatedConversation,
            ...previousConversations.filter(
              (conversation) => conversation.id !== conversationId,
            ),
          ];
        });

        // 8. Open the conversation.
        setSelectedConversationId(conversationId);
        setSelectedDraftContact(null);
        router.push(`/messages/${conversationId}`);
      } catch (error) {
        console.error("Failed to reply to status:", error);

        window.alert(
          error instanceof Error
            ? error.message
            : "Failed to send status reply. Please try again.",
        );
      }
    },
    [currentUserId, router],
  );

  function getLatestOutgoingMessage() {
    if (!selectedConversation) return null;

    const currentMessages = conversationMessages[selectedConversation.id] ?? [];

    return (
      [...currentMessages]
        .reverse()
        .find((message) =>
          message.senderId
            ? message.senderId === currentUserId
            : message.sender === "me",
        ) ?? null
    );
  }

  function handleSelectConversation(conversationId: string) {
    setSelectedConversationId(conversationId);
    setSelectedDraftContact(null);
    setReplyingToMessage(null);

    setConversations((previousConversations) =>
      previousConversations.map((conversation) =>
        conversation.id === conversationId
          ? { ...conversation, unread: 0 }
          : conversation,
      ),
    );

    router.push(`/messages/${conversationId}`);
  }

  const latestOutgoingMessage = getLatestOutgoingMessage();

  useEffect(() => {
    const currentUrls = new Set(
      statusUpdates
        .map((status) => status.mediaUrl)
        .filter(
          (url): url is string =>
            typeof url === "string" && url.startsWith("blob:"),
        ),
    );

    for (const previousUrl of activeStatusMediaUrlsRef.current) {
      if (!currentUrls.has(previousUrl)) {
        URL.revokeObjectURL(previousUrl);
      }
    }

    activeStatusMediaUrlsRef.current = currentUrls;
  }, [statusUpdates]);

  useEffect(() => {
    const cleanupExpiredStatuses = () => {
      const now = Date.now();

      setStatusUpdates((previous) => removeExpiredStatuses(previous, now));
    };

    cleanupExpiredStatuses();

    const interval = window.setInterval(cleanupExpiredStatuses, 60 * 1000);

    return () => window.clearInterval(interval);
  }, []);

  useEffect(() => {
    setCurrentTime(Date.now());
  }, []);

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  const [minDelayDone, setMinDelayDone] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setMinDelayDone(true), 2000);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!isAuthenticated) {
      setAvailableContacts([]);
      return;
    }

    let isMounted = true;

    async function loadContacts() {
      try {
        const result = await getMyContacts();

        if (isMounted) {
          setAvailableContacts(result);
        }
      } catch (error) {
        console.error("Failed to load contacts:", error);
      }
    }

    void loadContacts();

    return () => {
      isMounted = false;
    };
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated || !currentUserId) {
      setStatusUpdates([]);
      return;
    }

    let isMounted = true;

    async function loadStatuses() {
      try {
        const [myStatuses, contactStatuses] = await Promise.all([
          getMyStatuses(),
          getStatusFeed(),
        ]);

        if (!isMounted) return;

        const contactMap = new Map(
          availableContacts.map((contact) => {
            const name = contact.display_name?.trim() || contact.username;

            return [
              contact.contact_user_id,
              {
                id: contact.contact_user_id,
                name,
                initials: getInitials(name),
              },
            ] as const;
          }),
        );

        const mappedStatuses = [
          ...myStatuses.map((status) =>
            mapStatusToUI(status, {
              id: currentUserId,
              name: currentUser.name,
              initials: currentUser.initials,
            }),
          ),

          ...contactStatuses.map((status) => {
            const author = contactMap.get(status.user_id);

            return mapStatusToUI(status, {
              id: status.user_id,
              name: author?.name ?? "Contact",
              initials: author?.initials ?? "C",
            });
          }),
        ];

        const uniqueStatuses = Array.from(
          new Map(mappedStatuses.map((status) => [status.id, status])).values(),
        );

        setStatusUpdates(uniqueStatuses);
      } catch (error) {
        console.error("Failed to load statuses:", error);
      }
    }

    void loadStatuses();

    return () => {
      isMounted = false;
    };
  }, [
    isAuthenticated,
    currentUserId,
    currentUser.name,
    currentUser.initials,
    availableContacts,
  ]);

  useEffect(() => {
    if (!isAuthenticated) {
      setBroadcastLists([]);
      setIsBroadcastsLoading(false);
      return;
    }

    let isMounted = true;

    async function loadBroadcastLists() {
      try {
        setIsBroadcastsLoading(true);
        setBroadcastsError(null);

        const result = await getBroadcastLists();

        if (isMounted) {
          setBroadcastLists(result);
        }
      } catch (error) {
        console.error("Failed to load broadcast lists:", error);

        if (isMounted) {
          setBroadcastsError(
            error instanceof Error
              ? error.message
              : "Failed to load broadcast lists.",
          );
        }
      } finally {
        if (isMounted) {
          setIsBroadcastsLoading(false);
        }
      }
    }

    void loadBroadcastLists();

    return () => {
      isMounted = false;
    };
  }, [isAuthenticated]);

  const loadConversations = useCallback(
    async (isActive: () => boolean = () => true) => {
      if (!isAuthenticated || !currentUserId) {
        setIsConversationsLoading(false);
        return;
      }

      try {
        setIsConversationsLoading(true);
        setConversationsError(null);

        const response = await getConversations();

        // Don't update state if the component has unmounted.
        if (!isActive()) return;

        const mappedConversations = response.map((conversation) =>
          mapApiConversationToUI(conversation, currentUserId),
        );

        setConversations((previous) => {
          // Preserve locally created groups that aren't in the API response.
          const localGroups = previous.filter(
            (conversation) =>
              conversation.type === "group" &&
              !mappedConversations.some((item) => item.id === conversation.id),
          );

          return [...mappedConversations, ...localGroups];
        });
      } catch (error) {
        if (!isActive()) return;

        console.error("Failed to load conversations:", error);

        setConversationsError(
          error instanceof Error
            ? error.message
            : "Failed to load conversations.",
        );
      } finally {
        if (isActive()) {
          setIsConversationsLoading(false);
        }
      }
    },
    [isAuthenticated, currentUserId],
  );

  useEffect(() => {
    if (isLoading) return;

    let isMounted = true;

    void loadConversations(() => isMounted);

    return () => {
      isMounted = false;
    };
  }, [isLoading, loadConversations]);

  useEffect(() => {
    if (!selectedConversationId || !currentUserId) {
      setIsMessagesLoading(false);
      return;
    }

    const conversationId = selectedConversationId;
    const userId = currentUserId;

    let isActive = true;

    async function loadMessages() {
      setIsMessagesLoading(true);

      try {
        const [response, pinnedResponses] = await Promise.all([
          getConversationMessages(conversationId, 50),
          getPinnedMessages(conversationId),
        ]);

        const mappedMessages = response.messages.map((message) =>
          mapApiMessageToUI(message, userId),
        );

        const mappedPinnedMessages = pinnedResponses.map(
          ({ message, pinned_at, scope }) => ({
            ...mapApiMessageToUI(message, userId),
            pinnedAt: pinned_at,
            pinnedScope: scope,
          }),
        );

        if (!isActive) return;

        setMessageCursors((previous) => {
          if (Object.hasOwn(previous, conversationId)) {
            return previous;
          }

          return {
            ...previous,
            [conversationId]: response.next_cursor,
          };
        });

        setMessageHasMore((previous) => {
          if (Object.hasOwn(previous, conversationId)) {
            return previous;
          }

          return {
            ...previous,
            [conversationId]: response.has_more,
          };
        });

        // Merge the fetched history with existing messages.
        setConversationMessages((previous) => {
          const existingMessages = previous[conversationId] ?? [];

          const mergedMessages = new Map<string, Message>();

          // First, add messages from the backend history.
          for (const message of mappedMessages) {
            mergedMessages.set(message.id, message);
          }

          // Preserve existing messages that aren't in the fetched history.
          // Remove their old pin state because the backend is authoritative.
          for (const message of existingMessages) {
            if (!mergedMessages.has(message.id)) {
              const { pinnedAt, pinnedScope, ...messageWithoutPin } = message;

              mergedMessages.set(message.id, messageWithoutPin);
            }
          }

          // Apply the currently active pins from the backend.
          for (const pinnedMessage of mappedPinnedMessages) {
            const existingMessage = mergedMessages.get(pinnedMessage.id);

            mergedMessages.set(pinnedMessage.id, {
              ...(existingMessage ?? pinnedMessage),
              pinnedAt: pinnedMessage.pinnedAt,
              pinnedScope: pinnedMessage.pinnedScope,
            });
          }

          return {
            ...previous,
            [conversationId]: Array.from(mergedMessages.values()),
          };
        });

        console.log("INITIAL HISTORY PAGINATION:", {
          conversationId,
          messageCount: response.messages.length,
          nextCursor: response.next_cursor,
          hasMore: response.has_more,
        });
      } catch (error) {
        if (!isActive) return;

        console.error("Failed to load conversation messages:", error);
      } finally {
        if (isActive) {
          setIsMessagesLoading(false);
        }
      }
    }

    void loadMessages();

    return () => {
      isActive = false;
    };
  }, [
    selectedConversationId,
    currentUserId,
    reconnectCount,
    messageHistoryRefreshCount,
  ]);

  useEffect(() => {
    let reconnectPending = websocketClient.getState() === "reconnecting";

    const unsubscribe = websocketClient.onStateChange((state) => {
      if (state === "reconnecting") {
        reconnectPending = true;
      }

      if (state === "connected" && reconnectPending) {
        reconnectPending = false;

        setReconnectCount((previous) => previous + 1);

        console.log("WebSocket reconnected successfully.");
      }
    });

    return unsubscribe;
  }, []);

  // Manage the authenticated user's WebSocket connection.
  useEffect(() => {
    if (!isAuthenticated || !currentUserId) {
      return;
    }

    websocketClient.connect();

    return () => {
      websocketClient.disconnect();
    };
  }, [isAuthenticated, currentUserId]);

  // Subscribe to the currently selected conversation.
  useEffect(() => {
    if (!isAuthenticated || !currentUserId || !selectedConversationId) {
      return;
    }

    websocketClient.joinRoom(selectedConversationId);

    return () => {
      websocketClient.leaveRoom(selectedConversationId);
    };
  }, [isAuthenticated, currentUserId, selectedConversationId]);

  useEffect(() => {
    if (!isAuthenticated || !currentUserId) return;

    const unsubscribe = websocketClient.onEvent((event) => {
      switch (event.event) {
        case "message.created":
        case "message.updated": {
          const apiMessage = event.message as MessageHistoryItem;

          const uiMessage = mapApiMessageToUI(apiMessage, currentUserId);

          const conversationId = apiMessage.conversation_id;

          setConversationMessages((previous) => {
            const existingMessages = previous[conversationId] ?? [];

            const existingIndex = existingMessages.findIndex(
              (message) => message.id === uiMessage.id,
            );

            // Insert a new message or replace an existing one.
            if (existingIndex === -1) {
              return {
                ...previous,
                [conversationId]: [...existingMessages, uiMessage],
              };
            }

            const updatedMessages = [...existingMessages];
            updatedMessages[existingIndex] = uiMessage;

            return {
              ...previous,
              [conversationId]: updatedMessages,
            };
          });

          break;
        }

        case "message.reaction.updated": {
          setConversationMessages((previousMessages) => {
            const currentMessages = previousMessages[event.conversation_id];

            // Nothing to update if this conversation isn't loaded.
            if (!currentMessages) return previousMessages;

            const updatedMessages = currentMessages.map((message) => {
              if (message.id !== event.message_id) return message;

              return {
                ...message,
                reactions: event.reactions.map((reaction) => ({
                  emoji: reaction.emoji,
                  userId: reaction.user_id,
                })),
              };
            });

            return {
              ...previousMessages,
              [event.conversation_id]: updatedMessages,
            };
          });

          break;
        }

        case "inbox.message.created": {
          const inboxMessage = event.message as {
            id: string;
            sender_id: string | null;
            content: string | null;
            created_at: string;
          };

          const isIncoming = inboxMessage.sender_id !== currentUserId;
          const isConversationOpen =
            selectedConversationIdRef.current === event.conversation_id;

          // The recipient has received the message, even if
          // they aren't currently viewing this conversation.
          websocketClient.send({
            event: "message.delivered",
            message_id: inboxMessage.id,
          });

          setConversations((previous) => {
            const conversation = previous.find(
              (item) => item.id === event.conversation_id,
            );

            if (!conversation) return previous;

            const updatedConversation = {
              ...conversation,
              lastMessage: isIncoming
                ? (inboxMessage.content ?? "Message")
                : `You: ${inboxMessage.content ?? "Message"}`,
              timestamp: new Date(inboxMessage.created_at).toLocaleTimeString(
                [],
                {
                  hour: "2-digit",
                  minute: "2-digit",
                },
              ),
              unread:
                isIncoming && !isConversationOpen
                  ? conversation.unread + 1
                  : conversation.unread,
            };

            return [
              updatedConversation,
              ...previous.filter((item) => item.id !== event.conversation_id),
            ];
          });

          break;
        }

        case "message.deleted": {
          setConversationMessages((previous) => {
            const existingMessages = previous[event.conversation_id] ?? [];

            const updatedMessages = existingMessages.filter(
              (message) => message.id !== event.message_id,
            );

            if (updatedMessages.length === existingMessages.length) {
              return previous;
            }

            return {
              ...previous,
              [event.conversation_id]: updatedMessages,
            };
          });

          break;
        }

        case "message.delivered":
        case "message.read": {
          const newStatus: MessageStatus =
            event.event === "message.read" ? "read" : "delivered";

          const statusRank: Record<MessageStatus, number> = {
            sent: 0,
            delivered: 1,
            read: 2,
          };

          setConversationMessages((previous) => {
            let hasChanged = false;
            const updatedConversations = { ...previous };

            for (const [conversationId, messages] of Object.entries(previous)) {
              const updatedMessages = messages.map((message) => {
                // Receipts only update messages sent by the current user.
                if (
                  message.id !== event.message_id ||
                  message.senderId !== currentUserId
                ) {
                  return message;
                }

                const currentStatus = message.status ?? "sent";

                // Never downgrade a receipt.
                if (statusRank[currentStatus] >= statusRank[newStatus]) {
                  return message;
                }

                hasChanged = true;

                return {
                  ...message,
                  status: newStatus,
                };
              });

              updatedConversations[conversationId] = updatedMessages;
            }

            return hasChanged ? updatedConversations : previous;
          });

          break;
        }

        case "typing.started": {
          // Ignore our own typing notification.
          if (event.user_id === currentUserId) break;

          const conversationId = event.conversation_id;
          const userId = event.user_id;
          const timeoutKey = `${conversationId}:${userId}`;

          // Reset the previous expiration timer.
          const existingTimeout = typingTimeoutsRef.current.get(timeoutKey);

          if (existingTimeout) {
            clearTimeout(existingTimeout);
          }

          // Automatically remove stale typing indicators after 5 seconds.
          const timeout = setTimeout(() => {
            setTypingUsersByConversation((previous) => {
              const currentUsers = previous[conversationId] ?? [];
              const updatedUsers = currentUsers.filter((id) => id !== userId);

              if (updatedUsers.length === currentUsers.length) {
                return previous;
              }

              const updated = { ...previous };

              if (updatedUsers.length > 0) {
                updated[conversationId] = updatedUsers;
              } else {
                delete updated[conversationId];
              }

              return updated;
            });

            typingTimeoutsRef.current.delete(timeoutKey);
          }, 5000);

          typingTimeoutsRef.current.set(timeoutKey, timeout);

          // Add the user without creating duplicates.
          setTypingUsersByConversation((previous) => {
            const currentUsers = previous[conversationId] ?? [];

            if (currentUsers.includes(userId)) {
              return previous;
            }

            return {
              ...previous,
              [conversationId]: [...currentUsers, userId],
            };
          });

          break;
        }

        case "typing.stopped": {
          const conversationId = event.conversation_id;
          const userId = event.user_id;
          const timeoutKey = `${conversationId}:${userId}`;

          // Cancel the expiration timer.
          const existingTimeout = typingTimeoutsRef.current.get(timeoutKey);

          if (existingTimeout) {
            clearTimeout(existingTimeout);
            typingTimeoutsRef.current.delete(timeoutKey);
          }

          // Remove the user from the typing list.
          setTypingUsersByConversation((previous) => {
            const currentUsers = previous[conversationId] ?? [];
            const updatedUsers = currentUsers.filter((id) => id !== userId);

            if (updatedUsers.length === currentUsers.length) {
              return previous;
            }

            const updated = { ...previous };

            if (updatedUsers.length > 0) {
              updated[conversationId] = updatedUsers;
            } else {
              delete updated[conversationId];
            }

            return updated;
          });

          break;
        }

        case "presence.snapshot": {
          setOnlineUserIds(new Set(event.online_users));
          break;
        }

        case "presence.online": {
          setOnlineUserIds((previous) => {
            if (previous.has(event.user_id)) {
              return previous;
            }

            const updated = new Set(previous);
            updated.add(event.user_id);

            return updated;
          });

          break;
        }

        case "presence.offline": {
          setOnlineUserIds((previous) => {
            if (!previous.has(event.user_id)) {
              return previous;
            }

            const updated = new Set(previous);
            updated.delete(event.user_id);

            return updated;
          });

          break;
        }
        case "group_call.started":
        case "group_call.participant_joined":
        case "group_call.participant_left":
        case "group_call.ended":
        case "group_call.participant_declined": {
          const conversationId = event.call.conversation_id;

          if (conversationId === selectedConversationIdRef.current) {
            const requestId = ++groupCallRefreshRequestRef.current;

            void getActiveGroupCall(conversationId)
              .then((call) => {
                if (
                  requestId === groupCallRefreshRequestRef.current &&
                  selectedConversationIdRef.current === conversationId
                ) {
                  setOngoingGroupCall(call);
                }
              })
              .catch((error) => {
                console.error(
                  "Failed to refresh group call after WebSocket event:",
                  error,
                );
              });
          }

          if (
            event.event === "group_call.ended" &&
            activeGroupCallRef.current?.id === event.call.id
          ) {
            setActiveGroupCall(null);
            setGroupCallCredentials(null);
            void refreshCallHistory();
          }

          break;
        }

        case "group_call.invitation_missed": {
          const conversationId = selectedConversationIdRef.current;

          if (
            conversationId &&
            ongoingGroupCallRef.current?.id === event.call_id
          ) {
            const requestId = ++groupCallRefreshRequestRef.current;

            void getActiveGroupCall(conversationId)
              .then((call) => {
                if (
                  requestId === groupCallRefreshRequestRef.current &&
                  selectedConversationIdRef.current === conversationId
                ) {
                  setOngoingGroupCall(call);
                }
              })
              .catch((error) => {
                console.error(
                  "Failed to refresh expired group invitation:",
                  error,
                );
              });
          }

          break;
        }

        case "call.incoming": {
          const call = mapCallToUI(event.call, "incoming");

          if (!call) {
            console.error("Could not map incoming call:", event.call.id);
            break;
          }

          setIncomingCall(call);
          navigateToSection("Calls");
          break;
        }

        case "call.accepted": {
          const call = mapCallToUI(event.call, "outgoing");

          if (!call) {
            console.error("Could not map accepted call:", event.call.id);
            break;
          }

          setActiveCall(call);
          navigateToSection("Calls");
          break;
        }

        case "call.rejected":
        case "call.cancelled": {
          const call = mapCallToUI(
            event.call,
            event.call.initiator_id === currentUserId ? "outgoing" : "incoming",
          );

          if (call) {
            void refreshCallHistory();
          }

          setIncomingCall((previous) =>
            previous?.id === event.call.id ? null : previous,
          );

          setActiveCall((previous) =>
            previous?.id === event.call.id ? null : previous,
          );

          break;
        }

        case "status.reaction": {
          setStatusUpdates((previousUpdates) =>
            previousUpdates.map((status) => {
              if (status.id !== event.status_id) {
                return status;
              }

              const updatedReaction = {
                userId: event.reaction.user_id,
                emoji: event.reaction.emoji,
              };

              // Replace this user's previous reaction, if one exists.
              const updatedReactions = [
                ...(status.reactions ?? []).filter(
                  (reaction) => reaction.userId !== event.reaction.user_id,
                ),
                updatedReaction,
              ];

              return {
                ...status,
                reactions: updatedReactions,
                myReaction:
                  event.reaction.user_id === currentUserId
                    ? updatedReaction
                    : status.myReaction,
              };
            }),
          );

          break;
        }

        case "status.reaction.deleted": {
          setStatusUpdates((previousUpdates) =>
            previousUpdates.map((status) => {
              if (status.id !== event.status_id) {
                return status;
              }

              return {
                ...status,
                reactions: (status.reactions ?? []).filter(
                  (reaction) => reaction.userId !== event.user_id,
                ),
                myReaction:
                  event.user_id === currentUserId ? null : status.myReaction,
              };
            }),
          );

          break;
        }

        case "call.ended":
        case "call.missed": {
          const direction =
            event.call.initiator_id === currentUserId ? "outgoing" : "incoming";

          const call = mapCallToUI(event.call, direction);

          if (call) {
            void refreshCallHistory();
          }

          setIncomingCall((previous) =>
            previous?.id === event.call.id ? null : previous,
          );

          setActiveCall((previous) =>
            previous?.id === event.call.id ? null : previous,
          );

          break;
        }
      }
    });

    return () => {
      unsubscribe();

      // Clear all pending typing timers when the listener is removed.
      for (const timeout of typingTimeoutsRef.current.values()) {
        clearTimeout(timeout);
      }

      typingTimeoutsRef.current.clear();
    };
  }, [isAuthenticated, currentUserId]);

  useEffect(() => {
    if (routeConversationId) {
      setSelectedConversationId(routeConversationId);
      setSelectedDraftContact(null);
      return;
    }

    if (pathname === "/messages") {
      setSelectedConversationId(null);
      setSelectedDraftContact(null);
    }
  }, [routeConversationId, pathname]);

  useEffect(() => {
    if (isLoading) return;

    if (!isAuthenticated || !currentUserId) {
      setBlockedUserIds([]);
      return;
    }

    let isMounted = true;

    async function loadBlockedUsers() {
      try {
        const response = await getBlockedUsers();

        if (!isMounted) return;

        setBlockedUserIds(response.map((block) => block.blocked_user_id));
      } catch (error) {
        if (!isMounted) return;

        console.error("Failed to load blocked users:", error);
      }
    }

    void loadBlockedUsers();

    return () => {
      isMounted = false;
    };
  }, [isLoading, isAuthenticated, currentUserId]);

  useEffect(() => {
    if (!isAuthenticated || !selectedBroadcastId) return;

    let isMounted = true;

    async function loadBroadcastHistory() {
      try {
        const history = await getBroadcastMessageHistoryApi(
          selectedBroadcastId!,
        );

        if (isMounted) {
          setBroadcastMessages((previous) => ({
            ...previous,
            [selectedBroadcastId!]: history,
          }));
        }
      } catch (error) {
        console.error("Failed to load broadcast history:", error);
      }
    }

    void loadBroadcastHistory();

    return () => {
      isMounted = false;
    };
  }, [isAuthenticated, selectedBroadcastId]);

  if (isLoading || !isAuthenticated || !minDelayDone) {
    return (
      <AppShell>
        <main
          className={`flex h-dvh overflow-hidden ${
          hasActiveChat ||
          (activeNavigationItem === "Contacts" && Boolean(selectedContactDetails)) ||
          (activeNavigationItem === "Calls" && Boolean(selectedCallDetails)) ||
          (activeNavigationItem === "Status" &&
            (activeStatusGroup !== null || isCreatingTextStatus)) ||
          (activeNavigationItem === "Broadcast" && Boolean(selectedBroadcast))
            ? "pb-0"
            : "pb-[calc(4rem+env(safe-area-inset-bottom))]"
        } lg:pb-0`}
        >
          {isLoading || !minDelayDone ? (
            <WorkSpaceLoader />
          ) : (
            <p className="text-sm text-text-secondary">
              Redirecting to login...
            </p>
          )}
        </main>
      </AppShell>
    );
  }

  const selectedDirectParticipant =
    selectedConversation && selectedConversation.type !== "group"
      ? selectedConversationParticipants.find(
          (participant) => participant.id !== currentUserId,
        )
      : undefined;

  const isCurrentUserAdmin =
    selectedConversation?.type === "group" &&
    selectedConversationParticipants.some(
      (participant) =>
        participant.id === currentUserId && participant.role === "admin",
    );

  return (
    <AppShell>
      <main
        className={`flex h-dvh overflow-hidden ${
          hasActiveChat ||
          (activeNavigationItem === "Broadcast" && Boolean(selectedBroadcast))
            ? "pb-0"
            : "pb-[calc(4rem+env(safe-area-inset-bottom))]"
        } lg:pb-0`}
      >
        <audio ref={remoteAudioRef} autoPlay playsInline className="hidden" />

        <ConfirmationModal
          isOpen={confirmationAction !== null}
          title={
            confirmationAction === "clear"
              ? "Clear conversation?"
              : confirmationAction === "block"
                ? "Block contact?"
                : confirmationAction === "unblock"
                  ? "Unblock contact?"
                  : "Delete conversation?"
          }
          description={
            confirmationAction === "clear"
              ? `This will clear the messages in ${selectedConversation?.name} from your view only. Other participants keep their copy, and new messages will still appear.`
              : confirmationAction === "block"
                ? `Are you sure you want to block ${selectedConversation?.name}? They will no longer be able to exchange messages with you.`
                : confirmationAction === "unblock"
                  ? `Are you sure you want to unblock ${selectedConversation?.name}?`
                  : `This will remove ${selectedConversation?.name} from your conversation list. You will leave this conversation, but the other participant's copy will remain.`
          }
          confirmLabel={
            confirmationAction === "clear"
              ? "Clear conversation"
              : confirmationAction === "block"
                ? "Block contact"
                : confirmationAction === "unblock"
                  ? "Unblock contact"
                  : "Delete conversation"
          }
          destructive={confirmationAction !== "unblock"}
          onConfirm={handleConfirmAction}
          onCancel={() => setConfirmationAction(null)}
        />

        {messageToForward && (
          <ForwardMessageDialog
            message={messageToForward.message}
            contacts={availableContacts}
            onClose={() => setMessageToForward(null)}
            onForward={handleForwardMessage}
          />
        )}

        {messageToDelete && (
          <div
            className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 p-4"
            role="presentation"
            onMouseDown={(event) => {
              if (event.target === event.currentTarget) {
                setMessageToDelete(null);
              }
            }}
          >
            <section
              role="alertdialog"
              aria-modal="true"
              aria-labelledby="delete-message-title"
              aria-describedby="delete-message-description"
              className="w-full max-w-sm rounded-xl border border-border bg-surface p-5 shadow-2xl"
            >
              <h2
                id="delete-message-title"
                className="text-lg font-semibold text-foreground"
              >
                Delete message?
              </h2>

              <p
                id="delete-message-description"
                className="mt-2 text-sm text-text-secondary"
              >
                This message will be removed from this conversation. This action
                cannot be undone.
              </p>

              <div className="mt-5 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setMessageToDelete(null)}
                  className="rounded-lg border border-border px-4 py-2 text-sm text-foreground transition-colors hover:bg-surface-elevated"
                >
                  Cancel
                </button>

                <button
                  type="button"
                  onClick={handleDeleteMessage}
                  className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-red-700"
                >
                  Delete
                </button>
              </div>
            </section>
          </div>
        )}

       <NavigationRail
          onCreateGroup={() => setIsCreateGroupOpen(true)}
          activeItem={activeNavigationItem}
          onNavigate={(item) => {
            setIsStatusPrivacyOpen(false);

            if (item === "Group" || item === "Starred Messages") {
              return;
            }

            navigateToSection(item);
          }}
          onOpenStarredMessages={handleOpenStarredMessages}      
          hideMobile={
            (activeNavigationItem === "Messages" && hasActiveChat) ||
            (activeNavigationItem === "Contacts" && Boolean(selectedContactDetails)) ||
            (activeNavigationItem === "Calls" &&
              (Boolean(selectedCallDetails) ||
                Boolean(incomingCall) ||
                Boolean(activeCall) ||
                Boolean(activeGroupCall))) ||
            (activeNavigationItem === "Status" &&
              (activeStatusGroup !== null || isCreatingTextStatus)) ||
            (activeNavigationItem === "Broadcast" && Boolean(selectedBroadcast))
          }

        />
        {activeNavigationItem === "Starred Messages" ? (
          <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
            <StarredMessages
              conversations={conversations}
              currentUserId={currentUserId}
              onStarredMessagesLoaded={setStarredMessageResponses}
              onBack={handleCloseStarredMessages}
              onSelectMessage={(conversationId, messageId) => {
                setPendingMessageId(messageId);
                handleSelectConversation(conversationId);
                setIsStarredMessagesOpen(false);
                navigateToSection("Messages");
              }}
            />
          </div>
        ) : activeNavigationItem === "Contacts" ? (
        <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
          <div
            className={`h-full min-h-0 shrink-0 overflow-hidden ${
              selectedContactDetails
                ? "hidden lg:flex"
                : "flex w-full lg:w-auto"
            }`}
          >
            <ContactsScreen
              onViewDetails={setSelectedContactDetails}
              refreshKey={contactsRefreshKey}
            />
          </div>

          {selectedContactDetails ? (
            <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
              <ContactProfile
                contact={selectedContactDetails}
                onBack={() => setSelectedContactDetails(null)}
                onMessage={() => {
                  handleSelectDirectContact(
                    selectedContactDetails.contact_user_id,
                  );
                }}
                onVoiceCall={() => {
                  void startContactCall(
                    selectedContactDetails.contact_user_id,
                    "audio",
                  );
                }}
                onVideoCall={() => {
                  void startContactCall(
                    selectedContactDetails.contact_user_id,
                    "video",
                  );
                }}
              />
            </div>
          ) : (
            <div className="hidden min-w-0 flex-1 items-center justify-center text-sm text-text-secondary lg:flex">
              Select a contact to view their profile.
            </div>
          )}
        </div>
        ) : activeNavigationItem === "Calls" ? (
          <div className="flex h-full min-w-0 flex-1 flex-col overflow-hidden">
            {incomingCall ? (
              <IncomingCallScreen
                call={incomingCall}
                onAccept={handleAcceptIncomingCall}
                onDecline={handleDeclineIncomingCall}
              />
            ) : activeGroupCall ? (
              <GroupCallScreen
                call={activeGroupCall}
                participants={groupCallParticipants}
                connectionState={groupCallConnectionState}
                mediaError={groupCallMediaError}
                isMuted={isGroupCallMuted}
                isCameraEnabled={isGroupCallCameraEnabled}
                onToggleMute={() => void toggleGroupCallMute()}
                onToggleCamera={() => void toggleGroupCallCamera()}
                onLeave={() => void handleLeaveGroupCall()}
              />
            ) : activeCall ? (
              <ActiveCallScreen
                call={activeCall}
                onEnd={handleEndCall}
                localStream={localStream}
                remoteStream={remoteStream}
                mediaError={mediaError}
                isMuted={isMuted}
                isCameraEnabled={isCameraEnabled}
                onToggleMute={toggleMute}
                onToggleCamera={toggleCamera}
              />
            ) : (
              
          <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
            {/* Left panel: Call history */}
            <div
              className={`h-full min-h-0 shrink-0 overflow-hidden ${
                selectedCallDetails
                  ? "hidden lg:flex"
                  : "flex w-full lg:w-[30rem] lg:max-w-[38%]"
              }`}
            >
              <CallHistoryScreen
                calls={callHistory}
                isLoading={isCallHistoryLoading}
                hasMore={callHistory.length < callHistoryTotal}
                selectedCallId={selectedCallDetails?.id ?? null}
                onLoadMore={() => void loadMoreCallHistory()}
                onViewDetails={setSelectedCallDetails}
                onCall={(call) => {
                  void startCall(call.conversationId, call.type);
                }}
              />
            </div>

            {/* Right panel: Selected call details */}
            {selectedCallDetails ? (
              <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
                <CallDetailsScreen
                  call={selectedCallDetails}
                  onClose={() => setSelectedCallDetails(null)}
                  onCall={(call) => {
                    void startCall(call.conversationId, call.type);
                  }}
                  onViewConversation={(conversationId) => {
                    setSelectedCallDetails(null);
                    handleSelectConversation(conversationId);
                    navigateToSection("Messages");
                  }}
                />
              </div>
            ) : (
              <div className="hidden min-w-0 flex-1 items-center justify-center text-sm text-text-secondary lg:flex">
                Select a call to view its details.
              </div>
            )}
          </div>

            )}
          </div>
        
          ) : activeNavigationItem === "Status" ? (
            <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
              {/* Left panel: Status list or text status creation */}
              <div
                className={`h-full min-h-0 shrink-0 overflow-hidden ${
                  activeStatusGroup !== null || isCreatingTextStatus
                    ? "hidden lg:flex"
                    : "flex w-full lg:w-[30rem] lg:max-w-[38%]"
                }`}
              >
                {isCreatingTextStatus ? (
                  <CreateTextStatus
                    onBack={() => setIsCreatingTextStatus(false)}
                    onPublish={handlePublishTextStatus}
                  />
                ) : (
                  <StatusListScreen
                    statusGroups={statusGroups}
                    currentUserId={currentUserId}
                    onCreateStatus={() => setIsCreatingTextStatus(true)}
                    onSelectStatus={setSelectedStatusGroup}
                    onOpenPrivacy={() => setIsStatusPrivacyOpen(true)}
                  />
                )}
              </div>

              {/* Right panel: Status viewer */}
              {activeStatusGroup !== null ? (
                <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
                  <StatusViewer
                    onReact={handleStatusReaction}
                    onReply={handleStatusReply}
                    onViewStatus={handleViewStatus}
                    group={activeStatusGroup}
                    onDeleteStatus={handleDeleteStatus}
                    onClose={() => setSelectedStatusGroup(null)}
                    onRemoveReaction={handleRemoveStatusReaction}
                  />
                </div>
              ) : (
                <div className="hidden min-w-0 flex-1 items-center justify-center text-sm text-text-secondary lg:flex">
                  Select a status to view updates.
                </div>
              )}
            </div>
          
        ) : activeNavigationItem === "Broadcast" ? (
          <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
            {/* Left panel: Broadcast lists */}
            <div
              className={`h-full min-h-0 shrink-0 overflow-hidden ${
                selectedBroadcast
                  ? "hidden lg:flex"
                  : "flex w-full lg:w-[30rem] lg:max-w-[38%]"
              }`}
            >
              <BroadcastListScreen
                broadcastLists={broadcastLists}
                onCreateBroadcast={() => setIsCreateBroadcastOpen(true)}
                onSelectBroadcast={(broadcastId) => {
                  setSelectedBroadcastId(broadcastId);
                }}
              />
            </div>

            {/* Right panel: Selected broadcast */}
            {selectedBroadcast ? (
              <div className="flex h-full min-h-0 min-w-0 flex-1 overflow-hidden">
                <BroadcastDetailScreen
                  onDelete={() => setIsDeleteBroadcastOpen(true)}
                  onManageRecipients={() =>
                    setIsEditBroadcastRecipientsOpen(true)
                  }
                  onRename={() => setIsRenameBroadcastOpen(true)}
                  broadcast={selectedBroadcast}
                  recipients={selectedBroadcastRecipients}
                  messages={broadcastMessages[selectedBroadcast.id] ?? []}
                  onSendMessage={handleSendBroadcastMessage}
                  onBack={() => setSelectedBroadcastId(null)}
                />
              </div>
            ) : (
              <div className="hidden min-w-0 flex-1 items-center justify-center text-sm text-text-secondary lg:flex">
                Select a broadcast list to view its messages.
              </div>
            )}
          </div>
        ) : activeNavigationItem === "Settings" ? (

          <SettingsScreen />
        ) : (
          <>
              <div
                className={`h-full min-h-0 shrink-0 overflow-hidden ${
                  selectedConversation || selectedDraftContact
                    ? "hidden lg:flex"
                    : "flex w-full lg:w-auto"
                }`}
              >
              <ConversationList
              onNewConversation={() => setIsNewConversationOpen(true)}
              selectedConversationId={selectedConversationId}
              onSelectConversation={handleSelectConversation}
              conversations={conversations}
              isLoading={isConversationsLoading}
              error={conversationsError}
              onRetry={() => void loadConversations()}
            />
            </div>
            <section
                className={`h-full min-h-0 min-w-0 flex-1 flex-col overflow-hidden p-0 lg:flex lg:p-6 ${
                  hasActiveChat ? "flex" : "hidden"
                }`}
              >
              {selectedConversation ? (
                <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden bg-background bg-[url('/chat-wallpaper.svg')] bg-repeat">
                  <ChatHeader
                    isTyping={isContactTyping}
                    onStartVideoCall={handleStartVideoCall}
                    onStartVoiceCall={handleStartVoiceCall}
                    onViewPinnedMessages={() => setIsPinnedMessagesOpen(true)}
                    isGroupMuted={
                      selectedConversation.type === "group"
                        ? (selectedConversation.isMuted ?? false)
                        : false
                    }
                    onToggleGroupMute={handleToggleGroupMute}
                    isGroupCreator={
                      selectedConversation.type === "group" &&
                      selectedConversation.createdBy === currentUserId
                    }
                    photoUrl={
                      selectedConversation.type === "group"
                        ? selectedConversation.photoUrl
                        : undefined
                    }
                    isGroup={selectedConversation.type === "group"}
                    memberCount={selectedConversationParticipants.length}
                    name={selectedConversation.name}
                    initials={selectedConversation.initials}
                    onNameClick={() => setIsContactDetailsOpen(true)}
                    isOnline={
                      selectedDirectParticipant
                        ? onlineUserIds.has(selectedDirectParticipant.id)
                        : false
                    }
                    lastSeen={
                      selectedDirectParticipant?.lastSeen ??
                      selectedConversation.lastSeen
                    }
                    onSearch={() => {
                      setIsSearchOpen(true);
                      setSearchQuery("");
                    }}
                    onToggleMute={toggleMuteConversation}
                    onClearConversation={clearConversation}
                    isMuted={selectedConversation.isMuted ?? false}
                    isBlocked={
                      selectedDirectParticipant
                        ? blockedUserIds.includes(selectedDirectParticipant.id)
                        : false
                    }
                    onToggleBlock={toggleBlockContact}
                    onLeaveGroup={() => setIsLeaveGroupConfirmationOpen(true)}
                    onDeleteConversation={requestDeleteConversation}
                    selectedConversationId={selectedConversationId}
                    currentUserId={currentUserId}
                    ongoingGroupCall={ongoingGroupCall}
                    activeGroupCallId={activeGroupCall?.id ?? null}
                    isGroupCallJoining={isGroupCallStarting}
                    onJoinGroupCall={() => {
                      if (ongoingGroupCall) {
                        void handleJoinGroupCall(ongoingGroupCall);
                      }
                    }}
                    onReturnToGroupCall={() => navigateToSection("Calls")}
                    onBack={() => router.push("/messages")}
                  />

                  {selectedConversation.isMuted && (
                    <p className="border-b border-border px-6 py-2 text-xs text-text-secondary">
                      Notifications are muted for this conversation.
                    </p>
                  )}

                  {selectedDirectParticipant &&
                    blockedUserIds.includes(selectedDirectParticipant.id) && (
                      <p className="border-b border-border px-6 py-2 text-xs text-red-500">
                        You have blocked this contact. Messaging is disabled.
                      </p>
                    )}

                  {isSearchOpen && (
                    <MessageSearch
                      query={searchQuery}
                      onQueryChange={handleSearchQueryChange}
                      resultCount={matchingMessages.length}
                      currentResult={
                        matchingMessages.length > 0
                          ? currentSearchResultIndex + 1
                          : 0
                      }
                      onPrevious={handlePreviousSearchResult}
                      onNext={handleNextSearchResult}
                      onClose={() => {
                        setIsSearchOpen(false);
                        setSearchQuery("");
                        setCurrentSearchResultIndex(0);
                      }}
                    />
                  )}

                  {pinnedMessages.length > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        setIsPinnedMessagesOpen(true);
                      }}
                      className="flex w-full items-center gap-3 border-b border-border bg-surface px-5 py-3 text-left transition-colors hover:bg-elevated"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
                        <Pin size={17} />
                      </div>

                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium text-text">
                            Pinned message
                          </span>

                          {pinnedMessages.length > 1 && (
                            <span className="text-xs text-text-secondary">
                              +{pinnedMessages.length - 1} more
                            </span>
                          )}
                        </div>

                        <p className="truncate text-sm text-text-secondary">
                          {pinnedMessages[0].text}
                        </p>
                      </div>

                      <Pin size={15} className="shrink-0 text-text-secondary" />
                    </button>
                  )}

                  {isPinnedMessagesOpen && (
                    <PinnedMessagesPanel
                      messages={pinnedMessages}
                      contactName={selectedConversation.name}
                      isGroup={selectedConversation.type === "group"}
                      isCurrentUserAdmin={isCurrentUserAdmin}
                      onClose={() => setIsPinnedMessagesOpen(false)}
                      onSelectMessage={(messageId) => {
                        setPendingMessageId(messageId);
                        setIsPinnedMessagesOpen(false);
                      }}
                      onUnpin={(messageId) => {
                        const message = pinnedMessages.find(
                          (item) => item.id === messageId,
                        );

                        if (message) {
                          handleTogglePinMessage(message);
                        }
                      }}
                    />
                  )}
                  <div className="relative flex min-h-0 flex-1">
                    <MessageList
                      key={selectedConversation.id}
                      participants={selectedConversationParticipants}
                      onPin={handleTogglePinMessage}
                      onEdit={handleStartEditing}
                      onDelete={handleRequestMessageDeletion}
                      onForward={handleOpenForwardDialog}
                      onStar={handleStarMessage}
                      onReact={handleReactToMessage}
                      contactName={selectedConversation.name}
                      messages={messages}
                      searchQuery={searchQuery}
                      activeSearchMessageId={
                        matchingMessages[currentSearchResultIndex]?.id ?? null
                      }
                      onReply={handleReplyToMessage}
                      jumpToMessageId={pendingMessageId}
                      onMessageJumped={() => setPendingMessageId(null)}
                      isGroup={selectedConversation.type === "group"}
                      currentUserId={currentUserId}
                      onLoadOlderMessages={handleLoadOlderMessages}
                      hasOlderMessages={
                        messageHasMore[selectedConversation.id] ?? false
                      }
                      isLoadingOlderMessages={isLoadingOlderMessages}
                      onMessageRead={handleMarkMessageRead}
                    />
                    {isMessagesLoading && (
                      <div className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center">
                        <MessageLoadingIndicator />
                      </div>
                    )}
                  </div>
                  <div className="absolute inset-x-0 bottom-0 z-50 bg-background/50 px-0 pointer-events-auto backdrop-blur-sm">
                    <MessageComposer
                      editingMessage={messageBeingEdited}
                      onSaveEdit={handleSaveEdit}
                      onCancelEdit={handleCancelEditing}
                      contactName={selectedConversation.name}
                      onSend={handleSendMessage}
                      onTypingChange={handleTypingChange}
                      disabled={
                        !selectedConversation ||
                        (selectedDirectParticipant
                          ? blockedUserIds.includes(
                              selectedDirectParticipant.id,
                            )
                          : false)
                      }
                      replyingTo={replyingToMessage}
                      onCancelReply={() => setReplyingToMessage(null)}
                    />
                  </div>
                </div>
              ) : selectedDraftContact ? (
                <div className="flex flex-1 flex-col overflow-hidden">
                  {/* Draft chat header */}
                  {/* Draft chat header */}
                <div className="flex items-center gap-3 border-b border-border px-4 py-4 sm:px-5">
                  <button
                    type="button"
                    onClick={() => setSelectedDraftContact(null)}
                    aria-label="Back to conversations"
                    className="flex size-10 shrink-0 items-center justify-center rounded-xl text-text-secondary transition-colors hover:bg-surface-elevated hover:text-foreground lg:hidden"
                  >
                    <ArrowLeft size={21} aria-hidden="true" />
                  </button>

                  <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent/10 text-sm font-semibold text-accent">
                    {selectedDraftInitials}
                  </div>

                  <div className="min-w-0">
                    <h2 className="truncate text-sm font-semibold text-text">
                      {selectedDraftName}
                    </h2>

                    <p className="text-xs text-text-secondary">
                      Start a new conversation
                    </p>
                  </div>
                </div>

                  {/* Empty draft conversation */}
                  <div className="flex flex-1 items-center justify-center">
                    <div className="max-w-sm px-5 text-center">
                      <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-default bg-surface-elevated">
                        <MessageSquareText
                          size={26}
                          className="text-text-secondary"
                          aria-hidden="true"
                        />
                      </div>

                      <h2 className="text-lg font-semibold">
                        Say hello to {selectedDraftName}
                      </h2>

                      <p className="mt-2 text-sm leading-6 text-text-secondary">
                        Send your first message to start this conversation.
                      </p>
                    </div>
                  </div>

                  {/* Temporarily disabled until first-message creation is implemented */}
                  <MessageComposer
                    editingMessage={null}
                    onSaveEdit={handleSaveEdit}
                    onCancelEdit={handleCancelEditing}
                    contactName={selectedDraftName}
                    onSend={handleSendMessage}
                    disabled={false}
                    replyingTo={null}
                    onCancelReply={() => setReplyingToMessage(null)}
                    onTypingChange={handleTypingChange}
                  />
                </div>
              ) : (
                <div className="flex flex-1 items-center justify-center">
                  <div className="max-w-sm text-center">
                    <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-default bg-surface-elevated">
                      <MessageSquareText
                        size={26}
                        className="text-text-secondary"
                        aria-hidden="true"
                      />
                    </div>

                    <h2 className="text-lg font-semibold">
                      Your conversations, all in one place
                    </h2>

                    <p className="mt-2 text-sm leading-6 text-text-secondary">
                      Select a conversation to start chatting.
                    </p>
                  </div>
                </div>
              )}
            </section>

            {isContactDetailsOpen &&
              selectedConversation &&
              (selectedConversation.type === "group" ? (
                <GroupDetails
                  isMuted={selectedConversation.isMuted ?? false}
                  onToggleMute={handleToggleGroupMute}
                  onLeaveGroup={() => setIsLeaveGroupConfirmationOpen(true)}
                  onEditName={() => setIsEditGroupNameOpen(true)}
                  onEditPhoto={() => setIsEditGroupPhotoOpen(true)}
                  photoUrl={selectedConversation.photoUrl}
                  onEditDescription={() => setIsEditGroupDescriptionOpen(true)}
                  onPromoteMember={handlePromoteGroupMember}
                  onDemoteMember={handleDemoteGroupAdmin}
                  onRemoveMember={handleRemoveGroupMember}
                  onAddMembers={() => setIsAddGroupMembersOpen(true)}
                  name={selectedConversation.name}
                  initials={selectedConversation.initials}
                  description={selectedConversation.description}
                  participants={selectedConversationParticipants}
                  createdBy={selectedConversation.createdBy}
                  onClose={() => setIsContactDetailsOpen(false)}
                  currentUserId={currentUserId}
                />
              ) : (
                <ContactDetails
                  name={selectedConversation.name}
                  initials={selectedConversation.initials}
                  onClose={() => setIsContactDetailsOpen(false)}
                />
              ))}
          </>
        )}

        {isCreateGroupOpen && (
          <CreateGroupDialog
            contacts={availableContactParticipants}
            onClose={() => setIsCreateGroupOpen(false)}
            onCreate={handleCreateGroup}
            isCreating={isCreatingGroup}
          />
        )}

        <CreateBroadcastDialog
          isOpen={isCreateBroadcastOpen}
          contacts={availableContactParticipants}
          onClose={() => setIsCreateBroadcastOpen(false)}
          onCreate={handleCreateBroadcast}
        />

        <ConfirmationModal
          isOpen={memberToRemove !== null}
          title="Remove group member?"
          description={`Are you sure you want to remove ${memberToRemove?.name ?? "this member"} from this group? They will no longer be able to participate in the conversation.`}
          confirmLabel="Remove member"
          destructive
          onConfirm={confirmRemoveGroupMember}
          onCancel={() => setMemberToRemove(null)}
        />

        {isNewConversationOpen && (
          <NewConversationDialog
            onClose={() => setIsNewConversationOpen(false)}
            onSelectType={handleSelectConversationType}
          />
        )}

        {isNewDirectConversationOpen && (
          <NewDirectConversationDialog
            contacts={availableContacts}
            onClose={() => setIsNewDirectConversationOpen(false)}
            onSelectContact={handleSelectDirectContact}
          />
        )}

        {isEditGroupDescriptionOpen &&
          selectedConversation?.type === "group" && (
            <EditGroupDescriptionDialog
              initialDescription={selectedConversation.description}
              onClose={() => setIsEditGroupDescriptionOpen(false)}
              onSave={handleSaveGroupDescription}
            />
          )}

        {isEditGroupPhotoOpen && selectedConversation?.type === "group" && (
          <EditGroupPhotoDialog
            onClose={() => setIsEditGroupPhotoOpen(false)}
            onSave={handleSaveGroupPhoto}
          />
        )}

        {selectedConversation?.type === "group" && (
          <EditGroupNameDialog
            isOpen={isEditGroupNameOpen}
            initialName={selectedConversation.name}
            onSave={handleSaveGroupName}
            onClose={() => setIsEditGroupNameOpen(false)}
          />
        )}

        {isAddGroupMembersOpen && selectedConversation?.type === "group" && (
          <AddGroupMembersDialog
            contacts={availableContactParticipants}
            existingMemberIds={selectedConversationParticipants.map(
              (participant) => participant.id,
            )}
            onClose={() => setIsAddGroupMembersOpen(false)}
            onAddMembers={handleAddGroupMembers}
            isAdding={isAddingGroupMembers}
          />
        )}

        {selectedBroadcast && (
          <RenameBroadcastDialog
            isOpen={isRenameBroadcastOpen}
            currentName={selectedBroadcast.name}
            onClose={() => setIsRenameBroadcastOpen(false)}
            onSave={handleRenameBroadcast}
          />
        )}

        {selectedBroadcast && (
          <EditBroadcastRecipientsDialog
            isOpen={isEditBroadcastRecipientsOpen}
            contacts={availableContactParticipants}
            selectedRecipientIds={selectedBroadcast.recipientIds}
            onClose={() => setIsEditBroadcastRecipientsOpen(false)}
            onSave={handleUpdateBroadcastRecipients}
          />
        )}

        {selectedBroadcast && (
          <DeleteBroadcastDialog
            isOpen={isDeleteBroadcastOpen}
            broadcastName={selectedBroadcast.name}
            onClose={() => setIsDeleteBroadcastOpen(false)}
            onConfirm={handleDeleteBroadcast}
          />
        )}

        {isStatusPrivacyOpen && (
          <div className="fixed inset-0 z-[100]">
            <StatusPrivacyScreen
              settings={statusPrivacy}
              contacts={sampleUsers}
              getVisibleStatuses={getVisibleMyStatuses}
              onSave={setStatusPrivacy}
              onBack={() => setIsStatusPrivacyOpen(false)}
            />
          </div>
        )}

        <ConfirmationModal
          isOpen={isLeaveGroupConfirmationOpen}
          title="Leave this group?"
          description="You will no longer receive messages or updates from this group."
          confirmLabel="Leave group"
          destructive
          onConfirm={handleLeaveGroup}
          onCancel={() => setIsLeaveGroupConfirmationOpen(false)}
        />
      </main>
    </AppShell>
  );
}
