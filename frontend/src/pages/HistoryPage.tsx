import React, { useCallback, useEffect, useState } from "react";
import { predictionsApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert, RiskBadge } from "../components/ui";
import type { PredictionHistoryItem, RiskLevel } from "../types";

const PAGE_SIZE = 15;

export const HistoryPage: React.FC = () => {
  const [items, setItems] = useState<PredictionHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [riskFilter, setRiskFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await predictionsApi.history({
        skip,
        limit: PAGE_SIZE,
        risk_level: (riskFilter || undefined) as RiskLevel | undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [skip, riskFilter]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Prediction History</h1>
          <p className="page-subtitle">Persisted inference audit log from PostgreSQL</p>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="card">
        <div className="actions-row" style={{ marginBottom: "1rem" }}>
          <select
            className="select"
            style={{ width: 180 }}
            value={riskFilter}
            onChange={(e) => {
              setSkip(0);
              setRiskFilter(e.target.value);
            }}
          >
            <option value="">All risk levels</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Customer</th>
                <th>Model</th>
                <th>Version</th>
                <th>Probability</th>
                <th>Predicted</th>
                <th>Risk</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={8} className="muted">
                    Loading prediction history...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="muted">
                    No predictions recorded yet.
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={item.id}>
                    <td>#{item.id}</td>
                    <td>{item.external_customer_id || item.customer_id || "—"}</td>
                    <td>{item.model_name}</td>
                    <td>{item.model_version}</td>
                    <td>{(item.churn_probability * 100).toFixed(2)}%</td>
                    <td>{item.predicted_churn ? "Churn" : "Stay"}</td>
                    <td>
                      <RiskBadge level={item.risk_level} />
                    </td>
                    <td>{new Date(item.created_at).toLocaleString()}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="pagination">
          <span>
            Showing {items.length === 0 ? 0 : skip + 1}–{Math.min(skip + items.length, total)} of {total}
          </span>
          <div className="actions-row">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={skip === 0}
              onClick={() => setSkip(Math.max(0, skip - PAGE_SIZE))}
            >
              Previous
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={skip + PAGE_SIZE >= total}
              onClick={() => setSkip(skip + PAGE_SIZE)}
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
