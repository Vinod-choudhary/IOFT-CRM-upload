import RecordDocumentsPanel from "../components/documents/RecordDocumentsPanel";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Building2,
  Search,
  RefreshCw,
  MapPin,
  School,
  GraduationCap,
  AlertCircle,
  Plus,
  Power,
  PowerOff,
  Pencil,
  Users,
  Archive,
  RotateCcw,
  Upload,
} from "lucide-react";

import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";
import { useAuth } from "../context/AuthContext";
import InstitutionForm from "../components/forms/InstitutionForm";
import InstitutionContacts from "../components/forms/InstitutionContacts";
import InstitutionImportPanel from "../components/institutions/InstitutionImportPanel";

// ============================================================
// TYPES
// ============================================================

interface SchoolDetails {
  school_type?: string | null;
  education_board?: string | null;
  medium_of_instruction?: string | null;
  grades?: string[] | null;
  student_strength?: number | null;
  academic_year?: string | null;
  facilities?: string[] | null;
  notes?: string | null;
}

interface CollegeDetails {
  college_type?: string | null;
  affiliated_university?: string | null;
  accreditation?: string | null;
  departments?: string[] | null;
  courses?: string[] | null;
  student_strength?: number | null;
  notes?: string | null;
}

type InstitutionStatus = "ACTIVE" | "INACTIVE" | "PROSPECT" | "ARCHIVED";

interface Institution {
  id: number;
  name: string;
  institution_type: "SCHOOL" | "COLLEGE";
  official_name?: string | null;
  website?: string | null;
  official_email?: string | null;
  phone?: string | null;
  alternate_phone?: string | null;
  country?: string | null;
  state: string | null;
  district?: string | null;
  city: string | null;
  locality?: string | null;
  pincode: string | null;
  address: string | null;
  source?: string | null;
  assigned_employee_id?: number | null;
  notes?: string | null;
  status?: InstitutionStatus;
  is_active: boolean;
  archived_at?: string | null;
  school_details?: SchoolDetails | null;
  college_details?: CollegeDetails | null;
  created_at: string;
  updated_at: string;
}

interface InstitutionListResponse {
  total: number;
  institutions: Institution[];
}

// ============================================================
// MAIN INSTITUTIONS PAGE
// ============================================================

