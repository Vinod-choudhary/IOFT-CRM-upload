import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  Archive,
  Check,
  Edit2,
  Mail,
  Phone,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  RotateCcw,
  UserRound,
  X,
} from "lucide-react";

import api from "../../services/api";
import { useAuth } from "../../context/AuthContext";

// ============================================================
// TYPES
// ============================================================

interface InstitutionSummary {
  id: number;
  name: string;
}

type ContactStatus = "ACTIVE" | "INACTIVE";

interface InstitutionContact {
  id: number;
  institution_id: number;
  full_name: string;
  designation: string | null;
  department: string | null;
  email: string | null;
  phone: string | null;
  alternate_phone: string | null;
  is_primary: boolean;
  preferred_communication: string | null;
  decision_making_authority: boolean;
  contact_status: ContactStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

interface ContactListResponse {
  total: number;
  skip: number;
  limit: number;
  contacts: InstitutionContact[];
}

interface ContactFormData {
  full_name: string;
  designation: string;
  department: string;
  email: string;
  phone: string;
  alternate_phone: string;
  is_primary: boolean;
  preferred_communication: string;
  decision_making_authority: boolean;
  contact_status: ContactStatus;
  notes: string;
}

interface InstitutionContactsProps {
  institution: InstitutionSummary;
  initialContactId?: number;
  initialSearch?: string;
  onClose: () => void;
}

interface ApiErrorResponse {
  detail?: string | Array<{ msg?: string }>;
}

// ============================================================
// CONSTANTS
// ============================================================

const EMPTY_FORM: ContactFormData = {
  full_name: "",
  designation: "",
  department: "",
  email: "",
  phone: "",
  alternate_phone: "",
  is_primary: false,
  preferred_communication: "",
  decision_making_authority: false,
  contact_status: "ACTIVE",
  notes: "",
};

const ALLOWED_ROLES = [
  "ADMIN",
  "MANAGEMENT",
  "EMPLOYEE",
  "TRAINER_COORDINATOR",
];

// ============================================================
// ERROR HANDLING AND VALIDATION
// ============================================================

function getApiErrorMessage(error: unknown, fallback: string): string {
  const response = (
    error as { response?: { data?: ApiErrorResponse } }
  )?.response?.data;

  const detail = response?.detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg).filter(Boolean).join(", ") || fallback;
  }

  return fallback;
}

function validateContact(form: ContactFormData): string | null {
  const fullName = form.full_name.trim();

  if (fullName.length < 2 || fullName.length > 150) {
    return "Contact name must contain between 2 and 150 characters.";
  }

  if (form.designation.trim().length > 100) {
    return "Designation cannot exceed 100 characters.";
  }

  if (form.department.trim().length > 100) {
    return "Department cannot exceed 100 characters.";
  }

  if (form.email.trim()) {
    const email = form.email.trim();
    const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

    if (email.length > 254 || !emailPattern.test(email)) {
      return "Enter a valid email address.";
    }
  }

  for (const [label, value] of [
    ["Phone number", form.phone],
    ["Alternate phone number", form.alternate_phone],
  ]) {
    const trimmed = value.trim();
    if (trimmed && (trimmed.length < 7 || trimmed.length > 20)) {
      return `${label} must contain between 7 and 20 characters.`;
    }
  }

  if (form.preferred_communication.trim().length > 30) {
    return "Preferred communication cannot exceed 30 characters.";
  }

  if (form.notes.length > 2000) {
    return "Notes cannot exceed 2000 characters.";
  }

  return null;
}

function toPayload(form: ContactFormData) {
  return {
    full_name: form.full_name.trim(),
    designation: form.designation.trim() || null,
    department: form.department.trim() || null,
    email: form.email.trim().toLowerCase() || null,
    phone: form.phone.trim() || null,
    alternate_phone: form.alternate_phone.trim() || null,
    is_primary: form.is_primary,
    preferred_communication: form.preferred_communication.trim() || null,
    decision_making_authority: form.decision_making_authority,
    contact_status: form.contact_status,
    notes: form.notes.trim() || null,
  };
}

// ============================================================
// MAIN COMPONENT
// ============================================================

