import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode
} from "react";
import {
  getUserPermissions,
  hasAllPermissions,
  hasPermission as checkPermission,
  hasRole as checkRole
} from "../auth/permissions";
import { ApiError } from "../services/api";
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUser
} from "../services/authService";
import type {
  AuthUser,
  LoginPayload,
  RegisterPayload,
  UserRole
} from "../types/auth";

const SESSION_TOKEN_KEY = "truclaim_session_token";

interface AuthContextValue {
  user: AuthUser | null;
  role: UserRole | null;
  permissions: string[];
  token: string | null;
  isAuthenticated: boolean;
  isInitializing: boolean;
  sessionNotice: string | null;
  hasRole: (allowedRoles: readonly UserRole[]) => boolean;
  hasPermission: (permission: string) => boolean;
  hasAllPermissions: (requiredPermissions: readonly string[]) => boolean;
  login: (payload: LoginPayload) => Promise<AuthUser>;
  register: (payload: RegisterPayload) => Promise<AuthUser>;
  logout: () => Promise<void>;
  clearSessionNotice: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
    window.sessionStorage.getItem(SESSION_TOKEN_KEY)
  );
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isInitializing, setIsInitializing] = useState<boolean>(() =>
    Boolean(window.sessionStorage.getItem(SESSION_TOKEN_KEY))
  );
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const clearSession = useCallback((notice?: string) => {
    window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
    setToken(null);
    setUser(null);
    if (notice) {
      setSessionNotice(notice);
    }
  }, []);

  useEffect(() => {
    if (!token || user !== null) {
      setIsInitializing(false);
      return;
    }

    let cancelled = false;
    setIsInitializing(true);

    fetchCurrentUser(token)
      .then((res) => {
        if (!cancelled) {
          setUser(res.user);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          const message =
            err instanceof ApiError && err.statusCode === 401
              ? err.message
              : "Your session is no longer valid. Please sign in again.";
          clearSession(message);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsInitializing(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token, user, clearSession]);

  const login = useCallback(async (payload: LoginPayload): Promise<AuthUser> => {
    setSessionNotice(null);
    const res = await loginUser(payload);
    window.sessionStorage.setItem(SESSION_TOKEN_KEY, res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(
    async (payload: RegisterPayload): Promise<AuthUser> => {
      setSessionNotice(null);
      const res = await registerUser(payload);
      window.sessionStorage.setItem(SESSION_TOKEN_KEY, res.access_token);
      setToken(res.access_token);
      setUser(res.user);
      return res.user;
    },
    []
  );

  const logout = useCallback(async () => {
    const activeToken = token;
    clearSession();
    if (activeToken) {
      try {
        await logoutUser(activeToken);
      } catch {
        // Local session is already cleared; ignore network errors on logout.
      }
    }
  }, [token, clearSession]);

  const clearSessionNotice = useCallback(() => {
    setSessionNotice(null);
  }, []);

  const permissions = useMemo(() => getUserPermissions(user), [user]);

  const hasRoleFn = useCallback(
    (allowedRoles: readonly UserRole[]) => checkRole(user, allowedRoles),
    [user]
  );

  const hasPermissionFn = useCallback(
    (permission: string) => checkPermission(user, permission),
    [user]
  );

  const hasAllPermissionsFn = useCallback(
    (requiredPermissions: readonly string[]) =>
      hasAllPermissions(user, requiredPermissions),
    [user]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        role: user?.role ?? null,
        permissions,
        token,
        isAuthenticated: Boolean(user && token),
        isInitializing,
        sessionNotice,
        hasRole: hasRoleFn,
        hasPermission: hasPermissionFn,
        hasAllPermissions: hasAllPermissionsFn,
        login,
        register,
        logout,
        clearSessionNotice
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
