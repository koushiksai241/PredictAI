import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi, healthApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert, StatCard } from "../components/ui";
import type { AnalyticsOverviewResponse, ContractChurnItem } from "../types";

const RISK_COLORS = ["#10b981", "#f59e0b", "#ef4444"];

export const DashboardPage: React.FC = () => {
  const [overview, setOverview] = useState<AnalyticsOverviewResponse | null>(null);
  const [contracts, setContracts] = useState<ContractChurnItem[]>([]);
  const [dbStatus, setDbStatus] = useState<string>("checking");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      analyticsApi.overview(),
      analyticsApi.churnByContract(),
      healthApi.ready().catch(() => ({ status: "not_ready", database: "disconnected" })),
    ])
      .then(([ov, ct, ready]) => {
        setOverview(ov);
        setContracts(ct.items);
        setDbStatus(ready.database);
      })
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page-center">
        <div className="spinner" />
        <p className="muted">Loading live metrics...</p>
      </div>
    );
  }

  const riskData = overview
    ? [
        { name: "Low Risk", value: overview.risk_distribution.low },
        { name: "Medium Risk", value: overview.risk_distribution.medium },
        { name: "High Risk", value: overview.risk_distribution.high },
      ]
    : [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-subtitle">Real-time customer churn and prediction metrics from PostgreSQL</p>
        </div>
        <span className={`badge ${dbStatus === "connected" ? "badge-success" : "badge-danger"}`}>
          Database: {dbStatus}
        </span>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {overview && (
        <>
          <div className="grid grid-4" style={{ marginBottom: "1.25rem" }}>
            <StatCard
              label="Total Customers"
              value={overview.total_customers.toLocaleString()}
              sub={`${overview.active_customers.toLocaleString()} active`}
            />
            <StatCard
              label="Actual Churn Rate"
              value={`${(overview.overall_churn_rate * 100).toFixed(1)}%`}
              sub={`${overview.churned_customers} of ${overview.labeled_customers} labeled`}
              accent="danger"
            />
            <StatCard
              label="Total Predictions"
              value={overview.prediction_stats.total_predictions.toLocaleString()}
              sub={`${overview.prediction_stats.predicted_churn_count} predicted churn`}
              accent="warning"
            />
            <StatCard
              label="Avg Churn Probability"
              value={`${(overview.prediction_stats.average_churn_probability * 100).toFixed(1)}%`}
              sub={`${overview.risk_distribution.high} high-risk accounts`}
              accent="success"
            />
          </div>

          <div className="grid grid-2">
            <div className="card">
              <div className="card-title">Prediction Risk Distribution</div>
              {overview.prediction_stats.total_predictions === 0 ? (
                <p className="muted">No predictions recorded yet.</p>
              ) : (
                <ResponsiveContainer width="100%" height={260}>
                  <PieChart>
                    <Pie
                      data={riskData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      outerRadius={90}
                      label
                    >
                      {riskData.map((entry, idx) => (
                        <Cell key={entry.name} fill={RISK_COLORS[idx % RISK_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>

            <div className="card">
              <div className="card-title">Churn Rate by Contract Type</div>
              {contracts.length === 0 ? (
                <p className="muted">No labeled customer data ingested yet.</p>
              ) : (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={contracts.map((c) => ({ ...c, pct: Number((c.churn_rate * 100).toFixed(1)) }))}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#263244" />
                    <XAxis dataKey="contract_type" stroke="#9ca3af" fontSize={12} />
                    <YAxis stroke="#9ca3af" fontSize={12} unit="%" />
                    <Tooltip />
                    <Bar dataKey="pct" name="Churn Rate (%)" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
