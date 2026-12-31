"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

import {
  AuthApiError,
  getCurrentUser,
  login as loginApi,
  logout as logoutApi,
  register as registerApi,
} from "@/app/lib/auth-api";

import type {
  AuthUser,
  LoginRequest,
  RegisterRequest,
} from "@/app/types/auth";

export type AuthStatus =
  | "loading"
  | "authenticated"
  | "unauthenticated"
  | "error";

export interface AuthContextValue {
  user: AuthUser | null;
  status: AuthStatus;
  isLoading: boolean;
  isAuthenticated: boolean;
  error: string | null;
  login: (payload: LoginRequest) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

interface AuthProviderProps {
  children: ReactNode;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function getErrorMessage(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }

  return "An unexpected authentication error occurred.";
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<AuthUser | null>(null);

  const userRef = useRef<AuthUser | null>(null);

  const updateUser = (nextUser: AuthUser | null) => {
    userRef.current = nextUser;
    setUser(nextUser);
  };

  const [status, setStatus] = useState<AuthStatus>("loading");
  const [error, setError] = useState<string | null>(null);

  // Reuse an ongoing session check instead of starting duplicate requests.
  const refreshPromiseRef = useRef<Promise<void> | null>(null);

  const refreshUser = useCallback((): Promise<void> => {
    if (refreshPromiseRef.current) {
      return refreshPromiseRef.current;
    }

    setStatus((currentStatus) =>
      currentStatus === "authenticated" ? currentStatus : "loading",
    );
    setError(null);

    const request = (async () => {
      try {
        const response = await getCurrentUser();

        updateUser(response.user);
        setStatus("authenticated");
        setError(null);
      } catch (err) {
        if (err instanceof AuthApiError && err.status === 401) {
          updateUser(null);
          setStatus("unauthenticated");
          setError(null);
          return;
        }

        // A network or server failure does not prove that the session ended.
        setStatus(userRef.current ? "authenticated" : "error");
        setError(getErrorMessage(err));
      }
    })();

    refreshPromiseRef.current = request;

    void request.finally(() => {
      if (refreshPromiseRef.current === request) {
        refreshPromiseRef.current = null;
      }
    });

    return request;
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = useCallback(
    async (payload: LoginRequest): Promise<void> => {
      setError(null);

      try {
        const response = await loginApi(payload);

        updateUser(response.user);
        setStatus("authenticated");
        setError(null);
      } catch (err) {
        setStatus("error");
        setError(getErrorMessage(err));
        throw err;
      }
    },
    [],
  );

  const register = useCallback(
    async (payload: RegisterRequest): Promise<void> => {
      setError(null);

      try {
        const response = await registerApi(payload);

        updateUser(response.user);
        setStatus("authenticated");
        setError(null);
      } catch (err) {
        setStatus("error");
        setError(getErrorMessage(err));
        throw err;
      }
    },
    [],
  );

  const logout = useCallback(async (): Promise<void> => {
    setError(null);

    try {
      await logoutApi();

      updateUser(null);
      setStatus("unauthenticated");
      setError(null);
    } catch (err) {
      // Keep the existing user and authenticated state if logout fails.
      setStatus(user ? "authenticated" : "error");
      setError(getErrorMessage(err));
      throw err;
    }
  }, [user]);

  const value: AuthContextValue = {
    user,
    status,
    isLoading: status === "loading",
    isAuthenticated: status === "authenticated",
    error,
    login,
    register,
    logout,
    refreshUser,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);

  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }

  return context;
}