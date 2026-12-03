import type { User } from "@/data/users";
import type { UserResponse } from "@/lib/auth-api";

export function adaptUser(user: UserResponse): User {
  const name = user.display_name?.trim() || user.username;

  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  return {
    id: user.id,
    name,
    initials,
    username: user.username,
    phoneNumber: user.phone_number,
    displayName: user.display_name,
  };
}
