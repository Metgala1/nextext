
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

const settingsItem: NavigationItem = {
  label: "Settings",
  icon: Settings,
};

export default function NavigationRail({
  activeItem,
  onNavigate,
  onOpenStarredMessages,
  onCreateGroup,
}: NavigationRailProps) {
  const { user, logout } = useAuth();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isMenuOpen) return;

    function handlePointerDown(event: PointerEvent) {
      if (!menuRef.current?.contains(event.target as Node)) {
        setIsMenuOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setIsMenuOpen(false);
    }

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isMenuOpen]);

  function handleSelect(label: string) {
    onNavigate(label);

    if (label === "Starred Messages") onOpenStarredMessages();
    if (label === "Group") onCreateGroup();
  }

  function renderItem({ label, icon: Icon }: NavigationItem) {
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

  return (
    <aside className="relative z-20 flex h-full min-h-screen w-[76px] shrink-0 flex-col items-center border-r border-border bg-surface py-5">
      {/* NexText logo */}
      <div
        role="img"
        aria-label="NexText"
        className="mb-9 flex h-11 w-11 items-center justify-center rounded-xl bg-accent text-xl font-extrabold tracking-tight text-[#06232d]"
      >
        N
      </div>

      {/* Main navigation */}
      <nav
        aria-label="Main navigation"
        className="flex flex-1 flex-col items-center gap-2"
      >
        {mainItems.map(renderItem)}

        <div className="mt-auto pt-4">
          {renderItem(settingsItem)}
        </div>
      </nav>

      {/* Theme toggle */}
      <div className="mt-4 border-t border-border pt-4">
        <ThemeToggle />
      </div>

      {/* Account menu */}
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
  );
}
