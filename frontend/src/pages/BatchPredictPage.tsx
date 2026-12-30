import React, { useState } from "react";
import { predictionsApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert, RiskBadge, StatCard } from "../components/ui";
import type { BatchPredictionResponse, SinglePredictionRequest } from "../types";

const SAMPLE_BATCH: SinglePredictionRequest[] = [
  {
    external_customer_id: "BATCH-001",
    features: {
      tenure_months: 3,
      monthly_charges: "92.00",
      total_charges: "276.00",
      senior_citizen: false,
      partner: false,
      dependents: false,
      phone_service: true,
      paperless_billing: true,
      gender: "Female",
      multiple_lines: "Yes",
      internet_service: "Fiber optic",
      online_security: "No",
      online_backup: "No",
      device_protection: "No",
      tech_support: "No",
      streaming_tv: "Yes",
      streaming_movies: "Yes",
      contract_type: "Month-to-month",
      payment_method: "Electronic check",
    },
  },
  {
    external_customer_id: "BATCH-002",
    features: {
      tenure_months: 54,
      monthly_charges: "49.90",
      total_charges: "2694.60",
      senior_citizen: false,
      partner: true,
      dependents: true,
      phone_service: true,
      paperless_billing: false,
      gender: "Male",
      multiple_lines: "No",
      internet_service: "DSL",
      online_security: "Yes",
      online_backup: "Yes",
      device_protection: "Yes",
      tech_support: "Yes",
      streaming_tv: "No",
      streaming_movies: "No",
      contract_type: "Two year",
      payment_method: "Credit card (automatic)",
    },
  },
];

export const BatchPredictPage: React.FC = () => {
  const [jsonInput, setJsonInput] = useState(JSON.stringify(SAMPLE_BATCH, null, 2));
  const [includeExplanations, setIncludeExplanations] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BatchPredictionResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);

    let items: SinglePredictionRequest[];
    try {
      const parsed = JSON.parse(jsonInput);
      if (!Array.isArray(parsed)) {
        throw new Error("Input must be a JSON array of prediction items.");
      }
      items = parsed;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid JSON payload.");
      return;
    }

    setLoading(true);
    try {
      const res = await predictionsApi.batch({
        items,
        include_explanations: includeExplanations,
      });
      setResult(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Batch Prediction</h1>
          <p className="page-subtitle">
            Vectorized inference for up to 500 customers stored atomically
          </p>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="card">
        <form onSubmit={handleSubmit}>
          <div className="field" style={{ marginBottom: "0.75rem" }}>
            <label>Batch Items (JSON array matching SinglePredictionRequest)</label>
            <textarea
              className="textarea"
              value={jsonInput}
              onChange={(e) => setJsonInput(e.target.value)}
            />
          </div>

          <div className="actions-row" style={{ justifyContent: "space-between" }}>
            <label className="checkbox-row" style={{ paddingTop: 0 }}>
              <input
                type="checkbox"
                checked={includeExplanations}
                onChange={(e) => setIncludeExplanations(e.target.checked)}
              />
              Include SHAP explanations (slower for large batches)
            </label>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? "Processing Batch..." : "Run Batch Prediction"}
            </button>
          </div>
        </form>
      </div>

      {result && (
        <div className="card">
          <div className="card-title">Batch Summary</div>
          <div className="grid grid-4" style={{ marginBottom: "1rem" }}>
            <StatCard label="Total Processed" value={result.total_processed} />
            <StatCard label="High Risk" value={result.high_risk_count} accent="danger" />
            <StatCard label="Medium Risk" value={result.medium_risk_count} accent="warning" />
            <StatCard label="Low Risk" value={result.low_risk_count} accent="success" />
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Prediction ID</th>
                  <th>Customer</th>
                  <th>Probability</th>
                  <th>Predicted</th>
                  <th>Risk</th>
                  <th>Model Version</th>
                </tr>
              </thead>
              <tbody>
                {result.predictions.map((p) => (
                  <tr key={p.prediction_id}>
                    <td>#{p.prediction_id}</td>
                    <td>{p.external_customer_id || p.customer_id || "—"}</td>
                    <td>{(p.churn_probability * 100).toFixed(2)}%</td>
                    <td>{p.predicted_churn ? "Churn" : "Stay"}</td>
                    <td>
                      <RiskBadge level={p.risk_level} />
                    </td>
                    <td>{p.model_version}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
