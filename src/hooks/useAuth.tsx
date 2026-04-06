import { createContext, useContext, useState, useCallback, type ReactNode } from "react";
import type { User, AuthState, Permission, LoginCredentials } from "@/types";

interface AuthContextType extends AuthState {
  login: (credentials: LoginCredentials) => Promise<void>;
  logout: () => void;
  hasPermission: (permission: Permission) => boolean;
  hasRole: (role: User["role"]) => boolean;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// Role-based permission mapping aligned with backend
const ROLE_PERMISSIONS: Record<User["role"], Permission[]> = {
  admin: ["*", "admin:*", "users:*", "products:*", "orders:*", "inventory:*", "reports:*", "settings:*"],
  staff: ["products:read", "products:write", "orders:read", "orders:write"],
  customer: [],
};

// Helper to check if a permission matches (including wildcards)
function matchesPermission(required: Permission, granted: Permission): boolean {
  if (granted === "*") return true;
  if (granted === required) return true;
  
  // Handle wildcard permissions like "users:*" matching "users:read"
  const [grantedResource, grantedAction] = granted.split(":");
  const [requiredResource, requiredAction] = required.split(":");
  
  if (grantedResource === requiredResource && grantedAction === "*") {
    return true;
  }
  
  return false;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    isAuthenticated: false,
    isLoading: false,
    error: null,
  });

  const login = useCallback(async (credentials: LoginCredentials) => {
    setState(prev => ({ ...prev, isLoading: true, error: null }));
    
    try {
      const response = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(credentials),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Login failed");
      }

      const data = await response.json();
      
      // Store tokens
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("refresh_token", data.refresh_token);
      
      // Fetch user data
      const userResponse = await fetch("/api/v1/auth/me", {
        headers: {
          Authorization: `Bearer ${data.access_token}`,
        },
      });
      
      if (!userResponse.ok) {
        throw new Error("Failed to fetch user data");
      }
      
      const user = await userResponse.json();
      
      setState({
        user,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      });
    } catch (error) {
      setState(prev => ({
        ...prev,
        isLoading: false,
        error: error instanceof Error ? error.message : "Login failed",
      }));
      throw error;
    }
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    setState({
      user: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,
    });
  }, []);

  const hasPermission = useCallback((permission: Permission): boolean => {
    if (!state.user) return false;
    
    const userPermissions = ROLE_PERMISSIONS[state.user.role] || [];
    return userPermissions.some(granted => matchesPermission(permission, granted));
  }, [state.user]);

  const hasRole = useCallback((role: User["role"]): boolean => {
    return state.user?.role === role;
  }, [state.user]);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem("access_token");
    if (!token) return;

    try {
      const response = await fetch("/api/v1/auth/me", {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const user = await response.json();
        setState(prev => ({
          ...prev,
          user,
          isAuthenticated: true,
        }));
      } else if (response.status === 401) {
        logout();
      }
    } catch (error) {
      console.error("Failed to refresh user:", error);
    }
  }, [logout]);

  return (
    <AuthContext.Provider
      value={{
        ...state,
        login,
        logout,
        hasPermission,
        hasRole,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}

// RBAC hook for protected resources
export function useRBAC() {
  const { user, hasPermission, hasRole } = useAuth();

  const can = useCallback(
    (permission: Permission) => hasPermission(permission),
    [hasPermission]
  );

  const is = useCallback(
    (role: User["role"]) => hasRole(role),
    [hasRole]
  );

  const isAdmin = useCallback(() => hasRole("admin"), [hasRole]);
  const isStaff = useCallback(() => hasRole("staff"), [hasRole]);
  const isStaffOrAdmin = useCallback(
    () => hasRole("admin") || hasRole("staff"),
    [hasRole]
  );

  return {
    user,
    can,
    is,
    isAdmin,
    isStaff,
    isStaffOrAdmin,
  };
}
