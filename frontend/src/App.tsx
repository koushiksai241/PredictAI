import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { CustomersPage } from "./pages/CustomersPage";
import { DatasetUploadPage } from "./pages/DatasetUploadPage";
import { PredictPage } from "./pages/PredictPage";
import { BatchPredictPage } from "./pages/BatchPredictPage";
import { HistoryPage } from "./pages/HistoryPage";
import { ExplainabilityPage } from "./pages/ExplainabilityPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";

export const App: React.FC = () => (
  <AuthProvider>
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="customers" element={<CustomersPage />} />
          <Route
            path="datasets"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <DatasetUploadPage />
              </ProtectedRoute>
            }
          />
          <Route path="predict" element={<PredictPage />} />
          <Route path="batch-predict" element={<BatchPredictPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="explainability" element={<ExplainabilityPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  </AuthProvider>
);

export default App;
