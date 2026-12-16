"use client";

import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { parseApiError } from "../utils/errorUtils";

export type UserRole = "Admin" | "Compliance Officer";

export interface AuthUser {
  user_id: string;
  name: string;
  email: string;
  role: UserRole;
  org_id: string;
  org_name: string;
  created_at: string;
}

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: AuthUser;
}

interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string, orgName: string) => Promise<void>;
  logout: () => Promise<void>;
  authFetch: (url: string, options?: RequestInit) => Promise<Response>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Initialize auth state from localStorage safely on mount
  useEffect(() => {
    try {
      if (typeof window !== "undefined") {
        const storedToken = localStorage.getItem("carbontrace_access_token");
        const storedRefresh = localStorage.getItem("carbontrace_refresh_token");
        const storedUser = localStorage.getItem("carbontrace_user");

        if (storedToken && storedUser) {
          setToken(storedToken);
          setRefreshToken(storedRefresh);
          setUser(JSON.parse(storedUser));
        }
      }
    } catch (e) {
      console.error("Error loading auth state from storage:", e);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleAuthSuccess = (data: TokenResponse) => {
    setToken(data.access_token);
    setRefreshToken(data.refresh_token);
    setUser(data.user);
    if (typeof window !== "undefined") {
      localStorage.setItem("carbontrace_access_token", data.access_token);
      localStorage.setItem("carbontrace_refresh_token", data.refresh_token);
      localStorage.setItem("carbontrace_user", JSON.stringify(data.user));
    }
  };

  const login = async (email: string, password: string) => {
    const res = await fetch(`${BACKEND_URL}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({ detail: "Login failed." }));
      throw new Error(parseApiError(errData, "Invalid credentials."));
    }

    const data: TokenResponse = await res.json();
    handleAuthSuccess(data);
  };

  const register = async (name: string, email: string, password: string, organization_name: string) => {
    const res = await fetch(`${BACKEND_URL}/api/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password, organization_name }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({ detail: "Registration failed." }));
      throw new Error(parseApiError(errData, "Registration failed."));
    }

    const data: TokenResponse = await res.json();
    handleAuthSuccess(data);
  };

  const logout = async () => {
    if (token) {
      fetch(`${BACKEND_URL}/api/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      }).catch(() => {});
    }
    setToken(null);
    setRefreshToken(null);
    setUser(null);
    if (typeof window !== "undefined") {
      localStorage.removeItem("carbontrace_access_token");
      localStorage.removeItem("carbontrace_refresh_token");
      localStorage.removeItem("carbontrace_user");
    }
  };

  const authFetch = async (url: string, options: RequestInit = {}): Promise<Response> => {
    const headers = new Headers(options.headers || {});
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const res = await fetch(url, { ...options, headers });
    
    // Automatically logout if 401 Unauthorized
    if (res.status === 401) {
      logout();
    }
    return res;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!token && !!user,
        isLoading,
        login,
        register,
        logout,
        authFetch,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};
