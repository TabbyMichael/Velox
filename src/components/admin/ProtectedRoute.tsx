import { Navigate } from "react-router-dom";
import { useRBAC } from "@/hooks/useAuth";
import type { Permission } from "@/types";

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredPermission?: Permission;
  requiredRole?: "admin" | "staff";
  fallback?: React.ReactNode;
}

export default function ProtectedRoute({
  children,
  requiredPermission,
  requiredRole,
  fallback,
}: ProtectedRouteProps) {
  const { can, is, isStaffOrAdmin } = useRBAC();

  // First check if user is staff or admin
  if (!isStaffOrAdmin()) {
    return fallback ? <>{fallback}</> : <Navigate to="/" replace />;
  }

  // Check specific role if required
  if (requiredRole && !is(requiredRole)) {
    return fallback ? <>{fallback}</> : <Navigate to="/admin" replace />;
  }

  // Check specific permission if required
  if (requiredPermission && !can(requiredPermission)) {
    return fallback ? <>{fallback}</> : <Navigate to="/admin" replace />;
  }

  return <>{children}</>;
}
