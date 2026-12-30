import React, { useCallback, useEffect, useState } from "react";
import { Plus, Trash2, Pencil } from "lucide-react";
import { customersApi } from "../api/endpoints";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Alert } from "../components/ui";
import type { ContractType, Customer, CustomerCreatePayload } from "../types";

const DEFAULT_FORM: CustomerCreatePayload = {
  external_customer_id: "",
  full_name: "",
  email: "",
  is_active: true,
  gender: "Female",
  senior_citizen: false,
  partner: false,
  dependents: false,
  tenure_months: 1,
  phone_service: true,
  multiple_lines: "No",
  internet_service: "Fiber optic",
  online_security: "No",
  online_backup: "No",
  device_protection: "No",
  tech_support: "No",
  streaming_tv: "No",
  streaming_movies: "No",
  contract_type: "Month-to-month",
  paperless_billing: true,
  payment_method: "Electronic check",
  monthly_charges: "70.00",
  total_charges: "70.00",
};

const PAGE_SIZE = 10;

export const CustomersPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [contractFilter, setContractFilter] = useState<string>("");
  const [activeFilter, setActiveFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [form, setForm] = useState<CustomerCreatePayload>(DEFAULT_FORM);
  const [saving, setSaving] = useState(false);

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await customersApi.list({
        skip,
        limit: PAGE_SIZE,
        contract_type: (contractFilter || undefined) as ContractType | undefined,
        is_active: activeFilter === "" ? undefined : activeFilter === "true",
      });
      setCustomers(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [skip, contractFilter, activeFilter]);

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  const openCreate = () => {
    setEditing(null);
    setForm(DEFAULT_FORM);
    setModalOpen(true);
  };

  const openEdit = (customer: Customer) => {
    setEditing(customer);
    setForm({
      external_customer_id: customer.external_customer_id,
      full_name: customer.full_name ?? "",
      email: customer.email ?? "",
      is_active: customer.is_active,
      gender: customer.gender,
      senior_citizen: customer.senior_citizen,
      partner: customer.partner,
      dependents: customer.dependents,
      tenure_months: customer.tenure_months,
      phone_service: customer.phone_service,
      multiple_lines: customer.multiple_lines,
      internet_service: customer.internet_service,
      online_security: customer.online_security,
      online_backup: customer.online_backup,
      device_protection: customer.device_protection,
      tech_support: customer.tech_support,
      streaming_tv: customer.streaming_tv,
      streaming_movies: customer.streaming_movies,
      contract_type: customer.contract_type,
      paperless_billing: customer.paperless_billing,
      payment_method: customer.payment_method,
      monthly_charges: String(customer.monthly_charges),
      total_charges: String(customer.total_charges),
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const payload: CustomerCreatePayload = {
        ...form,
        full_name: form.full_name?.trim() || null,
        email: form.email?.trim() || null,
        tenure_months: Number(form.tenure_months),
      };
      if (editing) {
        await customersApi.update(editing.id, payload);
        setSuccess(`Updated customer ${payload.external_customer_id}.`);
      } else {
        await customersApi.create(payload);
        setSuccess(`Created customer ${payload.external_customer_id}.`);
      }
      setModalOpen(false);
      await loadCustomers();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (customer: Customer) => {
    if (!window.confirm(`Delete customer ${customer.external_customer_id}?`)) return;
    setError(null);
    setSuccess(null);
    try {
      await customersApi.remove(customer.id);
      setSuccess(`Deleted customer ${customer.external_customer_id}.`);
      await loadCustomers();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Customer Management</h1>
          <p className="page-subtitle">Create, filter, update, and manage customer profiles</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={openCreate}>
          <Plus size={16} /> Add Customer
        </button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <div className="card">
        <div className="actions-row" style={{ marginBottom: "1rem" }}>
          <select
            className="select"
            style={{ width: 200 }}
            value={contractFilter}
            onChange={(e) => {
              setSkip(0);
              setContractFilter(e.target.value);
            }}
          >
            <option value="">All contracts</option>
            <option value="Month-to-month">Month-to-month</option>
            <option value="One year">One year</option>
            <option value="Two year">Two year</option>
          </select>

          <select
            className="select"
            style={{ width: 160 }}
            value={activeFilter}
            onChange={(e) => {
              setSkip(0);
              setActiveFilter(e.target.value);
            }}
          >
            <option value="">All statuses</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </select>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>External ID</th>
                <th>Name</th>
                <th>Contract</th>
                <th>Tenure</th>
                <th>Monthly ($)</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={8} className="muted">
                    Loading customers...
                  </td>
                </tr>
              ) : customers.length === 0 ? (
                <tr>
                  <td colSpan={8} className="muted">
                    No customers found.
                  </td>
                </tr>
              ) : (
                customers.map((c) => (
                  <tr key={c.id}>
                    <td>{c.id}</td>
                    <td>{c.external_customer_id}</td>
                    <td>{c.full_name || "—"}</td>
                    <td>{c.contract_type}</td>
                    <td>{c.tenure_months} mo</td>
                    <td>{c.monthly_charges}</td>
                    <td>
                      <span className={`badge ${c.is_active ? "badge-success" : "badge-neutral"}`}>
                        {c.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>
                      <div className="actions-row">
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => openEdit(c)}>
                          <Pencil size={13} /> Edit
                        </button>
                        {isAdmin && (
                          <button type="button" className="btn btn-danger btn-sm" onClick={() => handleDelete(c)}>
                            <Trash2 size={13} /> Delete
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="pagination">
          <span>
            Showing {customers.length === 0 ? 0 : skip + 1}–{Math.min(skip + customers.length, total)} of {total}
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

      {modalOpen && (
        <div className="modal-backdrop" onClick={() => setModalOpen(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2 className="card-title">{editing ? "Edit Customer" : "Create Customer"}</h2>
            <form onSubmit={handleSave}>
              <div className="form-grid">
                <div className="field">
                  <label>External Customer ID *</label>
                  <input
                    className="input"
                    required
                    value={form.external_customer_id}
                    onChange={(e) => setForm({ ...form, external_customer_id: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Full Name</label>
                  <input
                    className="input"
                    value={form.full_name ?? ""}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Email</label>
                  <input
                    className="input"
                    type="email"
                    value={form.email ?? ""}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label>Gender</label>
                  <select
                    className="select"
                    value={form.gender}
                    onChange={(e) => setForm({ ...form, gender: e.target.value as Customer["gender"] })}
                  >
                    <option value="Female">Female</option>
                    <option value="Male">Male</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div className="field">
                  <label>Tenure (months)</label>
                  <input
                    className="input"
                    type="number"
                    min={0}
                    required
                    value={form.tenure_months}
                    onChange={(e) => setForm({ ...form, tenure_months: Number(e.target.value) })}
                  />
                </div>
                <div className="field">
                  <label>Contract Type</label>
                  <select
                    className="select"
                    value={form.contract_type}
                    onChange={(e) => setForm({ ...form, contract_type: e.target.value as ContractType })}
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
                    value={form.internet_service}
                    onChange={(e) =>
                      setForm({ ...form, internet_service: e.target.value as Customer["internet_service"] })
                    }
                  >
                    <option value="DSL">DSL</option>
                    <option value="Fiber optic">Fiber optic</option>
                    <option value="No">No</option>
                  </select>
                </div>
                <div className="field">
                  <label>Payment Method</label>
                  <input
                    className="input"
                    required
                    value={form.payment_method}
                    onChange={(e) => setForm({ ...form, payment_method: e.target.value })}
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
                    value={form.monthly_charges}
                    onChange={(e) => setForm({ ...form, monthly_charges: e.target.value })}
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
                    value={form.total_charges}
                    onChange={(e) => setForm({ ...form, total_charges: e.target.value })}
                  />
                </div>
                <label className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={Boolean(form.is_active)}
                    onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                  />
                  Active Account
                </label>
              </div>
              <div className="actions-row" style={{ justifyContent: "flex-end", marginTop: "1.25rem" }}>
                <button type="button" className="btn btn-secondary" onClick={() => setModalOpen(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Saving..." : editing ? "Save Changes" : "Create Customer"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
