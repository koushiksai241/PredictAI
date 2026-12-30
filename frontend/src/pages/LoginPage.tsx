import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractApiError } from "../api/client";
import { Alert } from "../components/ui";

export const LoginPage: React.FC = () => {
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSubmitting(true);

    try {
      if (mode === "login") {
        await login({ email, password });
        navigate("/dashboard", { replace: true });
      } else {
        await register({ email, full_name: fullName, password });
        setSuccess("Account created with analyst role. You can sign in now.");
        setMode("login");
        setPassword("");
      }
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand" style={{ borderBottom: "none", paddingBottom: 0, marginBottom: 0 }}>
          <div className="brand-icon">
            <Activity size={22} />
          </div>
          <div>
            <div className="brand-name" style={{ fontSize: "1.25rem" }}>
              PredictAI
            </div>
            <div className="brand-sub">Intelligent Customer Churn Platform</div>
          </div>
        </div>

        <div className="tabs">
          <button
            type="button"
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => {
              setMode("register");
              setError(null);
              setSuccess(null);
            }}
          >
            Register
          </button>
        </div>

        {error && <Alert variant="error">{error}</Alert>}
        {success && <Alert variant="success">{success}</Alert>}

        <form onSubmit={handleSubmit} className="grid" style={{ gap: "0.9rem" }}>
          {mode === "register" && (
            <div className="field">
              <label htmlFor="full-name">Full Name</label>
              <input
                id="full-name"
                className="input"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Jane Analyst"
              />
            </div>
          )}

          <div className="field">
            <label htmlFor="email">Email Address</label>
            <input
              id="email"
              className="input"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="analyst@predictai.com"
            />
          </div>

          <div className="field">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              className="input"
              type="password"
              required
              minLength={mode === "register" ? 8 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === "register" ? "Minimum 8 characters" : "Enter password"}
            />
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
            {submitting
              ? "Please wait..."
              : mode === "login"
                ? "Sign In"
                : "Create Analyst Account"}
          </button>
        </form>

        <p className="muted" style={{ fontSize: "0.78rem", marginTop: "1rem", textAlign: "center" }}>
          Public registrations are assigned the <strong>analyst</strong> role.
        </p>
      </div>
    </div>
  );
};
