
"use client";

import {
  MessageSquare,
  Users,
  Settings,
  UserGroup,
  CircleDashed,
  Star,
  RadioTower,
  Phone,
  type LucideIcon,
} from "lucide-react";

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

const navigationItems: NavigationItem[] = [
  { label: "Messages", icon: MessageSquare },
  { label: "Contacts", icon: Users },
  { label: "Calls", icon: Phone},
  { label: "Group", icon: UserGroup },
  { label: "Broadcast", icon: RadioTower },
  { label: "Status", icon: CircleDashed },
  { label: "Starred Messages", icon: Star },
  { label: "Settings", icon: Settings },
  
];

export default function NavigationRail({
  activeItem,
  onNavigate,
  onOpenStarredMessages,
  onCreateGroup,
}: NavigationRailProps) {
  const {user} = useAuth()

  return (
    <aside className="flex h-full min-h-screen w-60 shrink-0 flex-col border-r border-border bg-surface p-4">
      <div className="mb-8 flex h-10 items-center gap-3 px-2">
        <div className="flex size-9 items-center justify-center rounded-default bg-accent text-sm font-bold text-white">
          NT
        </div>

        <span className="text-lg font-semibold tracking-tight">
          NexText
        </span>
      </div>

      <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-wider text-text-secondary">
        Next actions
      </p>

      <nav aria-label="Main navigation" className="flex flex-col gap-1">
        {navigationItems.map(({ label, icon: Icon }) => {
          const isActive = activeItem === label;

          return (
            <button
              key={label}
              type="button"
              onClick={() => {
              onNavigate(label)

              if (label === "Starred Messages") {
                onOpenStarredMessages();
              }

              if(label == "Group") {
                onCreateGroup()
              }

            }}
              aria-current={isActive ? "page" : undefined}
              className={`flex h-11 items-center gap-3 rounded-default px-3 text-sm transition-colors ${
                isActive
                  ? "bg-accent/15 font-medium text-accent"
                  : "text-text-secondary hover:bg-surface-elevated hover:text-foreground"
              }`}
            >
              <Icon size={19} strokeWidth={1.8} aria-hidden="true" />
              <span>{label}</span>
            </button>
          );
        })}
      </nav>

      <div className="mt-auto border-t border-border pt-4">
        <div className="rounded-default bg-surface-elevated p-3">
          <p className="text-sm font-medium">Connected as {user?.name ?? "Not signed in"}</p>
          <p className="mt-1 text-xs text-text-secondary">
            Stay connected.
          </p>
        </div>
      </div>
    </aside>
  );
}

