import { apiClient } from "./client";
import type {
  AnalyticsOverviewResponse,
  BatchPredictionRequest,
  BatchPredictionResponse,
  ContractChurnResponse,
  ContractType,
  Customer,
  CustomerCreatePayload,
  CustomerListResponse,
  CustomerUpdatePayload,
  DatasetIngestionSummary,
  GlobalFeatureImportanceResponse,
  LoginRequest,
  PredictionHistoryListResponse,
  PredictionResponse,
  RegisterRequest,
  RiskLevel,
  SinglePredictionRequest,
  TenureChurnResponse,
  TokenResponse,
  User,
} from "../types";

export const authApi = {
  register: (payload: RegisterRequest) =>
    apiClient.post<User>("/auth/register", payload).then((r) => r.data),
  login: (payload: LoginRequest) =>
    apiClient.post<TokenResponse>("/auth/login", payload).then((r) => r.data),
  me: () => apiClient.get<User>("/auth/me").then((r) => r.data),
};

export const customersApi = {
  list: (params: {
    skip?: number;
    limit?: number;
    is_active?: boolean;
    contract_type?: ContractType;
  }) => apiClient.get<CustomerListResponse>("/customers", { params }).then((r) => r.data),
  get: (customerId: number) =>
    apiClient.get<Customer>(`/customers/${customerId}`).then((r) => r.data),
  create: (payload: CustomerCreatePayload) =>
    apiClient.post<Customer>("/customers", payload).then((r) => r.data),
  update: (customerId: number, payload: CustomerUpdatePayload) =>
    apiClient.put<Customer>(`/customers/${customerId}`, payload).then((r) => r.data),
  remove: (customerId: number) => apiClient.delete(`/customers/${customerId}`),
};

export const datasetsApi = {
  upload: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiClient
      .post<DatasetIngestionSummary>("/datasets/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
};

export const predictionsApi = {
  single: (payload: SinglePredictionRequest, includeExplanations = true) =>
    apiClient
      .post<PredictionResponse>("/predictions/single", payload, {
        params: { include_explanations: includeExplanations },
      })
      .then((r) => r.data),
  batch: (payload: BatchPredictionRequest) =>
    apiClient.post<BatchPredictionResponse>("/predictions/batch", payload).then((r) => r.data),
  history: (params: {
    skip?: number;
    limit?: number;
    customer_id?: number;
    risk_level?: RiskLevel;
    predicted_churn?: boolean;
  }) =>
    apiClient
      .get<PredictionHistoryListResponse>("/predictions/history", { params })
      .then((r) => r.data),
  globalImportance: () =>
    apiClient
      .get<GlobalFeatureImportanceResponse>("/predictions/explain/global")
      .then((r) => r.data),
};

export const analyticsApi = {
  overview: () =>
    apiClient.get<AnalyticsOverviewResponse>("/analytics/overview").then((r) => r.data),
  churnByContract: () =>
    apiClient.get<ContractChurnResponse>("/analytics/churn-by-contract").then((r) => r.data),
  churnByTenure: () =>
    apiClient.get<TenureChurnResponse>("/analytics/churn-by-tenure").then((r) => r.data),
};

export const healthApi = {
  check: () =>
    apiClient.get<{ status: string; application: string; version: string }>("/health").then((r) => r.data),
  ready: () =>
    apiClient.get<{ status: string; database: string }>("/health/ready").then((r) => r.data),
};
