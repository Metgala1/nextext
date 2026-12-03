
"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Moon, Sun, UserRound, Palette } from "lucide-react";

import { useTheme } from "@/components/theme-provider";
import { useAuth } from "@/contexts/auth-context";
import { ApiError } from "@/lib/api-client";

type SettingsSection = "profile" | "appearance";

export default function SettingsScreen() {
  const { theme, setTheme } = useTheme();
  const { user, updateProfile } = useAuth();

  const [activeSection, setActiveSection] =
    useState<SettingsSection>("profile");

  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);

  useEffect(() => {
    if (!user) return;

    setUsername(user.username ?? "");
    setDisplayName(user.displayName ?? "");
  }, [user]);

  async function handleProfileSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setIsSaving(true);
    setFeedback(null);

    try {
      await updateProfile({
        username: username.trim(),
        display_name: displayName.trim() || null,
      });

      setFeedback({
        type: "success",
        message: "Your profile has been updated.",
      });
    } catch (error) {
      setFeedback({
        type: "error",
        message:
          error instanceof ApiError
            ? error.message
            : "Unable to update your profile. Please try again.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <main className="flex min-w-0 flex-1 flex-col overflow-hidden bg-background p-6">
      <header className="mb-6 shrink-0">
        <h1 className="text-2xl font-semibold tracking-tight">
          Settings
        </h1>
        <p className="mt-2 text-sm text-text-secondary">
          Manage your account and personalize your NexText experience.
        </p>
      </header>

      <div className="flex min-h-0 min-w-0 flex-1 overflow-hidden rounded-default border border-border bg-surface">
        {/* Left settings navigation */}
        <SettingsSidebar
          activeSection={activeSection}
          onSectionChange={(section) => {
            setActiveSection(section);
            setFeedback(null);
          }}
        />

        {/* Right settings content */}
        <div className="min-w-0 flex-1 overflow-y-auto p-6">
          {activeSection === "profile" ? (
            <ProfileSettings
              user={user}
              username={username}
              displayName={displayName}
              isSaving={isSaving}
              feedback={feedback}
              onUsernameChange={setUsername}
              onDisplayNameChange={setDisplayName}
              onSubmit={handleProfileSave}
            />
          ) : (
            <AppearanceSettings
              theme={theme}
              setTheme={setTheme}
            />
          )}
        </div>
      </div>
    </main>
  );
}

function SettingsSidebar({
  activeSection,
  onSectionChange,
}: {
  activeSection: SettingsSection;
  onSectionChange: (section: SettingsSection) => void;
}) {
  const items = [
    {
      id: "profile" as const,
      label: "Profile",
      description: "Your personal information",
      icon: UserRound,
    },
    {
      id: "appearance" as const,
      label: "Appearance",
      description: "Theme preferences",
      icon: Palette,
    },
  ];

  return (
    <aside className="w-56 shrink-0 border-r border-border p-4">
      <h2 className="mb-4 px-3 text-xs font-semibold uppercase tracking-wider text-text-secondary">
        Preferences
      </h2>

      <nav aria-label="Settings sections" className="space-y-1">
        {items.map((item) => {
          const Icon = item.icon;
          const isActive = activeSection === item.id;

          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSectionChange(item.id)}
              aria-current={isActive ? "page" : undefined}
              className={`flex w-full items-start gap-3 rounded-default px-3 py-3 text-left transition-colors ${
                isActive
                  ? "bg-accent/10 text-accent"
                  : "text-text-secondary hover:bg-surface-elevated hover:text-foreground"
              }`}
            >
              <Icon size={18} className="mt-0.5 shrink-0" />

              <span className="min-w-0">
                <span className="block text-sm font-medium">
                  {item.label}
                </span>
                <span className="mt-1 block text-xs opacity-75">
                  {item.description}
                </span>
              </span>
            </button>
          );
        })}
      </nav>
    </aside>
  );
}

