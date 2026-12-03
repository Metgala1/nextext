
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  getCurrentUser,
  loginUser,
  logoutUser,
  updateMyProfile,
  type UserProfileUpdate,
  type UserResponse,
} from "@/lib/auth-api";

import { adaptUser } from "@/lib/user-adapter";
import type { User } from "@/data/users";

type AuthContextTypes = {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (verificationId: string) => Promise<UserResponse>;
  logout: () => Promise<void>;
  updateProfile: (data: UserProfileUpdate) => Promise<UserResponse>;
};

const AuthContext = createContext<AuthContextTypes | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Restore the authenticated user when the application starts.
  useEffect(() => {
    let isMounted = true;

    async function restoreSession() {
      try {
        const currentUser = await getCurrentUser();

        if (isMounted) {
          setUser(adaptUser(currentUser));
        }
      } catch {
        // No valid session exists, or the API is unavailable.
        if (isMounted) {
          setUser(null);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    restoreSession();

    return () => {
      isMounted = false;
    };
  }, []);

  const login = useCallback(async (verificationId: string) => {
    const response = await loginUser(verificationId);

    setUser(adaptUser(response.user));

    return response.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } finally {
      setUser(null);
    }
  }, []);

  const updateProfile = useCallback(
  async (data: UserProfileUpdate) => {
    const updatedUser = await updateMyProfile(data);

    setUser(adaptUser(updatedUser));

        return updatedUser;
    },
    [],
    );

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: user !== null,
        isLoading,
        login,
        logout,
        updateProfile
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }

  return context;
}