export default function InstitutionContacts({
  institution,
  initialContactId,
  initialSearch,
  onClose,
}: InstitutionContactsProps) {
  const { user } = useAuth();
  const userRole = user?.role?.trim().toUpperCase() ?? "";
  const canManageContacts = ALLOWED_ROLES.includes(userRole);

  const [contacts, setContacts] = useState<InstitutionContact[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [actionContactId, setActionContactId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState(initialSearch ?? "");
  const [showArchived, setShowArchived] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editingContact, setEditingContact] =
    useState<InstitutionContact | null>(null);
  const [form, setForm] = useState<ContactFormData>(EMPTY_FORM);
  const [formError, setFormError] = useState("");

  // ----------------------------------------------------------
  // FETCH CONTACTS
  // ----------------------------------------------------------

  const fetchContacts = useCallback(async () => {
    try {
      const response = await api.get<ContactListResponse>(
        `/institutions/${institution.id}/contacts`,
        {
          params: {
            skip: 0,
            limit: 500,
            include_archived: showArchived,
          },
        },
      );

      setError("");
      setContacts(response.data.contacts ?? []);
      setTotal(response.data.total ?? 0);
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to load institution contacts."),
      );
    } finally {
      setLoading(false);
    }
  }, [institution.id, showArchived]);

  useEffect(() => {
    void Promise.resolve().then(fetchContacts);
  }, [fetchContacts]);

  // ----------------------------------------------------------
  // SEARCH AND SUMMARY
  // ----------------------------------------------------------

  const filteredContacts = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return contacts;

    return contacts.filter((contact) =>
      [
        contact.full_name,
        contact.designation,
        contact.department,
        contact.email,
        contact.phone,
        contact.alternate_phone,
        contact.preferred_communication,
        contact.contact_status,
        contact.notes,
      ]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(query)),
    );
  }, [contacts, search]);

  const activeContacts = contacts.filter(
    (contact) => !contact.archived_at && contact.contact_status === "ACTIVE",
  );

  const primaryContacts = activeContacts.filter(
    (contact) => contact.is_primary,
  );

  // ----------------------------------------------------------
  // FORM HANDLERS
  // ----------------------------------------------------------

  const openCreateForm = () => {
    setEditingContact(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setShowForm(true);
  };

  const openEditForm = (contact: InstitutionContact) => {
    setEditingContact(contact);
    setForm({
      full_name: contact.full_name,
      designation: contact.designation ?? "",
      department: contact.department ?? "",
      email: contact.email ?? "",
      phone: contact.phone ?? "",
      alternate_phone: contact.alternate_phone ?? "",
      is_primary: contact.is_primary,
      preferred_communication: contact.preferred_communication ?? "",
      decision_making_authority: contact.decision_making_authority,
      contact_status: contact.contact_status,
      notes: contact.notes ?? "",
    });
    setFormError("");
    setShowForm(true);
  };

  const closeForm = () => {
    if (saving) return;
    setShowForm(false);
    setEditingContact(null);
    setForm(EMPTY_FORM);
    setFormError("");
  };

  const updateFormField = <K extends keyof ContactFormData>(
    field: K,
    value: ContactFormData[K],
  ) => {
    setForm((previous) => ({ ...previous, [field]: value }));
  };

  // ----------------------------------------------------------
  // CREATE / UPDATE CONTACT
  // ----------------------------------------------------------

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError("");

    const validationError = validateContact(form);
    if (validationError) {
      setFormError(validationError);
      return;
    }

    if (!canManageContacts) {
      setFormError("You do not have permission to manage contacts.");
      return;
    }

    setSaving(true);

    try {
      const payload = toPayload(form);

      if (editingContact) {
        await api.put(
          `/institutions/${institution.id}/contacts/${editingContact.id}`,
          payload,
        );
      } else {
        await api.post(
          `/institutions/${institution.id}/contacts`,
          payload,
        );
      }

      setShowForm(false);
      setEditingContact(null);
      setForm(EMPTY_FORM);
      setFormError("");
      await fetchContacts();
    } catch (err: unknown) {
      setFormError(
        getApiErrorMessage(
          err,
          editingContact
            ? "Unable to update contact."
            : "Unable to create contact.",
        ),
      );
    } finally {
      setSaving(false);
    }
  };

  // ----------------------------------------------------------
  // ARCHIVE / RESTORE
  // ----------------------------------------------------------

  const handleArchive = async (contact: InstitutionContact) => {
    const confirmed = window.confirm(
      `Archive ${contact.full_name}? The contact record will be retained and can be restored later.`,
    );
    if (!confirmed) return;

    setActionContactId(contact.id);
    setError("");

    try {
      await api.patch(
        `/institutions/${institution.id}/contacts/${contact.id}/archive`,
      );
      await fetchContacts();
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, "Unable to archive this contact."));
    } finally {
      setActionContactId(null);
    }
  };

  const handleRestore = async (contact: InstitutionContact) => {
    setActionContactId(contact.id);
    setError("");

    try {
      await api.patch(
        `/institutions/${institution.id}/contacts/${contact.id}/restore`,
      );
      await fetchContacts();
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, "Unable to restore this contact."));
    } finally {
      setActionContactId(null);
    }
  };

  // ==========================================================
  // PAGE UI
  // ==========================================================

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/50 p-3 backdrop-blur-sm sm:p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !showForm) onClose();
      }}
    >
      <div className="flex max-h-[94vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        {/* HEADER */}
        <div className="flex items-start justify-between border-b border-slate-200 px-5 py-5 sm:px-7">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-blue-600">
              <UserRound size={15} />
              Institution Contacts
            </div>
            <h2 className="mt-2 truncate text-xl font-bold text-slate-900 sm:text-2xl">
              {institution.name}
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Manage contact persons and communication details for this institution.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close contacts"
            className="ml-3 rounded-lg p-2 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
          >
            <X size={21} />
          </button>
        </div>

        {/* SUMMARY */}
        <div className="grid grid-cols-1 gap-3 border-b border-slate-100 bg-slate-50 px-5 py-4 sm:grid-cols-3 sm:px-7">
          <SummaryCard label="Total Loaded" value={total} />
          <SummaryCard label="Active Contacts" value={activeContacts.length} />
          <SummaryCard label="Primary Contacts" value={primaryContacts.length} />
        </div>

        {/* TOOLBAR */}
        <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-7">
          <div className="relative flex-1">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, designation, department, email..."
              className="h-10 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-sm outline-none transition focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            <label className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={showArchived}
                onChange={(event) => {
                  setLoading(true);
                  setShowArchived(event.target.checked);
                }}
                className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              Include archived
            </label>

            <button
              type="button"
              onClick={() => {
                setLoading(true);
                void fetchContacts();
              }}
              disabled={loading}
              className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw size={15} className={loading ? "animate-spin" : ""} />
              Refresh
            </button>

            {canManageContacts && !showArchived && (
              <button
                type="button"
                onClick={openCreateForm}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700"
              >
                <Plus size={16} />
                Add Contact
              </button>
            )}
          </div>
        </div>

        {/* ERROR */}
        {error && (
          <div className="mx-5 mt-4 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 sm:mx-7">
            <AlertCircle size={18} className="mt-0.5 shrink-0" />
            <div className="flex-1">{error}</div>
            <button
              type="button"
              onClick={() => {
                setLoading(true);
                void fetchContacts();
              }}
              className="font-semibold underline"
            >
              Retry
            </button>
          </div>
        )}

        {/* CONTACT LIST */}
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-7">
          {loading ? (
            <div className="flex items-center justify-center py-16 text-sm text-slate-500">
              <RefreshCw size={18} className="mr-2 animate-spin" />
              Loading contacts...
            </div>
          ) : !error && filteredContacts.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 px-5 py-14 text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-blue-50 text-blue-600">
                <UserRound size={26} />
              </div>
              <h3 className="mt-4 font-semibold text-slate-800">
                {search
                  ? "No matching contacts"
                  : showArchived
                    ? "No contacts found"
                    : "No contacts added yet"}
              </h3>
              <p className="mx-auto mt-2 max-w-sm text-sm text-slate-500">
                {search
                  ? "Try another search term."
                  : "Add contact persons to keep institution communication details organized."}
              </p>
              {!search && canManageContacts && !showArchived && (
                <button
                  type="button"
                  onClick={openCreateForm}
                  className="mt-5 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
                >
                  <Plus size={16} />
                  Add First Contact
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {filteredContacts.map((contact) => {
                const archived = Boolean(contact.archived_at);
                const busy = actionContactId === contact.id;

                return (
                  <article
                    key={contact.id}
                    className={`rounded-xl border bg-white p-5 shadow-sm transition hover:shadow-md ${
                      contact.id === initialContactId
                        ? "border-blue-400 ring-2 ring-blue-100"
                        : archived
                        ? "border-amber-200 opacity-80"
                        : "border-slate-200 hover:border-blue-200"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex min-w-0 items-start gap-3">
                        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
                          <UserRound size={21} />
                        </div>
                        <div className="min-w-0">
                          <h3 className="truncate font-semibold text-slate-900">
                            {contact.full_name}
                          </h3>
                          <p className="mt-1 truncate text-sm text-slate-500">
                            {contact.designation || "No designation provided"}
                            {contact.department ? ` · ${contact.department}` : ""}
                          </p>
                        </div>
                      </div>

                      {canManageContacts && !archived && (
                        <button
                          type="button"
                          onClick={() => openEditForm(contact)}
                          aria-label={`Edit ${contact.full_name}`}
                          className="rounded-lg border border-slate-200 p-2 text-slate-500 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700"
                        >
                          <Edit2 size={15} />
                        </button>
                      )}
                    </div>

                    <div className="mt-5 space-y-3 border-t border-slate-100 pt-4">
                      {contact.email && (
                        <div className="flex items-center gap-2 text-sm text-slate-600">
                          <Mail size={16} className="shrink-0 text-slate-400" />
                          <a
                            href={`mailto:${contact.email}`}
                            className="min-w-0 break-all hover:text-blue-700"
                          >
                            {contact.email}
                          </a>
                        </div>
                      )}

                      {contact.phone && (
                        <div className="flex items-center gap-2 text-sm text-slate-600">
                          <Phone size={16} className="shrink-0 text-slate-400" />
                          <a
                            href={`tel:${contact.phone}`}
                            className="hover:text-blue-700"
                          >
                            {contact.phone}
                          </a>
                        </div>
                      )}

                      {contact.alternate_phone && (
                        <div className="text-sm text-slate-600">
                          Alternate: {contact.alternate_phone}
                        </div>
                      )}

                      {contact.preferred_communication && (
                        <div className="text-sm text-slate-600">
                          Preferred communication: {contact.preferred_communication}
                        </div>
                      )}

                      {contact.decision_making_authority && (
                        <div className="text-xs font-medium text-indigo-700">
                          Has decision-making authority
                        </div>
                      )}

                      {contact.notes && (
                        <p className="whitespace-pre-wrap break-words text-sm text-slate-500">
                          {contact.notes}
                        </p>
                      )}
                    </div>

                    <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
                      <div className="flex flex-wrap items-center gap-2">
                        {contact.is_primary && (
                          <span className="inline-flex items-center gap-1.5 rounded-full bg-green-50 px-3 py-1.5 text-xs font-semibold text-green-700">
                            <ShieldCheck size={14} />
                            Primary Contact
                          </span>
                        )}

                        <span
                          className={`rounded-full px-3 py-1.5 text-xs font-semibold ${
                            archived
                              ? "bg-amber-50 text-amber-700"
                              : contact.contact_status === "ACTIVE"
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-slate-100 text-slate-600"
                          }`}
                        >
                          {archived ? "Archived" : contact.contact_status}
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        <span className="text-xs text-slate-400">
                          ID #{contact.id}
                        </span>

                        {canManageContacts && archived && (
                          <button
                            type="button"
                            onClick={() => void handleRestore(contact)}
                            disabled={busy}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-green-50 px-3 py-2 text-xs font-semibold text-green-700 hover:bg-green-100 disabled:opacity-50"
                          >
                            {busy ? (
                              <RefreshCw size={13} className="animate-spin" />
                            ) : (
                              <RotateCcw size={13} />
                            )}
                            Restore
                          </button>
                        )}

                        {canManageContacts && !archived && (
                          <button
                            type="button"
                            onClick={() => void handleArchive(contact)}
                            disabled={busy}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-700 hover:bg-amber-100 disabled:opacity-50"
                          >
                            {busy ? (
                              <RefreshCw size={13} className="animate-spin" />
                            ) : (
                              <Archive size={13} />
                            )}
                            Archive
                          </button>
                        )}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>

        {/* FOOTER */}
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-5 py-3 sm:px-7">
          <p className="text-xs text-slate-500">
            Showing {filteredContacts.length} of {total} contacts
          </p>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            Back to Institutions
          </button>
        </div>
      </div>

      {/* CREATE / EDIT CONTACT MODAL */}
      {showForm && (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-slate-950/60 p-3 sm:p-6">
          <div className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-2xl">
            <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white px-5 py-4 sm:px-6">
              <div>
                <h3 className="font-bold text-slate-900">
                  {editingContact ? "Edit Contact" : "Add Institution Contact"}
                </h3>
                <p className="mt-1 text-xs text-slate-500">{institution.name}</p>
              </div>
              <button
                type="button"
                onClick={closeForm}
                disabled={saving}
                aria-label="Close contact form"
                className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 disabled:opacity-50"
              >
                <X size={19} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4 p-5 sm:p-6">
              {formError && (
                <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                  <AlertCircle size={17} className="mt-0.5 shrink-0" />
                  <span>{formError}</span>
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <FormField label="Full Name" required>
                  <input
                    type="text"
                    required
                    minLength={2}
                    maxLength={150}
                    value={form.full_name}
                    onChange={(event) => updateFormField("full_name", event.target.value)}
                    placeholder="Enter contact person's name"
                    className={inputClass}
                  />
                </FormField>

                <FormField label="Designation">
                  <input
                    type="text"
                    maxLength={100}
                    value={form.designation}
                    onChange={(event) => updateFormField("designation", event.target.value)}
                    placeholder="Principal, HOD, Coordinator"
                    className={inputClass}
                  />
                </FormField>

                <FormField label="Department">
                  <input
                    type="text"
                    maxLength={100}
                    value={form.department}
                    onChange={(event) => updateFormField("department", event.target.value)}
                    placeholder="Computer Science, Administration"
                    className={inputClass}
                  />
                </FormField>

                <FormField label="Email Address">
                  <input
                    type="email"
                    maxLength={254}
                    value={form.email}
                    onChange={(event) => updateFormField("email", event.target.value)}
                    placeholder="name@institution.edu"
                    className={inputClass}
                  />
                </FormField>

                <FormField label="Phone Number">
                  <input
                    type="tel"
                    maxLength={20}
                    value={form.phone}
                    onChange={(event) => updateFormField("phone", event.target.value)}
                    placeholder="Enter phone number"
                    className={inputClass}
                  />
                </FormField>

                <FormField label="Alternate Phone Number">
                  <input
                    type="tel"
                    maxLength={20}
                    value={form.alternate_phone}
                    onChange={(event) => updateFormField("alternate_phone", event.target.value)}
                    placeholder="Enter alternate number"
                    className={inputClass}
                  />
                </FormField>

                <FormField label="Preferred Communication">
                  <select
                    value={form.preferred_communication}
                    onChange={(event) => updateFormField("preferred_communication", event.target.value)}
                    className={inputClass}
                  >
                    <option value="">Select preference</option>
                    <option value="Phone">Phone</option>
                    <option value="Email">Email</option>
                    <option value="WhatsApp">WhatsApp</option>
                    <option value="SMS">SMS</option>
                    <option value="In Person">In Person</option>
                    <option value="Other">Other</option>
                  </select>
                </FormField>

                <FormField label="Contact Status">
                  <select
                    value={form.contact_status}
                    onChange={(event) => updateFormField("contact_status", event.target.value as ContactStatus)}
                    className={inputClass}
                  >
                    <option value="ACTIVE">Active</option>
                    <option value="INACTIVE">Inactive</option>
                  </select>
                </FormField>
              </div>

              <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    checked={form.is_primary}
                    onChange={(event) => updateFormField("is_primary", event.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                  />
                  <span>
                    <span className="block text-sm font-semibold text-slate-800">
                      Primary Contact
                    </span>
                    <span className="mt-1 block text-xs text-slate-500">
                      This person is one of the institution's primary contacts. Multiple primary contacts are allowed.
                    </span>
                  </span>
                </label>

                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    checked={form.decision_making_authority}
                    onChange={(event) => updateFormField("decision_making_authority", event.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                  />
                  <span>
                    <span className="block text-sm font-semibold text-slate-800">
                      Decision-Making Authority
                    </span>
                    <span className="mt-1 block text-xs text-slate-500">
                      Indicates whether this contact can make institutional decisions.
                    </span>
                  </span>
                </label>
              </div>

              <FormField label="Notes">
                <textarea
                  rows={3}
                  maxLength={2000}
                  value={form.notes}
                  onChange={(event) => updateFormField("notes", event.target.value)}
                  placeholder="Additional contact information..."
                  className={`${inputClass} h-auto py-2`}
                />
                <p className="mt-1 text-right text-xs text-slate-400">
                  {form.notes.length}/2000
                </p>
              </FormField>

              <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
                <button
                  type="button"
                  onClick={closeForm}
                  disabled={saving}
                  className="rounded-lg border border-slate-200 px-5 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {saving ? (
                    <>
                      <RefreshCw size={15} className="animate-spin" />
                      Saving...
                    </>
                  ) : (
                    <>
                      <Check size={16} />
                      {editingContact ? "Save Changes" : "Create Contact"}
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================================
// REUSABLE FORM COMPONENTS
// ============================================================

const inputClass =
  "h-11 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none transition focus:border-blue-400 focus:ring-2 focus:ring-blue-100";

function FormField({
  label,
  required = false,
  children,
}: {
  label: string;
  required?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div>
      <label className="mb-1.5 block text-sm font-medium text-slate-700">
        {label} {required && <span className="text-red-500">*</span>}
      </label>
      {children}
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
        {label}
      </p>
      <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
    </div>
  );
}
