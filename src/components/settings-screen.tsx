"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Moon, Sun, UserRound, Palette, Save } from "lucide-react";

import { useTheme } from "@/components/theme-provider";
import { useAuth } from "@/contexts/auth-context";
import { ApiError } from "@/lib/api-client";

type SettingsSection = "profile" | "appearance";

type Feedback = { type: "success" | "error"; message: string } | null;

const INPUT_CLASS =
  "h-11 w-full rounded-xl border border-border px-3.5 text-sm outline-none transition-colors";

function getInitial(name?: string | null) {
  return name?.trim().charAt(0).toUpperCase() || "?";
}

export default function SettingsScreen() {
  const { theme, setTheme } = useTheme();
  const { user, updateProfile } = useAuth();

  const [activeSection, setActiveSection] = useState<SettingsSection>("profile");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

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

      setFeedback({ type: "success", message: "Your profile has been updated." });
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
    <main className="flex min-w-0 flex-1 flex-col overflow-y-auto bg-background md:flex-row md:overflow-hidden">
      <SettingsSidebar
        user={user}
        activeSection={activeSection}
        onSectionChange={(section) => {
          setActiveSection(section);
          setFeedback(null);
        }}
      />

      <div className="min-w-0 flex-1 px-8 py-12 md:overflow-y-auto">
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
          <AppearanceSettings theme={theme} setTheme={setTheme} />
        )}
      </div>
    </main>
  );
}

function SettingsSidebar({
  user,
  activeSection,
  onSectionChange,
}: {
  user: ReturnType<typeof useAuth>["user"];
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

  const name = user?.displayName || user?.username;

  return (
    <aside className="w-full shrink-0 border-b border-border px-4 py-6 md:w-[420px] md:overflow-y-auto md:border-b-0 md:border-r">
      <header className="px-2">
        <h1 className="text-[26px] font-bold leading-tight text-foreground">Settings</h1>
        <p className="text-[13px] text-text-secondary">Your account and preferences</p>
      </header>

      <div className="my-5 flex items-center gap-3.5 rounded-[14px] bg-surface p-3">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-[#9fd8b4] font-bold text-[#0c2e1b]">
          {getInitial(name)}
        </span>
        <span className="min-w-0">
          <span className="block truncate font-semibold text-foreground">{name}</span>
          <span className="block truncate text-[13px] text-text-secondary">{user?.phoneNumber}</span>
        </span>
      </div>

      <h2 className="px-3 pb-1.5 text-[13px] font-semibold text-text-secondary">Preferences</h2>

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
              className={`flex w-full items-center gap-3.5 rounded-[14px] p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                isActive ? "bg-accent/20" : "hover:bg-surface"
              }`}
            >
              <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-accent/15 text-accent">
                <Icon size={19} aria-hidden="true" />
              </span>
              <span className="min-w-0">
                <span className="block font-semibold text-foreground">{item.label}</span>
                <span className="block text-[13px] text-text-secondary">{item.description}</span>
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
  feedback: Feedback;
  onUsernameChange: (value: string) => void;
  onDisplayNameChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <section className="mx-auto w-full max-w-[560px]">
      <header className="mb-7 flex items-center gap-5">
        <span className="flex size-20 shrink-0 items-center justify-center rounded-full bg-[#9fd8b4] text-3xl font-bold text-[#0c2e1b]">
          {getInitial(user?.displayName || user?.username)}
        </span>
        <div>
          <h2 className="text-[26px] font-bold leading-tight text-foreground">Profile</h2>
          <p className="text-[13px] text-text-secondary">Manage your personal information.</p>
        </div>
      </header>

      <form onSubmit={onSubmit} className="overflow-hidden rounded-2xl border border-border bg-surface">
        <div className="divide-y divide-border">
          <div className="px-5 py-[18px]">
            <label htmlFor="profile-username" className="mb-2 block text-sm font-semibold text-foreground">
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
              className={`${INPUT_CLASS} bg-background text-foreground focus:border-accent`}
            />
            <p className="mt-2 text-[13px] text-text-secondary">Your unique username on NexText.</p>
          </div>

          <div className="px-5 py-[18px]">
            <label htmlFor="profile-display-name" className="mb-2 block text-sm font-semibold text-foreground">
              Display name
            </label>
            <input
              id="profile-display-name"
              type="text"
              value={displayName}
              onChange={(event) => onDisplayNameChange(event.target.value)}
              maxLength={80}
              autoComplete="name"
              className={`${INPUT_CLASS} bg-background text-foreground focus:border-accent`}
            />
            <p className="mt-2 text-[13px] text-text-secondary">
              The name other people will see. Leave blank to use your username.
            </p>
          </div>

          <div className="px-5 py-[18px]">
            <label htmlFor="profile-phone" className="mb-2 block text-sm font-semibold text-foreground">
              Phone number
            </label>
            <input
              id="profile-phone"
              type="tel"
              value={user?.phoneNumber ?? ""}
              readOnly
              className={`${INPUT_CLASS} cursor-not-allowed bg-surface-elevated text-text-secondary`}
            />
            <p className="mt-2 text-[13px] text-text-secondary">
              Your verified phone number cannot be changed here.
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-3 border-t border-border px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
          <div aria-live="polite">
            {feedback && (
              <p className={`text-sm ${feedback.type === "success" ? "text-accent" : "text-red-500"}`}>
                {feedback.message}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSaving || !user}
            className="h-11 rounded-xl bg-accent px-6 text-sm font-semibold text-[#08161c] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isSaving ? "Saving..." : <Save />}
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
  const options = [
    { value: "light" as const, label: "Light", icon: Sun },
    { value: "dark" as const, label: "Dark", icon: Moon },
  ];

  return (
    <section className="mx-auto w-full max-w-[560px]">
      <header className="mb-7">
        <h2 className="text-[26px] font-bold leading-tight text-foreground">Appearance</h2>
        <p className="text-[13px] text-text-secondary">Customize how NexText looks on this device.</p>
      </header>

      <div className="rounded-2xl border border-border bg-surface">
        <div className="border-b border-border px-5 py-[18px]">
          <h3 className="text-sm font-semibold text-foreground">Theme</h3>
          <p className="text-[13px] text-text-secondary">Choose a light or dark appearance.</p>
        </div>

        <div className="grid grid-cols-2 gap-3 px-5 py-[18px]">
          {options.map(({ value, label, icon: Icon }) => (
            <button
              key={value}
              type="button"
              aria-pressed={theme === value}
              onClick={() => setTheme(value)}
              className={`flex h-12 items-center justify-center gap-2.5 rounded-xl border text-sm font-semibold transition-colors ${
                theme === value
                  ? "border-accent bg-accent/20 text-foreground"
                  : "border-border bg-background text-text-secondary hover:bg-surface-elevated"
              }`}
            >
              <Icon size={18} aria-hidden="true" />
              {label}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}