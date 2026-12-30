import React, { useState } from "react";
import { predictionsApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert, RiskBadge } from "../components/ui";
import type { CustomerFeatures, PredictionResponse } from "../types";

const INITIAL_FEATURES: CustomerFeatures = {
  tenure_months: 6,
  monthly_charges: "85.50",
  total_charges: "513.00",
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
};

export const PredictPage: React.FC = () => {
  const [mode, setMode] = useState<"features" | "customer_id">("features");
  const [customerId, setCustomerId] = useState("");
  const [externalId, setExternalId] = useState("");
  const [features, setFeatures] = useState<CustomerFeatures>(INITIAL_FEATURES);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PredictionResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res =
        mode === "customer_id"
          ? await predictionsApi.single({ customer_id: Number(customerId) }, true)
          : await predictionsApi.single(
              {
                external_customer_id: externalId.trim() || undefined,
                features: {
                  ...features,
                  tenure_months: Number(features.tenure_months),
                },
              },
              true
            );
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
          <h1 className="page-title">Churn Prediction</h1>
          <p className="page-subtitle">Single-customer inference with SHAP feature attributions</p>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="card">
        <div className="tabs" style={{ maxWidth: 360, marginTop: 0 }}>
          <button
            type="button"
            className={`tab-btn ${mode === "features" ? "active" : ""}`}
            onClick={() => setMode("features")}
          >
            Inline Features
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "customer_id" ? "active" : ""}`}
            onClick={() => setMode("customer_id")}
          >
            By Customer ID
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          {mode === "customer_id" ? (
            <div className="field" style={{ maxWidth: 260, marginBottom: "1rem" }}>
              <label>Customer ID</label>
              <input
                className="input"
                type="number"
                min={1}
                required
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                placeholder="e.g. 1"
              />
            </div>
          ) : (
            <div className="form-grid" style={{ marginBottom: "1rem" }}>
              <div className="field">
                <label>External ID (optional)</label>
                <input
                  className="input"
                  value={externalId}
                  onChange={(e) => setExternalId(e.target.value)}
                  placeholder="CUST-1001"
                />
              </div>
              <div className="field">
                <label>Tenure (months)</label>
                <input
                  className="input"
                  type="number"
                  min={0}
                  required
                  value={features.tenure_months}
                  onChange={(e) => setFeatures({ ...features, tenure_months: Number(e.target.value) })}
                />
              </div>
              <div className="field">
                <label>Monthly Charges</label>
                <input
                  className="input"
                  type="number"
                  step="0.01"
                  min={0}
                  required
                  value={features.monthly_charges}
                  onChange={(e) => setFeatures({ ...features, monthly_charges: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Total Charges</label>
                <input
                  className="input"
                  type="number"
                  step="0.01"
                  min={0}
                  required
                  value={features.total_charges}
                  onChange={(e) => setFeatures({ ...features, total_charges: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Contract Type</label>
                <select
                  className="select"
                  value={features.contract_type}
                  onChange={(e) =>
                    setFeatures({
                      ...features,
                      contract_type: e.target.value as CustomerFeatures["contract_type"],
                    })
                  }
                >
                  <option value="Month-to-month">Month-to-month</option>
                  <option value="One year">One year</option>
                  <option value="Two year">Two year</option>
                </select>
              </div>
              <div className="field">
                <label>Internet Service</label>
                <select
                  className="select"
                  value={features.internet_service}
                  onChange={(e) =>
                    setFeatures({
                      ...features,
                      internet_service: e.target.value as CustomerFeatures["internet_service"],
                    })
                  }
                >
                  <option value="DSL">DSL</option>
                  <option value="Fiber optic">Fiber optic</option>
                  <option value="No">No</option>
                </select>
              </div>
              <div className="field">
                <label>Gender</label>
                <select
                  className="select"
                  value={features.gender}
                  onChange={(e) =>
                    setFeatures({ ...features, gender: e.target.value as CustomerFeatures["gender"] })
                  }
                >
                  <option value="Female">Female</option>
                  <option value="Male">Male</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="field">
                <label>Payment Method</label>
                <input
                  className="input"
                  required
                  value={features.payment_method}
                  onChange={(e) => setFeatures({ ...features, payment_method: e.target.value })}
                />
              </div>
            </div>
          )}

          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Running Prediction..." : "Run Churn Prediction"}
          </button>
        </form>
      </div>

      {result && (
        <div className="card">
          <div className="actions-row" style={{ justifyContent: "space-between", marginBottom: "1rem" }}>
            <h2 className="card-title" style={{ marginBottom: 0 }}>
              Prediction #{result.prediction_id}
            </h2>
            <RiskBadge level={result.risk_level} />
          </div>

          <div className="grid grid-3" style={{ marginBottom: "1rem" }}>
            <div>
              <div className="stat-label">Churn Probability</div>
              <div className="stat-value">{(result.churn_probability * 100).toFixed(2)}%</div>
            </div>
            <div>
              <div className="stat-label">Predicted Outcome</div>
              <div className="stat-value" style={{ fontSize: "1.3rem" }}>
                {result.predicted_churn ? "Likely to Churn" : "Likely to Stay"}
              </div>
            </div>
            <div>
              <div className="stat-label">Model</div>
              <div className="stat-value" style={{ fontSize: "1.1rem" }}>
                {result.model_name}
              </div>
              <div className="stat-sub">{result.model_version}</div>
            </div>
          </div>

          {result.top_explanations && result.top_explanations.length > 0 && (
            <>
              <div className="card-title">Top SHAP Feature Contributions</div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Feature</th>
                      <th>Value</th>
                      <th>SHAP Contribution</th>
                      <th>Statistical Impact</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.top_explanations.map((exp) => (
                      <tr key={exp.feature}>
                        <td>{exp.feature}</td>
                        <td>{String(exp.value)}</td>
                        <td>{exp.shap_value.toFixed(6)}</td>
                        <td>
                          <span
                            className={`badge ${
                              exp.impact === "increases_churn"
                                ? "badge-danger"
                                : exp.impact === "decreases_churn"
                                  ? "badge-success"
                                  : "badge-neutral"
                            }`}
                          >
                            {exp.impact}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
};
