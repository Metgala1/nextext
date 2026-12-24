import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  Check,
  CheckCheck,
  MoreVertical,
  Star,
  Forward,
} from "lucide-react";

import type { Message, MessageStatus } from "@/data/messages";
import MessageActionsMenu from "./message-actions";
import type { MessageAction } from "./message-actions";
import ReactionPicker from "./reaction-picker";
import type { ConversationParticipant } from "@/data/conversation";
import StatusReplyPreview from "@/components/status-reply-preview";
import MessageAttachments from "./message-attachments";

type MessageListProps = {
  messages: Message[];
  searchQuery?: string;
  activeSearchMessageId?: string | null;
  onReply: (message: Message) => void;
  contactName: string;
  onReact: (messageId: string, emoji: string) => void;
  onStar: (messageId: string) => void;
  jumpToMessageId?: string | null;
  onMessageJumped?: () => void;
  onForward?: (message: Message) => void;
  onDelete: (message: Message) => void;
  onEdit: (message: Message) => void;
  onPin: (message: Message) => void;
  participants: ConversationParticipant[];
  isGroup: boolean;
  currentUserId: string;
  onLoadOlderMessages: () => Promise<void>;
  hasOlderMessages: boolean;
  isLoadingOlderMessages: boolean;
  onMessageRead: (messageId: string) => boolean;
};

type ScrollAnchor = {
  messageId: string | null;
  offsetTop: number;
  messageCount: number;
  scrollHeight: number;
  scrollTop: number;
};

function MessageStatusIndicator({
  status,
}: {
  status?: MessageStatus;
}) {
  if (!status) return null;

  if (status === "sent") {
    return (
      <Check
        size={14}
        strokeWidth={2.5}
        className="shrink-0 text-white"
        aria-label="Sent"
      />
    );
  }

  return (
    <CheckCheck
      size={16}
      strokeWidth={2.5}
      className={`shrink-0 ${
        status === "read"
          ? "text-read-tick"
          : "text-bubble-out-meta"
      }`}
      aria-label={status === "read" ? "Read" : "Delivered"}
    />
  );
}

function highlightText(
  text: string,
  query: string,
  isActive: boolean,
) {
  const trimmedQuery = query.trim();

  if (!trimmedQuery) return text;

  const escapedQuery = trimmedQuery.replace(
    /[.*+?^${}()|[\]\\]/g,
    "\\$&",
  );

  const parts = text.split(
    new RegExp(`(${escapedQuery})`, "gi"),
  );

  return parts.map((part, index) => {
    const isMatch = index % 2 === 1;

    if (!isMatch) return part;

    return (
      <mark
        key={index}
        className={`rounded-sm bg-accent/25 text-foreground ${
          isActive ? "ring-2 ring-accent/70" : ""
        }`}
      >
        {part}
      </mark>
    );
  });
}

