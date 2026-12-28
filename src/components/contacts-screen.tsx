"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Search, UserRound, UserPlus, Plus, LoaderCircle, X } from "lucide-react";

import {
  addContact,
  getMyContacts,
  type ContactResponse,
} from "@/lib/contacts-api";

type ContactsScreenProps = {
  refreshKey: number;
  onViewDetails: (contact: ContactResponse) => void;
};

const AVATAR_COLORS = [
  "bg-[#f2c28b] text-[#3a2206]",
  "bg-[#9fd8b4] text-[#0c2e1b]",
  "bg-[#c9b8f5] text-[#21163f]",
  "bg-[#f4b4c4] text-[#3d1220]",
];

function getContactName(contact: ContactResponse) {
  return contact.display_name?.trim() || contact.username;
}

// Same name, same colour on every render
function getAvatarColor(name: string) {
  return AVATAR_COLORS[(name.toUpperCase().charCodeAt(0) || 0) % AVATAR_COLORS.length];
}

function getInitials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0))
    .join("")
    .toUpperCase();
}

function getGroupLetter(name: string) {
  const first = name
    .trim()
    .charAt(0)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase();

  return /^[A-Z]$/.test(first) ? first : "#";
}

function pluralizeContacts(count: number) {
  return `${count} ${count === 1 ? "contact" : "contacts"}`;
}

