import React from "react";
import type { RiskLevel } from "../types";

export const RiskBadge: React.FC<{ level: RiskLevel }> = ({ level }) => {
  const cls =
    level === "High" ? "badge badge-danger" : level === "Medium" ? "badge badge-warning" : "badge badge-success";
  return <span className={cls}>{level}</span>;
};

export const Alert: React.FC<{
  variant: "error" | "success" | "info";
  children: React.ReactNode;
}> = ({ variant, children }) => (
  <div className={`alert alert-${variant}`} role={variant === "error" ? "alert" : "status"}>
    {children}
  </div>
);

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  sub?: string;
  accent?: "default" | "success" | "warning" | "danger";
}> = ({ label, value, sub, accent = "default" }) => (
  <div className={`stat-card stat-${accent}`}>
    <div className="stat-label">{label}</div>
    <div className="stat-value">{value}</div>
    {sub && <div className="stat-sub">{sub}</div>}
  </div>
);