export default function MessageList({
  messages,
  searchQuery = "",
  activeSearchMessageId = null,
  onReply,
  contactName,
  onReact,
  onStar,
  jumpToMessageId,
  onMessageJumped,
  onForward,
  onDelete,
  onEdit,
  onPin,
  participants,
  isGroup,
  currentUserId,
  onLoadOlderMessages,
  hasOlderMessages,
  isLoadingOlderMessages,
  onMessageRead,
}: MessageListProps) {
  // --------------------------------------------------
  // Scroll references
  // --------------------------------------------------

  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const readAcknowledgedMessageIdsRef = useRef<Set<string>>(
  new Set(),
  );

  const onMessageReadRef = useRef(onMessageRead);

  const hasInitiallyScrolledRef = useRef(false);
  const wasAtBottomRef = useRef(true);

  const isPrependingMessagesRef = useRef(false);
  const isRequestingOlderMessagesRef = useRef(false);

  // Pagination starts CLOSED. It only opens after the user
  // has manually scrolled away from the top (scrollTop > 80),
  // so nothing can load on mount.
  const canLoadOlderMessagesRef = useRef(false);

  // Last known scrollTop, used to detect scroll direction.
  const lastScrollTopRef = useRef(0);

  // Only genuine user input is allowed to trigger pagination.
  const isUserScrollIntentRef = useRef(false);

  // Prevent programmatic scroll restoration from being
  // interpreted as user scrolling.
  const isProgrammaticScrollRef = useRef(false);

  const userScrollIntentTimeoutRef =
    useRef<ReturnType<typeof setTimeout> | null>(null);

  const pendingScrollAnchorRef =
    useRef<ScrollAnchor | null>(null);

  const isLoadingOlderMessagesRef = useRef(
    isLoadingOlderMessages,
  );

  isLoadingOlderMessagesRef.current = isLoadingOlderMessages;

  const previousLastMessageIdRef = useRef<string | null>(
    messages[messages.length - 1]?.id ?? null,
  );

  const longPressTimerRef =
    useRef<ReturnType<typeof setTimeout> | null>(null);

  // Always call the latest onMessageJumped without making
  // the jump effect depend on it.
  const onMessageJumpedRef = useRef(onMessageJumped);

  useEffect(() => {
    onMessageJumpedRef.current = onMessageJumped;
  }, [onMessageJumped]);

  // --------------------------------------------------
  // Message interaction state
  // --------------------------------------------------

  const [openMessageMenuId, setOpenMessageMenuId] =
    useState<string | null>(null);

  const [
    activeReactionPickerMessageId,
    setActiveReactionPickerMessageId,
  ] = useState<string | null>(null);

  const [highlightedMessageId, setHighlightedMessageId] =
    useState<string | null>(null);

  // --------------------------------------------------
  // Programmatic scroll helper
  // --------------------------------------------------

  function setProgrammaticScroll(
    container: HTMLDivElement,
    scrollTop: number,
  ) {
    isProgrammaticScrollRef.current = true;

    container.scrollTop = scrollTop;

    // Keep direction tracking in sync with our own scrolling.
    lastScrollTopRef.current = container.scrollTop;

    // Scroll events caused by changing scrollTop can arrive
    // after the current render. Keep the suppression active
    // across two animation frames.
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        isProgrammaticScrollRef.current = false;
      });
    });
  }

  // --------------------------------------------------
  // Record actual user scroll intent
  // --------------------------------------------------

  function registerUserScrollIntent() {
    isUserScrollIntentRef.current = true;

    if (userScrollIntentTimeoutRef.current) {
      clearTimeout(userScrollIntentTimeoutRef.current);
    }

    // If the input does not produce a scroll event,
    // discard the intent so a later programmatic scroll
    // cannot accidentally use it.
    userScrollIntentTimeoutRef.current = setTimeout(() => {
      isUserScrollIntentRef.current = false;
    }, 500);
  }

  // --------------------------------------------------
  // Initial positioning, new messages and pagination.
  // --------------------------------------------------

  useLayoutEffect(() => {
    const container = scrollContainerRef.current;

    if (!container) return;

    if (messages.length === 0) {
      hasInitiallyScrolledRef.current = false;
      wasAtBottomRef.current = true;
      previousLastMessageIdRef.current = null;
      return;
    }

    // ------------------------------------------------
    // Older messages have been prepended.
    // Restore the position of the message that was
    // visible before the request.
    // ------------------------------------------------

    if (isPrependingMessagesRef.current) {
      const pendingAnchor = pendingScrollAnchorRef.current;

      if (
        pendingAnchor &&
        messages.length > pendingAnchor.messageCount
      ) {
        let restored = false;

        if (pendingAnchor.messageId) {
          const anchorElement = document.getElementById(
            `message-${pendingAnchor.messageId}`,
          );

          if (anchorElement) {
            const containerRect =
              container.getBoundingClientRect();

            const newOffsetTop =
              anchorElement.getBoundingClientRect().top -
              containerRect.top;

            const offsetDifference =
              newOffsetTop - pendingAnchor.offsetTop;

            setProgrammaticScroll(
              container,
              container.scrollTop + offsetDifference,
            );

            restored = true;
          }
        }

        // Fallback in case the previous anchor is no longer
        // present in the rendered message list.
        if (!restored) {
          const heightDifference =
            container.scrollHeight -
            pendingAnchor.scrollHeight;

          setProgrammaticScroll(
            container,
            pendingAnchor.scrollTop + heightDifference,
          );
        }

        pendingScrollAnchorRef.current = null;
        isPrependingMessagesRef.current = false;
        isRequestingOlderMessagesRef.current = false;

        // Do not rearm pagination here.
        // The user must manually scroll away from the top
        // and return before another page can be requested.
        canLoadOlderMessagesRef.current = false;

        wasAtBottomRef.current = false;

        return;
      }

      // The request finished without adding new messages.
      // Unlock pagination, but keep the gate closed until
      // the user manually scrolls away and returns.
      if (!isLoadingOlderMessagesRef.current) {
        pendingScrollAnchorRef.current = null;
        isPrependingMessagesRef.current = false;
        isRequestingOlderMessagesRef.current = false;
        canLoadOlderMessagesRef.current = false;
      }

      return;
    }

    // ------------------------------------------------
    // First load: show the newest messages.
    // ------------------------------------------------

    if (!hasInitiallyScrolledRef.current) {
      setProgrammaticScroll(
        container,
        container.scrollHeight,
      );

      hasInitiallyScrolledRef.current = true;
      wasAtBottomRef.current = true;

      previousLastMessageIdRef.current =
        messages[messages.length - 1]?.id ?? null;

      return;
    }

    // ------------------------------------------------
    // New messages: follow them only if the user was
    // already at the bottom.
    // ------------------------------------------------

    const latestMessageId =
      messages[messages.length - 1]?.id ?? null;

    const hasNewLastMessage =
      latestMessageId !== previousLastMessageIdRef.current;

    previousLastMessageIdRef.current = latestMessageId;

    if (hasNewLastMessage && wasAtBottomRef.current) {
      setProgrammaticScroll(
        container,
        container.scrollHeight,
      );
    }
  }, [messages.length, isLoadingOlderMessages]);

  // --------------------------------------------------
  // Jump to a specific message.
  // Only runs when the target changes, not on every
  // messages update.
  // --------------------------------------------------

  useEffect(() => {
    if (!jumpToMessageId) return;

    const targetMessage = document.getElementById(
      `message-${jumpToMessageId}`,
    );

    if (!targetMessage) return;

    targetMessage.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });

    setHighlightedMessageId(jumpToMessageId);
    onMessageJumpedRef.current?.();
  }, [jumpToMessageId]);

  useEffect(() => {
    onMessageReadRef.current = onMessageRead;
  }, [onMessageRead]);

  useEffect(() => {
  const container = scrollContainerRef.current;

  if (!container) return;

  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting || entry.intersectionRatio < 0.5) {
          continue;
        }

        const messageId = (
          entry.target as HTMLElement
        ).dataset.messageId;

        if (!messageId) continue;

        const message = messages.find(
          (item) => item.id === messageId,
        );

        if (!message) continue;

        const isMine = message.senderId
          ? message.senderId === currentUserId
          : message.sender === "me";

        if (isMine) continue;

        if (
          readAcknowledgedMessageIdsRef.current.has(messageId)
        ) {
          continue;
        }

        const wasSent = onMessageReadRef.current(messageId);

        if (wasSent) {
          readAcknowledgedMessageIdsRef.current.add(messageId);
        }
      }
    },
    {
      root: container,
      threshold: 0.5,
    },
  );

  const messageElements =
    container.querySelectorAll<HTMLElement>(
      "[data-message-id]",
    );

  messageElements.forEach((element) => {
    observer.observe(element);
  });

  return () => observer.disconnect();
}, [messages, currentUserId]);

  // Remove the "jumped to" highlight after a few seconds.
  useEffect(() => {
    if (!highlightedMessageId) return;

    const timeoutId = setTimeout(() => {
      setHighlightedMessageId(null);
    }, 4000);

    return () => clearTimeout(timeoutId);
  }, [highlightedMessageId]);

  // Handle clicking a reply preview.
  function handleJumpToMessage(messageId: string) {
    const targetMessage = document.getElementById(
      `message-${messageId}`,
    );

    if (!targetMessage) return;

    targetMessage.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });

    setHighlightedMessageId(messageId);
  }

  function openMenuFor(messageId: string | null) {
    setActiveReactionPickerMessageId(null);
    setOpenMessageMenuId(messageId);
  }

  function handleMessageContextMenu(
    event: React.MouseEvent<HTMLDivElement>,
    messageId: string,
  ) {
    event.preventDefault();
    openMenuFor(messageId);
  }

  function handleTouchStart(messageId: string) {
    longPressTimerRef.current = setTimeout(() => {
      openMenuFor(messageId);
      longPressTimerRef.current = null;
    }, 500);
  }

  function handleTouchEnd() {
    if (longPressTimerRef.current) {
      clearTimeout(longPressTimerRef.current);
      longPressTimerRef.current = null;
    }
  }

  // --------------------------------------------------
  // Handle message actions.
  // --------------------------------------------------

  async function handleMessageAction(
    message: Message,
    action: MessageAction,
  ) {
    setOpenMessageMenuId(null);

    if (action === "reply") {
      onReply(message);
      return;
    }

    if (action === "react") {
      setActiveReactionPickerMessageId(message.id);
      return;
    }

    if (action === "star") {
      onStar(message.id);
      return;
    }

    if (action === "forward") {
      onForward?.(message);
      return;
    }

    if (action === "delete") {
      onDelete(message);
      return;
    }

    if (action === "pin" || action === "unpin") {
      onPin(message);
      return;
    }

    if (action === "edit") {
      if (message.sender !== "me") return;

      onEdit(message);
      return;
    }

    if (action === "copy") {
      try {
        await navigator.clipboard.writeText(message.text);
      } catch (error) {
        console.error("Failed to copy message:", error);
      }
    }
  }

  // --------------------------------------------------
  // Close menus on outside click or Escape.
  // --------------------------------------------------

  useEffect(() => {
    if (!openMessageMenuId && !activeReactionPickerMessageId) {
      return;
    }

    function closePopups() {
      setOpenMessageMenuId(null);
      setActiveReactionPickerMessageId(null);
    }

    function handlePointerDown(event: PointerEvent) {
      const target = event.target;

      if (
        target instanceof Element &&
        !target.closest("[data-message-menu-root]")
      ) {
        closePopups();
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        closePopups();
      }
    }

    document.addEventListener(
      "pointerdown",
      handlePointerDown,
      true,
    );

    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener(
        "pointerdown",
        handlePointerDown,
        true,
      );

      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [openMessageMenuId, activeReactionPickerMessageId]);

  // --------------------------------------------------
  // Scroll to an active search result.
  // --------------------------------------------------

  useEffect(() => {
    if (!activeSearchMessageId) return;

    document
      .getElementById(`message-${activeSearchMessageId}`)
      ?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
  }, [activeSearchMessageId]);

  // --------------------------------------------------
  // Pagination: load older messages near the top,
  // only when the user manually scrolls UP into it.
  // --------------------------------------------------

  function handleScroll() {
    const container = scrollContainerRef.current;

    if (!container) return;

    // Track direction before any early return so the
    // value never goes stale.
    const currentScrollTop = container.scrollTop;
    const previousScrollTop = lastScrollTopRef.current;
    lastScrollTopRef.current = currentScrollTop;

    if (!hasInitiallyScrolledRef.current) return;

    // Ignore scroll events caused by our own scroll
    // restoration or automatic positioning.
    if (isProgrammaticScrollRef.current) return;

    // Ignore scroll events that were not preceded by
    // actual user input (wheel or touch).
    if (!isUserScrollIntentRef.current) return;

    isUserScrollIntentRef.current = false;

    if (userScrollIntentTimeoutRef.current) {
      clearTimeout(userScrollIntentTimeoutRef.current);
      userScrollIntentTimeoutRef.current = null;
    }

    const distanceFromBottom =
      container.scrollHeight -
      currentScrollTop -
      container.clientHeight;

    wasAtBottomRef.current = distanceFromBottom < 150;

    // The user has moved away from the top.
    // Another page can now be requested if they return.
    if (currentScrollTop > 80) {
      canLoadOlderMessagesRef.current = true;
      return;
    }

    // Only load when the user is actively scrolling UP
    // into the top, not when something else moved us there.
    if (currentScrollTop >= previousScrollTop) return;

    // We are at the top. Check all pagination guards.
    if (!canLoadOlderMessagesRef.current) return;
    if (!hasOlderMessages) return;
    if (isLoadingOlderMessagesRef.current) return;
    if (isRequestingOlderMessagesRef.current) return;

    // Close the gate immediately before requesting.
    canLoadOlderMessagesRef.current = false;
    isRequestingOlderMessagesRef.current = true;
    isPrependingMessagesRef.current = true;

    // Find the first visible message so we can preserve
    // its exact position after older messages are added.
    const containerRect = container.getBoundingClientRect();

    const messageElements =
      container.querySelectorAll<HTMLElement>(
        '[id^="message-"]',
      );

    const anchorElement = Array.from(messageElements).find(
      (element) =>
        element.getBoundingClientRect().bottom >
        containerRect.top,
    );

    pendingScrollAnchorRef.current = {
      messageId: anchorElement
        ? anchorElement.id.replace("message-", "")
        : null,
      offsetTop: anchorElement
        ? anchorElement.getBoundingClientRect().top -
          containerRect.top
        : 0,
      messageCount: messages.length,
      scrollHeight: container.scrollHeight,
      scrollTop: container.scrollTop,
    };

    void onLoadOlderMessages().catch((error) => {
      pendingScrollAnchorRef.current = null;
      isPrependingMessagesRef.current = false;
      isRequestingOlderMessagesRef.current = false;

      // Require another manual scroll cycle before retrying.
      canLoadOlderMessagesRef.current = false;

      console.error("Pagination request failed:", error);
    });
  }

  // --------------------------------------------------
  // Clean up timers when unmounting.
  // --------------------------------------------------

  useEffect(() => {
    return () => {
      if (longPressTimerRef.current) {
        clearTimeout(longPressTimerRef.current);
      }

      if (userScrollIntentTimeoutRef.current) {
        clearTimeout(userScrollIntentTimeoutRef.current);
      }
    };
  }, []);

  // --------------------------------------------------
  // Render.
  // --------------------------------------------------

  return (
    <div
      ref={scrollContainerRef}
      onScroll={handleScroll}
      onWheel={registerUserScrollIntent}
      onTouchMove={registerUserScrollIntent}
      role="log"
      aria-label="Messages"
      // Stop the browser from adjusting scroll on its own,
      // since we restore the position manually.
      style={{ overflowAnchor: "none" }}
    className="relative flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto bg-transparent px-6 pb-25 pt-6"
    >
      {isLoadingOlderMessages && (
        <div className="pointer-events-none absolute left-0 right-0 top-2 z-10 flex justify-center">
          <span className="rounded-full border border-border bg-surface px-3 py-1.5 text-xs text-text-secondary shadow-sm">
            Loading older messages...
          </span>
        </div>
      )}

      {messages.map((message) => {
        const isMine = message.senderId
          ? message.senderId === currentUserId
          : message.sender === "me";

        const messageSender = participants.find(
          (participant) =>
            participant.id === message.senderId,
        );

        const senderName = isMine
          ? "You"
          : (messageSender?.name ?? contactName);

        const isReplyTargetMissing =
          Boolean(message.replyTo) &&
          !messages.some(
            (originalMessage) =>
              originalMessage.id === message.replyTo,
          );

        const isActive =
          activeSearchMessageId === message.id;

        const isMenuOpen =
          openMessageMenuId === message.id;

        const isReactionPickerOpen =
          activeReactionPickerMessageId === message.id;

        const optionsControl = (
          <div
            data-message-menu-root
            className="relative self-center"
          >
            <button
              type="button"
              aria-label="Message options"
              aria-expanded={isMenuOpen}
              onClick={() =>
                openMenuFor(
                  isMenuOpen ? null : message.id,
                )
              }
              className={`self-center rounded-md p-1.5 text-text-secondary transition-opacity hover:bg-surface-elevated hover:text-foreground focus:opacity-100 group-hover:opacity-100 ${
                isMenuOpen || isReactionPickerOpen
                  ? "opacity-100"
                  : "opacity-0"
              }`}
            >
              <MoreVertical size={18} />
            </button>

            {isMenuOpen && (
              <MessageActionsMenu
                isPinned={Boolean(message.pinnedAt)}
                isOwnMessage={
                  message.senderId
                    ? message.senderId === currentUserId
                    : message.sender === "me"
                }
                onAction={(action: MessageAction) =>
                  handleMessageAction(message, action)
                }
              />
            )}

            {isReactionPickerOpen && (
              <div
                className={`absolute bottom-full z-50 mb-2 ${
                  isMine ? "right-0" : "left-0"
                }`}
              >
                <ReactionPicker
                  onSelect={(emoji) => {
                    onReact(message.id, emoji);
                    setActiveReactionPickerMessageId(null);
                  }}
                />
              </div>
            )}
          </div>
        );

        return (
          <div
            id={`message-${message.id}`}
            key={message.id}
            data-message-id={message.id}
            onContextMenu={(event) =>
              handleMessageContextMenu(event, message.id)
            }
            onTouchStart={() =>
              handleTouchStart(message.id)
            }
            onTouchEnd={handleTouchEnd}
            onTouchMove={handleTouchEnd}
            onTouchCancel={handleTouchEnd}
            className={`group relative flex gap-1 ${
              isMine ? "justify-end" : "justify-start"
            }`}
          >
            {/* My messages: options on the left of the bubble */}
            {isMine && optionsControl}

            {/* Message bubble and reactions */}
            <div
              className={`flex max-w-[75%] flex-col ${
                isMine ? "items-end" : "items-start"
              }`}
            >
             <div
              className={`${
                message.attachments?.length &&
                !message.text.trim() &&
                message.attachments.every(
                  (attachment) => attachment.mediaType === "image",
                )
                  ? "overflow-hidden rounded-[14px] p-0"
                  : "rounded-[14px] px-4 py-3"
              } ${
                isMine
                  ? "bg-bubble-out text-bubble-out-meta"
                  : "bg-bubble-in text-foreground"
              } ${
                  highlightedMessageId === message.id
                    ? "ring-2 ring-accent/70 ring-offset-2 ring-offset-background"
                    : ""
                }`}
              >
                {isGroup && !isMine && (
                  <p className="mb-1 text-xs font-semibold text-accent">
                    {senderName}
                  </p>
                )}

                {message.replyToStatusPreview && (
                  <StatusReplyPreview
                    preview={message.replyToStatusPreview}
                  />
                )}

                {message.replyTo && (
                  <button
                    type="button"
                    onClick={() =>
                      handleJumpToMessage(message.replyTo!)
                    }
                    className="mb-2 block w-full rounded-md border-l-2 border-accent bg-black/10 px-3 py-2 text-left transition-colors hover:bg-black/20"
                    aria-label="Jump to original message"
                  >
                    <p className="mb-1 text-xs font-semibold text-accent">
                      {message.replyToSenderId
                        ? message.replyToSenderId === currentUserId
                          ? "You"
                          : (participants.find(
                              (participant) =>
                                participant.id ===
                                message.replyToSenderId,
                            )?.name ?? contactName)
                        : message.replyToSender === "me"
                          ? "You"
                          : contactName}
                    </p>

                    {isReplyTargetMissing ? (
                      <p className="text-xs italic text-text-secondary">
                        Original message deleted
                      </p>
                    ) : (
                      <p className="line-clamp-2 text-xs text-text-secondary">
                        {message.replyToText}
                      </p>
                    )}
                  </button>
                )}

                {message.editedAt && (
                  <span className="ml-2 text-[10px] italic text-text-secondary">
                    Edited
                  </span>
                )}

                {(message.isForwarded || message.forwardedFrom) && (
                  <div
                    className={`mb-1 flex items-center gap-1 text-xs italic ${
                      isMine
                        ? "text-white/80"
                        : "text-text-secondary"
                    }`}
                  >
                    <Forward size={12} />
                    <span>Forwarded</span>
                  </div>
                )}

                {message.attachments && message.attachments.length > 0 && (
                  <MessageAttachments
                    attachments={message.attachments}
                    isMine={isMine}
                  />
                )}

                <p className="whitespace-pre-wrap break-words text-[14px] leading-[21px]">
                  {highlightText(
                    message.text,
                    searchQuery,
                    isActive,
                  )}
                </p>

                <div className="mt-1 flex items-center justify-end gap-1.5">
                  <span
                    className={`text-[12px] font-medium leading-4 ${
                      isMine
                        ? "text-bubble-out-meta/75"
                        : "text-text-tertiary"
                    }`}
                  >
                    {message.timestamp}
                  </span>

                  {message.starredBy?.includes(currentUserId) && (
                    <Star
                      size={12}
                      className="shrink-0 fill-current text-amber-400"
                      aria-label="Starred message"
                    />
                  )}

                  {isMine && (
                    <MessageStatusIndicator
                      status={message.status}
                    />
                  )}
                </div>
              </div>

              {message.reactions &&
                message.reactions.length > 0 && (
                  <div className="mt-1 flex flex-wrap gap-1">
                    {Object.entries(
                      message.reactions.reduce<
                        Record<
                          string,
                          {
                            count: number;
                            reactedByMe: boolean;
                          }
                        >
                      >((groups, reaction) => {
                        const group =
                          groups[reaction.emoji] ?? {
                            count: 0,
                            reactedByMe: false,
                          };

                        group.count += 1;

                        if (
                          reaction.userId === currentUserId
                        ) {
                          group.reactedByMe = true;
                        }

                        groups[reaction.emoji] = group;

                        return groups;
                      }, {}),
                    ).map(([emoji, group]) => (
                      <button
                        key={emoji}
                        type="button"
                        aria-label={`React with ${emoji}. ${group.count} reactions`}
                        onClick={() =>
                          onReact(message.id, emoji)
                        }
                        className={`flex items-center gap-1 rounded-full border px-2 py-1 text-xs transition-colors hover:border-accent ${
                          group.reactedByMe
                            ? "border-accent bg-accent/10"
                            : "border-border bg-surface"
                        }`}
                      >
                        <span>{emoji}</span>
                        <span className="text-text-secondary">
                          {group.count}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
            </div>

            {/* Their messages: options on the right of the bubble */}
            {!isMine && optionsControl}
          </div>
        );
      })}
    </div>
  );
}
