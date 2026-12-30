import React, { useState } from "react";
import { UploadCloud } from "lucide-react";
import { datasetsApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { Alert, StatCard } from "../components/ui";
import type { DatasetIngestionSummary } from "../types";

export const DatasetUploadPage: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<DatasetIngestionSummary | null>(null);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Select a CSV file before uploading.");
      return;
    }
    setUploading(true);
    setError(null);
    setSummary(null);
    try {
      const result = await datasetsApi.upload(file);
      setSummary(result);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Dataset Upload</h1>
          <p className="page-subtitle">
            Strict all-or-nothing IBM Telco CSV ingestion (Admin only, max 10 MB)
          </p>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="card">
        <form onSubmit={handleUpload}>
          <div className="dropzone">
            <UploadCloud size={32} color="#818cf8" style={{ marginBottom: "0.5rem" }} />
            <p style={{ marginBottom: "0.75rem" }}>
              Choose a UTF-8 IBM Telco customer churn CSV file to validate and ingest.
            </p>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            {file && (
              <p className="muted" style={{ marginTop: "0.5rem", fontSize: "0.82rem" }}>
                Selected: <strong>{file.name}</strong> ({(file.size / 1024).toFixed(1)} KB)
              </p>
            )}
          </div>
          <button type="submit" className="btn btn-primary" disabled={uploading || !file}>
            {uploading ? "Validating & Ingesting..." : "Upload CSV Dataset"}
          </button>
        </form>
      </div>

      {summary && (
        <div className="card">
          <div className="card-title">Ingestion Summary — {summary.filename}</div>
          <div className="grid grid-4" style={{ marginBottom: "1rem" }}>
            <StatCard label="Total Rows" value={summary.total_rows} />
            <StatCard label="Valid Rows" value={summary.valid_rows} accent="success" />
            <StatCard label="Inserted Customers" value={summary.inserted_customers} accent="success" />
            <StatCard
              label="Churn Rate"
              value={`${(summary.churn_distribution.churn_rate * 100).toFixed(1)}%`}
              sub={`${summary.churn_distribution.churned_count} churned / ${summary.churn_distribution.retained_count} retained`}
              accent="warning"
            />
          </div>
          <div className="muted" style={{ fontSize: "0.84rem" }}>
            Invalid rows: {summary.invalid_rows} | Duplicate records: {summary.duplicate_records}
          </div>
        </div>
      )}
    </div>
  );
};