export default function Institutions() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();

  // ----------------------------------------------------------
  // STATE MANAGEMENT
  // ----------------------------------------------------------

  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [total, setTotal] = useState(0);

  // Search and filters
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");

  // Loading and error
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Institution form modal
  const [showInstitutionForm, setShowInstitutionForm] = useState(false);
  const [showImportPanel, setShowImportPanel] = useState(false);

  // Selected institution: null means Create mode.
  const [selectedInstitution, setSelectedInstitution] =
    useState<Institution | null>(null);

  // Institution contacts modal. Null means no contacts modal is open.
  const [contactsInstitution, setContactsInstitution] =
    useState<Institution | null>(null);
  const [focusedContactId, setFocusedContactId] = useState<number | null>(null);
  const [focusedContactSearch, setFocusedContactSearch] = useState("");
  const [institutionDetails, setInstitutionDetails] =
    useState<Institution | null>(null);
  const handledInstitutionDeepLink = useRef<string | null>(null);

  // Tracks the institution currently being activated/deactivated.
  const [actionLoadingId, setActionLoadingId] = useState<number | null>(
    null
  );

  // ----------------------------------------------------------
  // ROLE-BASED PERMISSIONS
  // ----------------------------------------------------------

  const userRole = user?.role?.toUpperCase() ?? "";

  // Admin, Management and Employee can create institutions.
  const canCreateInstitution = [
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
  ].includes(userRole);

  // Keep this list aligned with the institution import API permissions.
  const canImportInstitutions = [
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "REGIONAL_MANAGER",
  ].includes(userRole);

  // Admin, Management and Employee can edit institutions.
  const canEditInstitution = [
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
  ].includes(userRole);

  // Only Admin and Management can deactivate/reactivate.
  const canManageInstitutionStatus = [
    "ADMIN",
    "MANAGEMENT",
  ].includes(userRole);

  // These roles match the contact-management permissions in the backend.
  const canManageContacts = [
    "ADMIN",
    "MANAGEMENT",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
  ].includes(userRole);

  // ----------------------------------------------------------
  // FETCH INSTITUTIONS
  // ----------------------------------------------------------

  const fetchInstitutions = useCallback(async () => {
    try {
      const response = await api.get<InstitutionListResponse>(
        "/institutions/",
        {
          params: {
            skip: 0,
            limit: 500,
          },
        }
      );

      setError("");
      setInstitutions(response.data.institutions ?? []);
      setTotal(response.data.total ?? 0);
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, "Unable to load institutions."));
    } finally {
      setLoading(false);
    }
  }, []);

  // Load institutions when the page opens.
  useEffect(() => {
    void Promise.resolve().then(fetchInstitutions);
  }, [fetchInstitutions]);

  useEffect(() => {
    const institutionId = searchParams.get("institutionId");
    const contactId = searchParams.get("contactId");
    if (!institutionId) {
      handledInstitutionDeepLink.current = null;
      return;
    }

    const targetKey = `${institutionId}:${contactId ?? ""}`;
    if (loading || handledInstitutionDeepLink.current === targetKey) return;

    const openTarget = (institution: Institution) => {
      handledInstitutionDeepLink.current = targetKey;
      if (contactId) {
        setFocusedContactId(Number(contactId));
        setFocusedContactSearch(searchParams.get("contactName") ?? "");
        setContactsInstitution(institution);
      } else {
        setInstitutionDetails(institution);
      }
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete("institutionId");
      nextParams.delete("contactId");
      nextParams.delete("contactName");
      setSearchParams(nextParams, { replace: true });
    };

    const institution = institutions.find(
      (item) => item.id === Number(institutionId),
    );
    if (institution) {
      openTarget(institution);
      return;
    }

    handledInstitutionDeepLink.current = targetKey;
    void api
      .get<Institution>(`/institutions/${Number(institutionId)}`)
      .then((response) => {
        if (contactId) {
          setFocusedContactId(Number(contactId));
          setFocusedContactSearch(searchParams.get("contactName") ?? "");
          setContactsInstitution(response.data);
        } else {
          setInstitutionDetails(response.data);
        }
      })
      .catch((err: unknown) => {
        setError(getApiErrorMessage(err, "Unable to load institution details."));
      })
      .finally(() => {
        const nextParams = new URLSearchParams(searchParams);
        nextParams.delete("institutionId");
        nextParams.delete("contactId");
        nextParams.delete("contactName");
        setSearchParams(nextParams, { replace: true });
      });
  }, [institutions, loading, searchParams, setSearchParams]);

  // ----------------------------------------------------------
  // SEARCH AND FILTER LOGIC
  // ----------------------------------------------------------

  const filteredInstitutions = useMemo(() => {
    return institutions.filter((institution) => {
      const query = search.trim().toLowerCase();

      const matchesSearch =
        !query ||
        institution.name.toLowerCase().includes(query) ||
        institution.city?.toLowerCase().includes(query) ||
        institution.state?.toLowerCase().includes(query);

      const matchesType =
        typeFilter === "ALL" ||
        institution.institution_type === typeFilter;

      const effectiveStatus =
        institution.status ??
        (institution.is_active ? "ACTIVE" : "INACTIVE");

      const matchesStatus =
        statusFilter === "ALL" || effectiveStatus === statusFilter;

      return matchesSearch && matchesType && matchesStatus;
    });
  }, [institutions, search, typeFilter, statusFilter]);

  // ----------------------------------------------------------
  // STATISTICS
  // ----------------------------------------------------------

  const schoolCount = institutions.filter(
    (item) => item.institution_type === "SCHOOL"
  ).length;

  const collegeCount = institutions.filter(
    (item) => item.institution_type === "COLLEGE"
  ).length;

  const activeCount = institutions.filter(
    (item) => item.is_active
  ).length;

  // ----------------------------------------------------------
  // OPEN CREATE FORM
  // ----------------------------------------------------------

  const handleAddInstitution = () => {
    setSelectedInstitution(null);
    setShowInstitutionForm(true);
  };

  // ----------------------------------------------------------
  // OPEN EDIT FORM
  // ----------------------------------------------------------

  const handleEditInstitution = (institution: Institution) => {
    setSelectedInstitution(institution);
    setShowInstitutionForm(true);
  };

  // ----------------------------------------------------------
  // OPEN / CLOSE INSTITUTION CONTACTS
  // ----------------------------------------------------------

  const handleOpenContacts = (institution: Institution) => {
    setFocusedContactId(null);
    setFocusedContactSearch("");
    setContactsInstitution(institution);
  };

  const handleCloseContacts = () => {
    setContactsInstitution(null);
    setFocusedContactId(null);
    setFocusedContactSearch("");
  };

  // ----------------------------------------------------------
  // CLOSE INSTITUTION FORM
  // ----------------------------------------------------------

  const handleCloseInstitutionForm = () => {
    setShowInstitutionForm(false);
    setSelectedInstitution(null);
  };

  // ----------------------------------------------------------
  // INSTITUTION CREATE / UPDATE SUCCESS
  // ----------------------------------------------------------

  const handleInstitutionSaved = () => {
    setShowInstitutionForm(false);
    setSelectedInstitution(null);

    // Refresh table and statistics.
    setLoading(true);
    void fetchInstitutions();
  };

  // ----------------------------------------------------------
  // DEACTIVATE / REACTIVATE INSTITUTION
  // ----------------------------------------------------------

  const handleInstitutionStatus = async (
    institution: Institution
  ) => {
    const action = institution.is_active
      ? "deactivate"
      : "reactivate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} "${institution.name}"?`
    );

    if (!confirmed) {
      return;
    }

    try {
      setError("");
      setActionLoadingId(institution.id);

      await api.patch(
        `/institutions/${institution.id}/${action}`
      );

      await fetchInstitutions();
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, `Unable to ${action} institution.`));
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleArchiveRestore = async (institution: Institution) => {
    const archived = (institution.status ??
      (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ARCHIVED";
    const nextStatus = archived ? "ACTIVE" : "ARCHIVED";
    const action = archived ? "restore" : "archive";
    if (!window.confirm(`Are you sure you want to ${action} "${institution.name}"?`)) {
      return;
    }

    try {
      setError("");
      setActionLoadingId(institution.id);
      await api.patch(`/institutions/${institution.id}/status`, { status: nextStatus });
      await fetchInstitutions();
    } catch (err: unknown) {
      setError(getApiErrorMessage(err, `Unable to ${action} institution.`));
    } finally {
      setActionLoadingId(null);
    }
  };

  // ==========================================================
  // PAGE UI
  // ==========================================================

  return (
    <div className="space-y-6">

      {/* ================================================== */}
      {/* PAGE HEADING */}
      {/* ================================================== */}

      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">

        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Institutions
          </h1>

          <p className="mt-1 text-sm text-slate-500">
            Manage schools, colleges and institutional records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">

          {/* ADD INSTITUTION */}

          {canCreateInstitution && (
            <button
              type="button"
              onClick={handleAddInstitution}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-blue-700"
            >
              <Plus size={17} />
              Add Institution
            </button>
          )}

          {canImportInstitutions && (
            <button
              type="button"
              onClick={() => setShowImportPanel((current) => !current)}
              aria-expanded={showImportPanel}
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm font-medium text-blue-700 shadow-sm transition hover:bg-blue-100"
            >
              <Upload size={16} />
              Import CSV
            </button>
          )}

          {/* REFRESH */}

          <button
            type="button"
            onClick={() => {
              setLoading(true);
              void fetchInstitutions();
            }}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw
              size={16}
              className={loading ? "animate-spin" : ""}
            />
            Refresh
          </button>

        </div>
      </div>

      {showImportPanel && canImportInstitutions && (
        <InstitutionImportPanel
          onClose={() => setShowImportPanel(false)}
          onImported={() => {
            setLoading(true);
            void fetchInstitutions();
          }}
        />
      )}

      {/* ================================================== */}
      {/* STATISTICS */}
      {/* ================================================== */}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

        <StatCard
          title="Total Institutions"
          value={total}
          icon={<Building2 size={21} />}
        />

        <StatCard
          title="Schools"
          value={schoolCount}
          icon={<School size={21} />}
        />

        <StatCard
          title="Colleges"
          value={collegeCount}
          icon={<GraduationCap size={21} />}
        />

        <StatCard
          title="Active Institutions"
          value={activeCount}
          icon={<Building2 size={21} />}
        />

      </div>

      {/* ================================================== */}
      {/* SEARCH AND FILTERS */}
      {/* ================================================== */}

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">

        <div className="flex flex-col gap-3 lg:flex-row">

          {/* SEARCH */}

          <div className="relative flex-1">

            <Search
              size={18}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search institution, city or state..."
              className="h-11 w-full rounded-lg border border-slate-200 bg-white pl-10 pr-4 text-sm outline-none transition focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
            />

          </div>

          {/* CATEGORY FILTER */}

          <select
            value={typeFilter}
            onChange={(event) => setTypeFilter(event.target.value)}
            className="h-11 rounded-lg border border-slate-200 bg-white px-4 text-sm text-slate-700 outline-none focus:border-blue-400"
          >
            <option value="ALL">All Categories</option>
            <option value="SCHOOL">Schools</option>
            <option value="COLLEGE">Colleges</option>
          </select>

          {/* STATUS FILTER */}

          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            className="h-11 rounded-lg border border-slate-200 bg-white px-4 text-sm text-slate-700 outline-none focus:border-blue-400"
          >
            <option value="ALL">All Status</option>
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
            <option value="PROSPECT">Prospect</option>
            <option value="ARCHIVED">Archived</option>
          </select>

        </div>
      </div>

      {/* ================================================== */}
      {/* ERROR MESSAGE */}
      {/* ================================================== */}

      {error && (
        <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">

          <AlertCircle
            size={19}
            className="mt-0.5 shrink-0"
          />

          <div className="flex-1">
            {error}
          </div>

          <button
            type="button"
            onClick={() => {
              setLoading(true);
              void fetchInstitutions();
            }}
            className="font-semibold underline"
          >
            Retry
          </button>

        </div>
      )}

      {/* ================================================== */}
      {/* INSTITUTION TABLE */}
      {/* ================================================== */}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">

        {/* TABLE HEADER */}

        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">

          <h2 className="font-semibold text-slate-900">
            Institution Records
          </h2>

          <span className="text-xs text-slate-500">
            {filteredInstitutions.length} records shown
          </span>

        </div>

        {/* LOADING STATE */}

        {loading ? (

          <div className="flex items-center justify-center p-12 text-sm text-slate-500">
            <RefreshCw
              size={17}
              className="mr-2 animate-spin"
            />
            Loading institutions...
          </div>

        ) : !error && filteredInstitutions.length === 0 ? (

          /* EMPTY STATE */

          <div className="p-12 text-center">

            <Building2
              size={36}
              className="mx-auto text-slate-300"
            />

            <p className="mt-3 font-medium text-slate-700">
              No institutions found
            </p>

            <p className="mt-1 text-sm text-slate-500">
              Try changing your search or filters.
            </p>

          </div>

        ) : (

          /* DATA TABLE */

          <div className="overflow-x-auto">

            <table className="w-full min-w-[1100px] text-left">

              {/* TABLE COLUMNS */}

              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">

                <tr>

                  <th className="px-5 py-4 font-semibold">
                    Institution
                  </th>

                  <th className="px-5 py-4 font-semibold">
                    Category
                  </th>

                  <th className="px-5 py-4 font-semibold">
                    Location
                  </th>

                  <th className="px-5 py-4 font-semibold">
                    Status
                  </th>

                  <th className="px-5 py-4 font-semibold">
                    Institution ID
                  </th>

                  <th className="px-5 py-4 font-semibold">
                    Actions
                  </th>

                </tr>

              </thead>

              {/* TABLE ROWS */}

              <tbody className="divide-y divide-slate-100">

                {filteredInstitutions.map((institution) => (

                  <tr
                    key={institution.id}
                    className="transition hover:bg-slate-50"
                  >

                    {/* INSTITUTION NAME AND ADDRESS */}

                    <td className="px-5 py-4">

                      <div className="font-medium text-slate-900">
                        {institution.name}
                      </div>

                      <div className="mt-1 max-w-xs truncate text-xs text-slate-500">
                        {institution.address || "No address provided"}
                      </div>

                    </td>

                    {/* CATEGORY */}

                    <td className="px-5 py-4">

                      <span
                        className={`inline-flex rounded-full px-3 py-1 text-xs font-medium ${
                          institution.institution_type === "SCHOOL"
                            ? "bg-blue-50 text-blue-700"
                            : "bg-purple-50 text-purple-700"
                        }`}
                      >
                        {institution.institution_type}
                      </span>

                    </td>

                    {/* LOCATION */}

                    <td className="px-5 py-4">

                      <div className="flex items-center gap-2 text-sm text-slate-600">

                        <MapPin
                          size={15}
                          className="shrink-0 text-slate-400"
                        />

                        {[
                          institution.city,
                          institution.state,
                        ]
                          .filter(Boolean)
                          .join(", ") || "Not provided"}

                      </div>

                    </td>

                    {/* STATUS */}

                    <td className="px-5 py-4">

                      <span
                        className={`inline-flex rounded-full px-3 py-1 text-xs font-medium ${
                          (institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ACTIVE"
                            ? "bg-green-50 text-green-700"
                            : (institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "PROSPECT"
                              ? "bg-amber-50 text-amber-700"
                              : (institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ARCHIVED"
                                ? "bg-slate-100 text-slate-600"
                                : "bg-red-50 text-red-700"
                        }`}
                      >
                        {(institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")).charAt(0) +
                          (institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")).slice(1).toLowerCase()}
                      </span>

                    </td>

                    {/* INSTITUTION ID */}

                    <td className="px-5 py-4 text-sm text-slate-500">
                      #{institution.id}
                    </td>

                    {/* ACTIONS */}

                    <td className="px-5 py-4">

                      <div className="flex items-center gap-2">

                        {/* MANAGE CONTACTS */}

                        {canManageContacts && (
                          <button
                            type="button"
                            onClick={() => handleOpenContacts(institution)}
                            title="Manage institution contacts"
                            aria-label={`Manage contacts for ${institution.name}`}
                            className="inline-flex items-center gap-2 whitespace-nowrap rounded-lg bg-purple-50 px-3 py-2 text-xs font-semibold text-purple-700 transition hover:bg-purple-100"
                          >
                            <Users size={14} />
                            Contacts
                          </button>
                        )}

                        {/* EDIT */}

                        {canEditInstitution && (
                          <button
                            type="button"
                            onClick={() =>
                              handleEditInstitution(institution)
                            }
                            title="Edit institution"
                            aria-label={`Edit ${institution.name}`}
                            className="inline-flex items-center gap-2 whitespace-nowrap rounded-lg bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700 transition hover:bg-blue-100"
                          >
                            <Pencil size={14} />
                            Edit
                          </button>
                        )}

                        {/* DEACTIVATE / REACTIVATE */}

                        {canManageInstitutionStatus &&
                          (institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) !== "ARCHIVED" && (
                            <button
                              type="button"
                              onClick={() => void handleInstitutionStatus(institution)}
                              disabled={actionLoadingId === institution.id}
                              className={`inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${
                                institution.is_active
                                  ? "bg-red-50 text-red-700 hover:bg-red-100"
                                  : "bg-green-50 text-green-700 hover:bg-green-100"
                              }`}
                            >
                              {actionLoadingId === institution.id ? (
                                <>
                                  <RefreshCw size={14} className="animate-spin" />
                                  Processing...
                                </>
                              ) : institution.is_active ? (
                                <>
                                  <Power size={14} />
                                  Deactivate
                                </>
                              ) : (
                                <>
                                  <PowerOff size={14} />
                                  Reactivate
                                </>
                              )}
                            </button>
                          )}

                        {canManageInstitutionStatus && (
                          <button
                            type="button"
                            onClick={() => void handleArchiveRestore(institution)}
                            disabled={actionLoadingId === institution.id}
                            title={(institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ARCHIVED"
                              ? "Restore institution"
                              : "Archive institution"}
                            className={`inline-flex items-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${
                              (institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ARCHIVED"
                                ? "bg-green-50 text-green-700 hover:bg-green-100"
                                : "bg-amber-50 text-amber-700 hover:bg-amber-100"
                            }`}
                          >
                            {(institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ARCHIVED"
                              ? <RotateCcw size={14} />
                              : <Archive size={14} />}
                            {(institution.status ?? (institution.is_active ? "ACTIVE" : "INACTIVE")) === "ARCHIVED"
                              ? "Restore"
                              : "Archive"}
                          </button>
                        )}

                        {!canEditInstitution &&
                          !canManageInstitutionStatus &&
                          !canManageContacts && (
                            <span className="text-xs text-slate-400">
                              No actions available
                            </span>
                          )}

                      </div>

                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        )}

      </div>

      {/* ================================================== */}
      {/* CREATE / EDIT INSTITUTION MODAL */}
      {/* ================================================== */}

      {showInstitutionForm && (
        <InstitutionForm
          institution={selectedInstitution}
          onClose={handleCloseInstitutionForm}
          onSuccess={handleInstitutionSaved}
        />
      )}

      {/* ================================================== */}
      {/* INSTITUTION CONTACTS MODAL */}
      {/* ================================================== */}

      {contactsInstitution && (
        <InstitutionContacts
          institution={{
            id: contactsInstitution.id,
            name: contactsInstitution.name,
          }}
          initialContactId={focusedContactId ?? undefined}
          initialSearch={focusedContactSearch}
          onClose={handleCloseContacts}
        />
      )}

      {institutionDetails && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setInstitutionDetails(null);
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="institution-details-title"
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-blue-600">
                  {institutionDetails.institution_type}
                </p>
                <h2
                  id="institution-details-title"
                  className="mt-1 text-xl font-bold text-slate-900"
                >
                  {institutionDetails.name}
                </h2>
                {institutionDetails.official_name && (
                  <p className="mt-1 text-sm text-slate-500">
                    {institutionDetails.official_name}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setInstitutionDetails(null)}
                aria-label="Close institution details"
                className="rounded-lg px-2 py-1 text-2xl leading-none text-slate-400 hover:bg-slate-100"
              >
                ×
              </button>
            </div>
            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              {[
                ["Status", institutionDetails.status ?? (institutionDetails.is_active ? "ACTIVE" : "INACTIVE")],
                ["Email", institutionDetails.official_email],
                ["Phone", institutionDetails.phone],
                ["Alternate phone", institutionDetails.alternate_phone],
                ["Website", institutionDetails.website],
                ["Location", [institutionDetails.locality, institutionDetails.city, institutionDetails.district, institutionDetails.state, institutionDetails.pincode].filter(Boolean).join(", ")],
                ["Country", institutionDetails.country],
                ["Address", institutionDetails.address],
                ["Notes", institutionDetails.notes],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg bg-slate-50 p-3">
                  <dt className="text-xs font-semibold text-slate-500">{label}</dt>
                  <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-800">
                    {value || "—"}
                  </dd>
                </div>
              ))}
            </dl>
            <RecordDocumentsPanel module="INSTITUTION" recordId={institutionDetails.id} recordName={institutionDetails.name} />
          </section>
        </div>
      )}

    </div>
  );
}

// ============================================================
// REUSABLE STATISTICS CARD
// ============================================================

function StatCard({
  title,
  value,
  icon,
}: {
  title: string;
  value: number;
  icon: React.ReactNode;
}) {

  return (

    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">

      <div className="flex items-center justify-between">

        <p className="text-sm text-slate-500">
          {title}
        </p>

        <div className="rounded-lg bg-blue-50 p-2.5 text-blue-600">
          {icon}
        </div>

      </div>

      <p className="mt-4 text-2xl font-bold text-slate-900">
        {value}
      </p>

    </div>

  );
}
