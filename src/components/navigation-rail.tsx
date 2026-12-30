
"use client";

import {
  MessageSquare,
  Users,
  Settings,
  Users2,
  CircleDashed,
  Star,
  RadioTower,
  Phone,
  LogOut,
  MoreHorizontal,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import ThemeToggle from "@/components/theme-toggle";
import { useAuth } from "@/contexts/auth-context";

type NavigationRailProps = {
  activeItem: string;
  onNavigate: (label: string) => void;
  onOpenStarredMessages: () => void;
  onCreateGroup: () => void;
  hideMobile?: boolean;
};

type NavigationItem = {
  label: string;
  icon: LucideIcon;
};

const mainItems: NavigationItem[] = [
  { label: "Messages", icon: MessageSquare },
  { label: "Contacts", icon: Users },
  { label: "Calls", icon: Phone },
  { label: "Group", icon: Users2 },
  { label: "Broadcast", icon: RadioTower },
  { label: "Status", icon: CircleDashed },
  { label: "Starred Messages", icon: Star },
];

const mobileItems: NavigationItem[] = [
  { label: "Messages", icon: MessageSquare },
  { label: "Contacts", icon: Users },
  { label: "Calls", icon: Phone },
  { label: "Status", icon: CircleDashed },
];

const moreItems: NavigationItem[] = [
  { label: "Group", icon: Users2 },
  { label: "Broadcast", icon: RadioTower },
  { label: "Starred Messages", icon: Star },
  { label: "Settings", icon: Settings },
];

const settingsItem: NavigationItem = {
  label: "Settings",
  icon: Settings,
};

export default function NavigationRail({
  activeItem,
  onNavigate,
  onOpenStarredMessages,
  onCreateGroup,
  hideMobile = false,
}: NavigationRailProps) {
  const { user, logout } = useAuth();

  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isMoreOpen, setIsMoreOpen] = useState(false);

  const menuRef = useRef<HTMLDivElement>(null);
  const moreRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isMenuOpen && !isMoreOpen) return;

    function handlePointerDown(event: PointerEvent) {
      const target = event.target as Node;

      if (
        !menuRef.current?.contains(target) &&
        !moreRef.current?.contains(target)
      ) {
        setIsMenuOpen(false);
        setIsMoreOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setIsMenuOpen(false);
        setIsMoreOpen(false);
      }
    }

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isMenuOpen, isMoreOpen]);

  function handleSelect(label: string) {
    setIsMoreOpen(false);
    setIsMenuOpen(false);

    onNavigate(label);

    if (label === "Starred Messages") onOpenStarredMessages();
    if (label === "Group") onCreateGroup();
  }

  function renderDesktopItem({ label, icon: Icon }: NavigationItem) {
    const isActive = activeItem === label;

    return (
      <button
        key={label}
        type="button"
        onClick={() => handleSelect(label)}
        aria-label={label}
        aria-current={isActive ? "page" : undefined}
        className={`group relative flex h-11 w-11 items-center justify-center rounded-xl transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
          isActive
            ? "bg-accent/12 text-accent"
            : "text-text-secondary hover:bg-surface-elevated hover:text-foreground"
        }`}
      >
        {isActive && (
          <span
            aria-hidden="true"
            className="absolute -left-[13px] h-5 w-[3px] rounded-r-full bg-accent"
          />
        )}

        <Icon
          size={20}
          strokeWidth={isActive ? 2 : 1.8}
          aria-hidden="true"
        />

        <span
          role="tooltip"
          className="pointer-events-none absolute left-full z-50 ml-3 whitespace-nowrap rounded-lg border border-border bg-surface-elevated px-3 py-2 text-xs font-medium text-foreground opacity-0 shadow-xl transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
        >
          {label}
        </span>
      </button>
    );
  }

  function renderMobileItem({ label, icon: Icon }: NavigationItem) {
    const isActive = activeItem === label;

    return (
      <button
        key={label}
        type="button"
        onClick={() => handleSelect(label)}
        aria-label={label}
        aria-current={isActive ? "page" : undefined}
        className={`flex min-w-0 flex-1 flex-col items-center justify-center gap-1 py-2 text-[11px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent ${
          isActive ? "text-accent" : "text-text-secondary"
        }`}
      >
        <Icon
          size={21}
          strokeWidth={isActive ? 2.2 : 1.8}
          aria-hidden="true"
        />
        <span>{label}</span>
      </button>
    );
  }

  function renderMoreItem({ label, icon: Icon }: NavigationItem) {
    const isActive = activeItem === label;

    return (
      <button
        key={label}
        type="button"
        onClick={() => handleSelect(label)}
        aria-current={isActive ? "page" : undefined}
        className={`flex h-11 w-full items-center gap-3 rounded-lg px-3 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
          isActive
            ? "bg-accent/10 text-accent"
            : "text-foreground hover:bg-surface"
        }`}
      >
        <Icon size={19} strokeWidth={1.8} aria-hidden="true" />
        <span>{label}</span>
      </button>
    );
  }

  return (
    <>
      {/* Desktop navigation rail */}
      <aside className="relative z-20 hidden h-full min-h-screen w-[76px] shrink-0 flex-col items-center border-r border-border bg-surface py-5 lg:flex">
        <div
          role="img"
          aria-label="NexText"
          className="mb-9 flex h-11 w-11 items-center justify-center rounded-xl bg-accent text-xl font-extrabold tracking-tight text-[#06232d]"
        >
          N
        </div>

        <nav
          aria-label="Main navigation"
          className="flex flex-1 flex-col items-center gap-2"
        >
          {mainItems.map(renderDesktopItem)}

          <div className="mt-auto pt-4">
            {renderDesktopItem(settingsItem)}
          </div>
        </nav>

        <div className="mt-4 border-t border-border pt-4">
          <ThemeToggle />
        </div>

        <div ref={menuRef} className="relative mt-3">
          <button
            type="button"
            onClick={() => setIsMenuOpen((open) => !open)}
            aria-label="Account menu"
            aria-expanded={isMenuOpen}
            className="flex h-10 w-10 items-center justify-center rounded-full border border-border bg-surface-elevated text-sm font-semibold uppercase text-foreground transition-colors hover:border-accent/50 hover:bg-surface-selected focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            {user?.name?.charAt(0) ?? "?"}
          </button>

          {isMenuOpen && (
            <div className="absolute bottom-0 left-full z-50 ml-3 w-56 rounded-xl border border-border bg-surface-elevated p-2 shadow-2xl">
              <div className="border-b border-border px-3 py-2">
                <p className="truncate text-sm font-semibold text-foreground">
                  {user?.name ?? "Not signed in"}
                </p>
                <p className="mt-0.5 text-xs text-text-secondary">
                  NexText account
                </p>
              </div>

              <button
                type="button"
                onClick={async () => {
                  await logout();
                }}
                disabled={!user}
                className="mt-2 flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-(--error-color) transition-colors hover:bg-surface disabled:cursor-not-allowed disabled:opacity-50"
              >
                <LogOut size={16} strokeWidth={1.8} aria-hidden="true" />
                <span>Log out</span>
              </button>
            </div>
          )}
        </div>
      </aside>

      {/* Mobile bottom navigation */}
      <nav
        aria-label="Mobile navigation"
        className={`fixed inset-x-0 bottom-0 z-40 border-t border-border bg-surface pb-[env(safe-area-inset-bottom)] ${hideMobile ? "hidden" : "flex"} lg:hidden`}
      >
        {mobileItems.map(renderMobileItem)}

        <div ref={moreRef} className="relative flex min-w-0 flex-1">
          <button
            type="button"
            onClick={() => setIsMoreOpen((open) => !open)}
            aria-label="More navigation options"
            aria-expanded={isMoreOpen}
            className={`flex w-full flex-col items-center justify-center gap-1 py-2 text-[11px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent ${
              isMoreOpen || moreItems.some((item) => item.label === activeItem)
                ? "text-accent"
                : "text-text-secondary"
            }`}
          >
            {isMoreOpen ? (
              <X size={21} strokeWidth={1.8} aria-hidden="true" />
            ) : (
              <MoreHorizontal size={21} strokeWidth={1.8} aria-hidden="true" />
            )}
            <span>More</span>
          </button>

          {isMoreOpen && (
            <div className="absolute bottom-full right-2 mb-2 w-60 rounded-xl border border-border bg-surface-elevated p-2 shadow-2xl">
              <div className="mb-2 border-b border-border px-3 py-2">
                <p className="text-xs font-medium text-text-secondary">
                  MORE FROM NEXText
                </p>
              </div>

              <div className="space-y-1">
                {moreItems.map(renderMoreItem)}
              </div>

              <div className="mt-2 flex items-center justify-between border-t border-border px-3 pt-3">
                <span className="text-sm text-text-secondary">Appearance</span>
                <ThemeToggle />
              </div>

              <div className="relative mt-2 border-t border-border pt-2">
                <button
                  type="button"
                  onClick={() => setIsMenuOpen((open) => !open)}
                  aria-expanded={isMenuOpen}
                  className="flex h-11 w-full items-center gap-3 rounded-lg px-3 text-sm text-foreground transition-colors hover:bg-surface"
                >
                  <span className="flex size-8 items-center justify-center rounded-full border border-border bg-surface text-xs font-semibold uppercase">
                    {user?.name?.charAt(0) ?? "?"}
                  </span>
                  <span className="min-w-0 flex-1 truncate text-left">
                    {user?.name ?? "Account"}
                  </span>
                </button>

                {isMenuOpen && (
                  <div className="absolute bottom-full right-0 z-50 mb-2 w-56 rounded-xl border border-border bg-surface-elevated p-2 shadow-2xl">
                    <div className="border-b border-border px-3 py-2">
                      <p className="truncate text-sm font-semibold text-foreground">
                        {user?.name ?? "Not signed in"}
                      </p>
                      <p className="mt-0.5 text-xs text-text-secondary">
                        NexText account
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={async () => {
                        await logout();
                      }}
                      disabled={!user}
                      className="mt-2 flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-(--error-color) transition-colors hover:bg-surface disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <LogOut size={16} strokeWidth={1.8} aria-hidden="true" />
                      <span>Log out</span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </nav>
    </>
  );
}
