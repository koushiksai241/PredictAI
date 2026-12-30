# PredictAI API Usage Examples

Base URL: `http://localhost:8000/api/v1`

---

## 1. Health Checks

```bash
curl -s http://localhost:8000/api/v1/health
curl -s http://localhost:8000/api/v1/health/ready
```

---

## 2. Register & Login

Public registration always assigns the `analyst` role:

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "analyst@predictai.com",
    "full_name": "Jane Analyst",
    "password": "StrongPassword123!"
  }'
```

Login to obtain a Bearer JWT:

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "analyst@predictai.com",
    "password": "StrongPassword123!"
  }'
```

In Swagger UI (`http://localhost:8000/docs`), click **Authorize** and paste the `access_token` value.

---

## 3. Upload IBM Telco CSV Dataset (`admin` only)

```bash
curl -X POST http://localhost:8000/api/v1/datasets/upload \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -F "file=@WA_Fn-UseC_-Telco-Customer-Churn.csv"
```

---

## 4. Single-Customer Churn Prediction + SHAP Explainability

```bash
curl -X POST http://localhost:8000/api/v1/predictions/single \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "external_customer_id": "CUST-1001",
    "features": {
      "tenure_months": 2,
      "monthly_charges": 95.50,
      "total_charges": 191.00,
      "senior_citizen": false,
      "partner": false,
      "dependents": false,
      "phone_service": true,
      "paperless_billing": true,
      "gender": "Female",
      "multiple_lines": "Yes",
      "internet_service": "Fiber optic",
      "online_security": "No",
      "online_backup": "No",
      "device_protection": "No",
      "tech_support": "No",
      "streaming_tv": "Yes",
      "streaming_movies": "Yes",
      "contract_type": "Month-to-month",
      "payment_method": "Electronic check"
    }
  }'
```

---

## 5. Batch Prediction & History

```bash
curl -X POST http://localhost:8000/api/v1/predictions/batch \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "include_explanations": false,
    "items": [
      {
        "external_customer_id": "CUST-1002",
        "features": {
          "tenure_months": 48,
          "monthly_charges": 55.00,
          "total_charges": 2640.00,
          "senior_citizen": false,
          "partner": true,
          "dependents": true,
          "phone_service": true,
          "paperless_billing": false,
          "gender": "Male",
          "multiple_lines": "No",
          "internet_service": "DSL",
          "online_security": "Yes",
          "online_backup": "Yes",
          "device_protection": "Yes",
          "tech_support": "Yes",
          "streaming_tv": "No",
          "streaming_movies": "No",
          "contract_type": "Two year",
          "payment_method": "Credit card (automatic)"
        }
      }
    ]
  }'

curl -s "http://localhost:8000/api/v1/predictions/history?skip=0&limit=20" \
  -H "Authorization: Bearer <TOKEN>"
```

---

## 6. Global Feature Importance & Analytics

```bash
curl -s http://localhost:8000/api/v1/predictions/explain/global \
  -H "Authorization: Bearer <TOKEN>"

curl -s http://localhost:8000/api/v1/analytics/overview \
  -H "Authorization: Bearer <TOKEN>"

curl -s http://localhost:8000/api/v1/analytics/churn-by-contract \
  -H "Authorization: Bearer <TOKEN>"

curl -s http://localhost:8000/api/v1/analytics/churn-by-tenure \
  -H "Authorization: Bearer <TOKEN>"
```
