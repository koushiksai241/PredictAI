import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import type { UserRole } from "../types";

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: UserRole[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ children, allowedRoles }) => {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="page-center">
        <div className="spinner" />
        <p className="muted">Verifying session...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="card" style={{ maxWidth: 520, margin: "4rem auto", textAlign: "center" }}>
        <h2>Access Restricted</h2>
        <p className="muted" style={{ marginTop: "0.5rem" }}>
          This page requires <strong>{allowedRoles.join(" or ")}</strong> privileges. Your current
          role is <strong>{user.role}</strong>.
        </p>
      </div>
    );
  }

  return <>{children}</>;
};