export default function ContactsScreen({
  refreshKey,
  onViewDetails,
}: ContactsScreenProps) {
  const [contacts, setContacts] = useState<ContactResponse[]>([]);
  const [selectedId, setSelectedId] = useState<ContactResponse["id"] | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [isAddContactOpen, setIsAddContactOpen] = useState(false);
  const [phoneNumber, setPhoneNumber] = useState("");
  const [isAddingContact, setIsAddingContact] = useState(false);
  const [addContactError, setAddContactError] = useState<string | null>(null);

  const loadContacts = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);
      setContacts(await getMyContacts());
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Unable to load your contacts."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let isMounted = true;

    async function fetchContacts() {
      try {
        setIsLoading(true);
        setError(null);
        const result = await getMyContacts();
        if (isMounted) setContacts(result);
      } catch (error) {
        if (isMounted) {
          setError(
            error instanceof Error
              ? error.message
              : "Unable to load your contacts."
          );
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    }

    fetchContacts();

    return () => {
      isMounted = false;
    };
  }, [refreshKey]);

  const trimmedQuery = searchQuery.trim();

  const filteredContacts = useMemo(() => {
    const query = trimmedQuery.toLowerCase();

    return contacts
      .filter(
        (contact) =>
          !query ||
          getContactName(contact).toLowerCase().includes(query) ||
          contact.username.toLowerCase().includes(query) ||
          contact.phone_number.includes(query)
      )
      .sort((a, b) =>
        getContactName(a).localeCompare(getContactName(b), undefined, {
          sensitivity: "base",
        })
      );
  }, [contacts, trimmedQuery]);

  const groupedContacts = useMemo(() => {
    const groups = new Map<string, ContactResponse[]>();

    for (const contact of filteredContacts) {
      const letter = getGroupLetter(getContactName(contact));
      const group = groups.get(letter);
      if (group) group.push(contact);
      else groups.set(letter, [contact]);
    }

    return Array.from(groups.entries())
      .sort(([a], [b]) => {
        if (a === "#") return 1;
        if (b === "#") return -1;
        return a.localeCompare(b);
      })
      .map(([letter, items]) => ({ letter, contacts: items }));
  }, [filteredContacts]);

  const hasNoContacts = contacts.length === 0;
  const isSearching = trimmedQuery.length > 0;

  function closeAddContact() {
    setIsAddContactOpen(false);
    setAddContactError(null);
  }

  async function handleAddContact(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedPhoneNumber = phoneNumber.trim();

    if (!trimmedPhoneNumber) {
      setAddContactError("Please enter a phone number.");
      return;
    }

    try {
      setIsAddingContact(true);
      setAddContactError(null);
      await addContact({ phone_number: trimmedPhoneNumber });
      await loadContacts();
      setPhoneNumber("");
      setIsAddContactOpen(false);
    } catch (error) {
      setAddContactError(
        error instanceof Error
          ? error.message
          : "Unable to add this contact. Please try again."
      );
    } finally {
      setIsAddingContact(false);
    }
  }

  return (
    <section
      aria-labelledby="contacts-heading"
      className="flex h-full min-h-0 w-full flex-col overflow-hidden border-r border-border bg-background md:w-[420px] md:shrink-0"
    >
      <header className="px-6 pb-5 pt-6">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h1 id="contacts-heading" className="text-[26px] font-bold leading-tight text-foreground">
              Contacts
            </h1>
            <p className="text-[13px] text-text-secondary" aria-live="polite">
              {isSearching
                ? `${filteredContacts.length} of ${pluralizeContacts(contacts.length)}`
                : pluralizeContacts(contacts.length)}
            </p>
          </div>

          <button
            type="button"
            onClick={() => {
              setAddContactError(null);
              setIsAddContactOpen(true);
            }}
            className="flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-accent px-4 text-sm font-semibold text-[#08161c] transition-opacity hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <Plus size={17} aria-hidden="true" />
            Add contact
          </button>
        </div>

        <div className="mt-5 flex h-[46px] items-center gap-3 rounded-xl border border-border bg-surface px-4 transition-colors focus-within:border-accent">
          <Search size={17} aria-hidden="true" className="shrink-0 text-text-secondary" />
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search by name, username or number"
            aria-label="Search contacts"
            autoComplete="off"
            className="h-full min-w-0 flex-1 bg-transparent text-sm text-foreground outline-none placeholder:text-text-secondary [&::-webkit-search-cancel-button]:appearance-none"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Clear search"
              className="flex size-7 shrink-0 items-center justify-center rounded-md text-text-secondary hover:bg-surface-elevated hover:text-foreground"
            >
              <X size={16} aria-hidden="true" />
            </button>
          )}
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">
        {isLoading ? (
          <div className="flex h-full items-center justify-center">
            <p className="text-sm text-text-secondary">Loading contacts...</p>
          </div>
        ) : error ? (
          <div className="flex h-full flex-col items-center justify-center px-6 text-center">
            <p className="text-sm text-red-500">{error}</p>
            <button
              type="button"
              onClick={loadContacts}
              className="mt-4 rounded-xl border border-border bg-surface px-4 py-2 text-sm font-medium text-foreground hover:bg-surface-elevated"
            >
              Try again
            </button>
          </div>
        ) : groupedContacts.length > 0 ? (
          groupedContacts.map((group) => (
            <section key={group.letter} aria-label={`Contacts ${group.letter}`} className="mb-4">
              <h2 className="sticky top-0 z-10 bg-background px-3 py-1.5 text-[13px] font-semibold text-text-secondary">
                {group.letter}
              </h2>
              <ul className="space-y-1">
                {group.contacts.map((contact) => {
                  const name = getContactName(contact);
                  const isSelected = contact.id === selectedId;

                  return (
                    <li key={contact.id}>
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedId(contact.id);
                          onViewDetails(contact);
                        }}
                        aria-current={isSelected ? "true" : undefined}
                        aria-label={`View details for ${name}`}
                        className={`flex w-full items-center gap-3.5 rounded-[14px] p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                          isSelected ? "bg-accent/20" : "hover:bg-surface"
                        }`}
                      >
                        <span
                          className={`flex size-11 shrink-0 items-center justify-center rounded-full text-[15px] font-bold ${getAvatarColor(name)}`}
                        >
                          {getInitials(name)}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-semibold text-foreground">
                            {name}
                          </span>
                          <span className="block truncate text-[13px] text-text-secondary">
                            @{contact.username}
                          </span>
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        ) : (
          <div className="flex h-full flex-col items-center justify-center px-6 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-full bg-surface">
              <UserRound size={26} aria-hidden="true" className="text-text-secondary" />
            </div>
            <h2 className="text-base font-semibold text-foreground">
              {hasNoContacts ? "No contacts yet" : "No contacts found"}
            </h2>
            <p className="mt-2 max-w-xs text-sm text-text-secondary">
              {hasNoContacts
                ? "People you connect with will appear here."
                : `No contacts match "${trimmedQuery}". Check the spelling or try another name.`}
            </p>
            {!hasNoContacts && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                className="mt-5 rounded-xl border border-border bg-surface px-4 py-2 text-sm font-medium text-foreground hover:bg-surface-elevated"
              >
                Clear search
              </button>
            )}
          </div>
        )}
      </div>

      {isAddContactOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !isAddingContact) {
              closeAddContact();
            }
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="add-contact-heading"
            className="w-full max-w-md rounded-2xl border border-border bg-background p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between">
              <div>
                <div className="mb-4 flex size-11 items-center justify-center rounded-xl bg-accent/10 text-accent">
                  <UserPlus size={21} />
                </div>
                <h2 id="add-contact-heading" className="text-lg font-semibold text-foreground">
                  Add a contact
                </h2>
                <p className="mt-1 text-sm leading-5 text-text-secondary">
                  Connect with someone on NexText using their phone number.
                </p>
              </div>
              <button
                type="button"
                onClick={closeAddContact}
                disabled={isAddingContact}
                aria-label="Close modal"
                className="flex size-9 items-center justify-center rounded-lg text-text-secondary hover:bg-surface-elevated hover:text-foreground disabled:opacity-50"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleAddContact} className="mt-6">
              <label htmlFor="contact-phone-number" className="mb-2 block text-sm font-medium text-foreground">
                Phone number
              </label>
              <input
                id="contact-phone-number"
                type="tel"
                value={phoneNumber}
                onChange={(event) => {
                  setPhoneNumber(event.target.value);
                  setAddContactError(null);
                }}
                placeholder="Enter phone number"
                autoComplete="tel"
                required
                disabled={isAddingContact}
                className="h-12 w-full rounded-xl border border-border bg-surface px-4 text-sm text-foreground outline-none placeholder:text-text-secondary focus:border-accent disabled:opacity-60"
              />

              {addContactError && (
                <p role="alert" className="mt-3 text-sm text-red-500">
                  {addContactError}
                </p>
              )}

              <div className="mt-6 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={closeAddContact}
                  disabled={isAddingContact}
                  className="rounded-xl border border-border px-4 py-2.5 text-sm font-medium text-foreground hover:bg-surface-elevated disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isAddingContact || !phoneNumber.trim()}
                  className="flex items-center gap-2 rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-[#08161c] hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isAddingContact && <LoaderCircle size={16} className="animate-spin" />}
                  {isAddingContact ? "Adding..." : "Add contact"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </section>
  );
}
