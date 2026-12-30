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
import { predictionsApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert } from "../components/ui";
import type { GlobalFeatureImportanceResponse } from "../types";

export const ExplainabilityPage: React.FC = () => {
  const [data, setData] = useState<GlobalFeatureImportanceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    predictionsApi
      .globalImportance()
      .then((res) => setData(res))
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page-center">
        <div className="spinner" />
        <p className="muted">Loading global feature importance...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">SHAP Explainability</h1>
          <p className="page-subtitle">
            Global feature importance aggregated to original Telco features
          </p>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {data && (
        <>
          <div className="card">
            <div className="actions-row" style={{ justifyContent: "space-between", marginBottom: "1rem" }}>
              <div className="card-title" style={{ marginBottom: 0 }}>
                Model: {data.model_name}
              </div>
              <span className="badge badge-neutral">Version: {data.model_version}</span>
            </div>

            <ResponsiveContainer width="100%" height={420}>
              <BarChart
                data={data.feature_importances.slice(0, 12).map((item) => ({
                  ...item,
                  pct: Number((item.importance * 100).toFixed(2)),
                }))}
                layout="vertical"
                margin={{ left: 40 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#263244" />
                <XAxis type="number" stroke="#9ca3af" unit="%" fontSize={12} />
                <YAxis type="category" dataKey="feature" stroke="#9ca3af" width={140} fontSize={12} />
                <Tooltip />
                <Bar dataKey="pct" name="Importance (%)" fill="#8b5cf6" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <Alert variant="info">
            Feature importance and SHAP values describe statistical associations with model outputs,
            not causal relationships.
          </Alert>
        </>
      )}
    </div>
  );
};
