import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert, StatCard } from "../components/ui";
import type {
  AnalyticsOverviewResponse,
  ContractChurnItem,
  TenureBandChurnItem,
} from "../types";

export const AnalyticsPage: React.FC = () => {
  const [overview, setOverview] = useState<AnalyticsOverviewResponse | null>(null);
  const [contracts, setContracts] = useState<ContractChurnItem[]>([]);
  const [tenureBands, setTenureBands] = useState<TenureBandChurnItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      analyticsApi.overview(),
      analyticsApi.churnByContract(),
      analyticsApi.churnByTenure(),
    ])
      .then(([ov, ct, tn]) => {
        setOverview(ov);
        setContracts(ct.items);
        setTenureBands(tn.items);
      })
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page-center">
        <div className="spinner" />
        <p className="muted">Loading analytics...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Analytics</h1>
          <p className="page-subtitle">
            Actual churn statistics (labeled customers only) vs. model prediction metrics
          </p>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {overview && (
        <div className="grid grid-4" style={{ marginBottom: "1.25rem" }}>
          <StatCard label="Labeled Customers" value={overview.labeled_customers} />
          <StatCard label="Churned" value={overview.churned_customers} accent="danger" />
          <StatCard label="Retained" value={overview.non_churned_customers} accent="success" />
          <StatCard
            label="Actual Churn Rate"
            value={`${(overview.overall_churn_rate * 100).toFixed(2)}%`}
            accent="warning"
          />
        </div>
      )}

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">Actual Churn by Contract Type</div>
          {contracts.length === 0 ? (
            <p className="muted">No labeled customer data available.</p>
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart
                data={contracts.map((c) => ({
                  ...c,
                  ratePct: Number((c.churn_rate * 100).toFixed(1)),
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#263244" />
                <XAxis dataKey="contract_type" stroke="#9ca3af" fontSize={12} />
                <YAxis stroke="#9ca3af" fontSize={12} unit="%" />
                <Tooltip />
                <Bar dataKey="ratePct" name="Churn Rate (%)" fill="#ef4444" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        <div className="card">
          <div className="card-title">Actual Churn by Tenure Band</div>
          {tenureBands.length === 0 ? (
            <p className="muted">No labeled customer data available.</p>
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart
                data={tenureBands.map((t) => ({
                  ...t,
                  ratePct: Number((t.churn_rate * 100).toFixed(1)),
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#263244" />
                <XAxis dataKey="tenure_band" stroke="#9ca3af" fontSize={12} />
                <YAxis stroke="#9ca3af" fontSize={12} unit="%" />
                <Tooltip />
                <Bar dataKey="ratePct" name="Churn Rate (%)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
};