function ProfileSettings({
  user,
  username,
  displayName,
  isSaving,
  feedback,
  onUsernameChange,
  onDisplayNameChange,
  onSubmit,
}: {
  user: ReturnType<typeof useAuth>["user"];
  username: string;
  displayName: string;
  isSaving: boolean;
  feedback: {
    type: "success" | "error";
    message: string;
  } | null;
  onUsernameChange: (value: string) => void;
  onDisplayNameChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <section className="max-w-2xl">
      <header className="mb-6">
        <h2 className="text-lg font-semibold tracking-tight">
          Profile
        </h2>
        <p className="mt-1 text-sm text-text-secondary">
          Manage your personal information.
        </p>
      </header>

      <form
        onSubmit={onSubmit}
        className="rounded-default border border-border bg-background"
      >
        <div className="space-y-5 p-4">
          <div>
            <label
              htmlFor="profile-username"
              className="mb-2 block text-sm font-medium"
            >
              Username
            </label>

            <input
              id="profile-username"
              type="text"
              value={username}
              onChange={(event) => onUsernameChange(event.target.value)}
              required
              minLength={3}
              maxLength={30}
              autoComplete="username"
              className="w-full rounded-default border border-border bg-surface px-3 py-2.5 text-sm outline-none transition-colors focus:border-accent"
            />

            <p className="mt-1.5 text-xs text-text-secondary">
              Your unique username on NexText.
            </p>
          </div>

          <div>
            <label
              htmlFor="profile-display-name"
              className="mb-2 block text-sm font-medium"
            >
              Display name
            </label>

            <input
              id="profile-display-name"
              type="text"
              value={displayName}
              onChange={(event) => onDisplayNameChange(event.target.value)}
              maxLength={80}
              autoComplete="name"
              className="w-full rounded-default border border-border bg-surface px-3 py-2.5 text-sm outline-none transition-colors focus:border-accent"
            />

            <p className="mt-1.5 text-xs text-text-secondary">
              The name other people will see. Leave blank to use your username.
            </p>
          </div>

          <div>
            <label
              htmlFor="profile-phone"
              className="mb-2 block text-sm font-medium"
            >
              Phone number
            </label>

            <input
              id="profile-phone"
              type="tel"
              value={user?.phoneNumber ?? ""}
              readOnly
              className="w-full cursor-not-allowed rounded-default border border-border bg-surface-elevated px-3 py-2.5 text-sm text-text-secondary outline-none"
            />

            <p className="mt-1.5 text-xs text-text-secondary">
              Your verified phone number cannot be changed here.
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-3 border-t border-border p-4 sm:flex-row sm:items-center sm:justify-between">
          <div aria-live="polite">
            {feedback && (
              <p
                className={`text-sm ${
                  feedback.type === "success"
                    ? "text-accent"
                    : "text-red-500"
                }`}
              >
                {feedback.message}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSaving || !user}
            className="rounded-default bg-accent px-4 py-2.5 text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isSaving ? "Saving..." : "Save changes"}
          </button>
        </div>
      </form>
    </section>
  );
}

function AppearanceSettings({
  theme,
  setTheme,
}: {
  theme: string;
  setTheme: (theme: "light" | "dark") => void;
}) {
  return (
    <section className="max-w-2xl">
      <header className="mb-6">
        <h2 className="text-lg font-semibold tracking-tight">
          Appearance
        </h2>
        <p className="mt-1 text-sm text-text-secondary">
          Customize how NexText looks on this device.
        </p>
      </header>

      <div className="rounded-default border border-border bg-background">
        <div className="border-b border-border p-4">
          <h3 className="text-sm font-medium">Theme</h3>
          <p className="mt-1 text-sm text-text-secondary">
            Choose a light or dark appearance.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-3 p-4">
          <button
            type="button"
            aria-pressed={theme === "light"}
            onClick={() => setTheme("light")}
            className={`flex items-center gap-3 rounded-default border p-3 text-sm transition-colors ${
              theme === "light"
                ? "border-accent bg-accent/10 text-accent"
                : "border-border text-foreground hover:bg-surface-elevated"
            }`}
          >
            <Sun size={18} aria-hidden="true" />
            <span>Light</span>
          </button>

          <button
            type="button"
            aria-pressed={theme === "dark"}
            onClick={() => setTheme("dark")}
            className={`flex items-center gap-3 rounded-default border p-3 text-sm transition-colors ${
              theme === "dark"
                ? "border-accent bg-accent/10 text-accent"
                : "border-border text-foreground hover:bg-surface-elevated"
            }`}
          >
            <Moon size={18} aria-hidden="true" />
            <span>Dark</span>
          </button>
        </div>
      </div>
    </section>
  );
}
