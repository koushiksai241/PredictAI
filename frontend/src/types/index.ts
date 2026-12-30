export type UserRole = "admin" | "analyst";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  full_name: string;
  password: string;
}

export type GenderType = "Male" | "Female" | "Other";
export type MultipleLinesType = "Yes" | "No" | "No phone service";
export type InternetServiceType = "DSL" | "Fiber optic" | "No";
export type InternetAddonType = "Yes" | "No" | "No internet service";
export type ContractType = "Month-to-month" | "One year" | "Two year";
export type RiskLevel = "Low" | "Medium" | "High";
export type ImpactDirection = "increases_churn" | "decreases_churn" | "neutral";

export interface CustomerFeatures {
  tenure_months: number;
  monthly_charges: number | string;
  total_charges: number | string;
  senior_citizen: boolean;
  partner: boolean;
  dependents: boolean;
  phone_service: boolean;
  paperless_billing: boolean;
  gender: GenderType;
  multiple_lines: MultipleLinesType;
  internet_service: InternetServiceType;
  online_security: InternetAddonType;
  online_backup: InternetAddonType;
  device_protection: InternetAddonType;
  tech_support: InternetAddonType;
  streaming_tv: InternetAddonType;
  streaming_movies: InternetAddonType;
  contract_type: ContractType;
  payment_method: string;
}

export interface Customer extends CustomerFeatures {
  id: number;
  external_customer_id: string;
  full_name: string | null;
  email: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CustomerCreatePayload extends CustomerFeatures {
  external_customer_id: string;
  full_name?: string | null;
  email?: string | null;
  is_active?: boolean;
}

export interface CustomerUpdatePayload extends Partial<CustomerCreatePayload> {}

export interface CustomerListResponse {
  items: Customer[];
  total: number;
  skip: number;
  limit: number;
}

export interface ChurnDistribution {
  churned_count: number;
  retained_count: number;
  churn_rate: number;
}

export interface DatasetIngestionSummary {
  filename: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  duplicate_records: number;
  missing_values: Record<string, number>;
  churn_distribution: ChurnDistribution;
  inserted_customers: number;
}

export interface FeatureContribution {
  feature: string;
  value: unknown;
  shap_value: number;
  impact: ImpactDirection;
}

export interface SinglePredictionRequest {
  customer_id?: number;
  external_customer_id?: string;
  features?: CustomerFeatures;
}

export interface BatchPredictionRequest {
  items: SinglePredictionRequest[];
  include_explanations?: boolean;
}

export interface PredictionResponse {
  prediction_id: number;
  customer_id: number | null;
  external_customer_id: string | null;
  model_name: string;
  model_version: string;
  churn_probability: number;
  predicted_churn: boolean;
  risk_level: RiskLevel;
  top_explanations: FeatureContribution[] | null;
  created_at: string;
}

export interface BatchPredictionResponse {
  total_processed: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  predictions: PredictionResponse[];
}

export interface PredictionHistoryItem {
  id: number;
  customer_id: number | null;
  external_customer_id: string | null;
  model_name: string;
  model_version: string;
  churn_probability: number;
  predicted_churn: boolean;
  risk_level: RiskLevel;
  input_features: Record<string, unknown>;
  top_explanations: FeatureContribution[] | null;
  created_at: string;
}

export interface PredictionHistoryListResponse {
  items: PredictionHistoryItem[];
  total: number;
  skip: number;
  limit: number;
}

export interface GlobalFeatureImportanceItem {
  feature: string;
  importance: number;
}

export interface GlobalFeatureImportanceResponse {
  model_name: string;
  model_version: string;
  feature_importances: GlobalFeatureImportanceItem[];
}

export interface AnalyticsOverviewResponse {
  total_customers: number;
  active_customers: number;
  labeled_customers: number;
  churned_customers: number;
  non_churned_customers: number;
  overall_churn_rate: number;
  prediction_stats: {
    total_predictions: number;
    predicted_churn_count: number;
    predicted_non_churn_count: number;
    average_churn_probability: number;
  };
  risk_distribution: {
    low: number;
    medium: number;
    high: number;
  };
}

export interface ContractChurnItem {
  contract_type: string;
  total_labeled: number;
  churned: number;
  non_churned: number;
  churn_rate: number;
}

export interface ContractChurnResponse {
  items: ContractChurnItem[];
}

export interface TenureBandChurnItem {
  tenure_band: string;
  total_labeled: number;
  churned: number;
  non_churned: number;
  churn_rate: number;
}

export interface TenureChurnResponse {
  items: TenureBandChurnItem[];
}
