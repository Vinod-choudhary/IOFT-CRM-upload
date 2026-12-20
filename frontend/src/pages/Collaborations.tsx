import RecordDocumentsPanel from "../components/documents/RecordDocumentsPanel";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Handshake,
  GraduationCap,
  School,
  Plus,
  Search,
  RefreshCw,
  X,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";
import { useAuth } from "../context/AuthContext";

// ============================================================
// TYPES
// ============================================================

type PartnershipStatus =
  | "ACTIVE"
  | "PAUSED"
  | "COMPLETED"
  | "TERMINATED";

type EngagementStatus =
  | "PLANNED"
  | "ACTIVE"
  | "COMPLETED"
  | "CANCELLED";

type EngagementType =
  | "WORKSHOP"
  | "SEMINAR"
  | "INTERNSHIP"
  | "INDUSTRIAL_VISIT"
  | "PLACEMENT_DRIVE"
  | "TRAINING"
  | "OTHER";

interface Institution {
  id: number;
  name: string;
  institution_type: "SCHOOL" | "COLLEGE";
  city: string | null;
  is_active: boolean;
}

interface InstitutionListResponse {
  total: number;
  institutions: Institution[];
}

interface SchoolPartnership {
  id: number;
  institution_id: number;
  partnership_name: string;
  start_date: string;
  end_date: string | null;
  partnership_status: PartnershipStatus;
  academic_year: string;
  description: string | null;
  is_active: boolean;
  created_by_id: number | null;
  created_at: string;
  updated_at: string;
}

interface CollegeEngagement {
  id: number;
  institution_id: number;
  engagement_name: string;
  engagement_type: EngagementType;
  start_date: string;
  end_date: string | null;
  engagement_status: EngagementStatus;
  academic_year: string | null;
  description: string | null;
  is_active: boolean;
  created_by_id: number | null;
  created_at: string;
  updated_at: string;
}

interface ListResponse<T> {
  total: number;
  skip: number;
  limit: number;
  partnerships?: T[];
  engagements?: T[];
}

type Tab = "SCHOOL" | "COLLEGE";

const ENGAGEMENT_TYPES: EngagementType[] = [
  "WORKSHOP",
  "SEMINAR",
  "INTERNSHIP",
  "INDUSTRIAL_VISIT",
  "PLACEMENT_DRIVE",
  "TRAINING",
  "OTHER",
];

// ============================================================
// HELPERS
// ============================================================

function formatDate(value: string | null) {
  if (!value) return "Not set";

  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function displayLabel(value: string) {
  return value
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

// ============================================================
// MAIN COMPONENT
// ============================================================

export default function Collaborations() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();

  const userRole = (user?.role || "").trim().toUpperCase().replace(/[\s-]+/g, "_");

  // Collaboration management is restricted to Admin, Management and Trainer Coordinator.
  const canWrite = ["ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"].includes(userRole);

  // ----------------------------------------------------------
  // STATE
  // ----------------------------------------------------------

  const [activeTab, setActiveTab] = useState<Tab>("SCHOOL");

  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [partnerships, setPartnerships] = useState<SchoolPartnership[]>([]);
  const [engagements, setEngagements] = useState<CollegeEngagement[]>([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [academicYearFilter, setAcademicYearFilter] = useState("ALL");

  const [showForm, setShowForm] = useState(false);
  const [partnershipDetails, setPartnershipDetails] =
    useState<SchoolPartnership | null>(null);
  const [engagementDetails, setEngagementDetails] =
    useState<CollegeEngagement | null>(null);
  const handledSearchTarget = useRef<string | null>(null);

  const [editingPartnership, setEditingPartnership] =
    useState<SchoolPartnership | null>(null);

  const [editingEngagement, setEditingEngagement] =
    useState<CollegeEngagement | null>(null);

  const [actionLoadingId, setActionLoadingId] = useState<number | null>(null);

  // ----------------------------------------------------------
  // FORM STATE
  // ----------------------------------------------------------

  const emptyForm = {
    institution_id: "",
    name: "",
    type: "WORKSHOP" as EngagementType,
    start_date: "",
    end_date: "",
    academic_year: "",
    description: "",
  };

  const [form, setForm] = useState(emptyForm);

  // ----------------------------------------------------------
  // FETCH DATA
  // ----------------------------------------------------------

  const fetchData = useCallback(async () => {
    try {
      const [
        institutionResponse,
        partnershipResponse,
        engagementResponse,
      ] = await Promise.all([
        api.get<InstitutionListResponse>("/institutions/", {
          params: { skip: 0, limit: 500 },
        }),

        api.get<ListResponse<SchoolPartnership>>(
          "/collaborations/school-partnerships",
          { params: { skip: 0, limit: 500 } }
        ),

        api.get<ListResponse<CollegeEngagement>>(
          "/collaborations/college-engagements",
          { params: { skip: 0, limit: 500 } }
        ),
      ]);

      setError("");
      setInstitutions(institutionResponse.data.institutions ?? []);
      setPartnerships(partnershipResponse.data.partnerships ?? []);
      setEngagements(engagementResponse.data.engagements ?? []);
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to load collaboration records.")
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void Promise.resolve().then(fetchData);
  }, [fetchData]);

  useEffect(() => {
    const kind = searchParams.get("kind");
    const recordId = searchParams.get("recordId");
    const targetKey = kind && recordId ? `${kind}:${recordId}` : null;
    if (!targetKey) {
      handledSearchTarget.current = null;
      return;
    }
    if (handledSearchTarget.current === targetKey) return;

    handledSearchTarget.current = targetKey;
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("kind");
    nextParams.delete("recordId");

    if (kind === "school") {
      void api
        .get<SchoolPartnership>(
          `/collaborations/school-partnerships/${Number(recordId)}`,
        )
        .then((response) => {
          setActiveTab("SCHOOL");
          setPartnershipDetails(response.data);
        })
        .catch((requestError: unknown) =>
          setError(getApiErrorMessage(requestError, "Unable to load partnership details.")),
        )
        .finally(() => setSearchParams(nextParams, { replace: true }));
    } else if (kind === "college") {
      void api
        .get<CollegeEngagement>(
          `/collaborations/college-engagements/${Number(recordId)}`,
        )
        .then((response) => {
          setActiveTab("COLLEGE");
          setEngagementDetails(response.data);
        })
        .catch((requestError: unknown) =>
          setError(getApiErrorMessage(requestError, "Unable to load engagement details.")),
        )
        .finally(() => setSearchParams(nextParams, { replace: true }));
    } else {
      handledSearchTarget.current = null;
      setSearchParams(nextParams, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  // ----------------------------------------------------------
  // FILTERED RECORDS
  // ----------------------------------------------------------

  const schoolRecords = useMemo(() => {
    return partnerships.filter((item) => {
      const institution = institutions.find(
        (record) => record.id === item.institution_id
      );

      const query = search.trim().toLowerCase();

      const matchesSearch =
        !query ||
        item.partnership_name.toLowerCase().includes(query) ||
        institution?.name.toLowerCase().includes(query) ||
        item.academic_year.toLowerCase().includes(query);

      const matchesStatus =
        statusFilter === "ALL" ||
        item.partnership_status === statusFilter;

      const matchesAcademicYear =
        academicYearFilter === "ALL" ||
        item.academic_year === academicYearFilter;

      return matchesSearch && matchesStatus && matchesAcademicYear;
    });
  }, [partnerships, institutions, search, statusFilter, academicYearFilter]);

  const collegeRecords = useMemo(() => {
    return engagements.filter((item) => {
      const institution = institutions.find(
        (record) => record.id === item.institution_id
      );

      const query = search.trim().toLowerCase();

      const matchesSearch =
        !query ||
        item.engagement_name.toLowerCase().includes(query) ||
        institution?.name.toLowerCase().includes(query) ||
        item.academic_year?.toLowerCase().includes(query) ||
        item.engagement_type.toLowerCase().includes(query);

      const matchesStatus =
        statusFilter === "ALL" ||
        item.engagement_status === statusFilter;

      const matchesAcademicYear =
        academicYearFilter === "ALL" ||
        item.academic_year === academicYearFilter;

      return matchesSearch && matchesStatus && matchesAcademicYear;
    });
  }, [engagements, institutions, search, statusFilter, academicYearFilter]);

  const academicYears = useMemo(
    () =>
      Array.from(
        new Set(
          [
            ...partnerships.map((item) => item.academic_year),
            ...engagements.map((item) => item.academic_year),
          ].filter((year): year is string => Boolean(year)),
        ),
      ).sort((left, right) => right.localeCompare(left)),
    [partnerships, engagements],
  );

  // ----------------------------------------------------------
  // STATISTICS
  // ----------------------------------------------------------

  const activePartnerships = partnerships.filter(
    (item) => item.is_active
  ).length;


  const completedRecords =
    partnerships.filter(
      (item) => item.partnership_status === "COMPLETED"
    ).length +
    engagements.filter(
      (item) => item.engagement_status === "COMPLETED"
    ).length;

  // ----------------------------------------------------------
  // FORM HELPERS
  // ----------------------------------------------------------

  const openCreateForm = () => {
    setEditingPartnership(null);
    setEditingEngagement(null);
    setForm(emptyForm);
    setError("");
    setSuccess("");
    setShowForm(true);
  };

  const openPartnershipEdit = (item: SchoolPartnership) => {
    setEditingPartnership(item);
    setEditingEngagement(null);

    setForm({
      institution_id: String(item.institution_id),
      name: item.partnership_name,
      type: "WORKSHOP",
      start_date: item.start_date,
      end_date: item.end_date ?? "",
      academic_year: item.academic_year,
      description: item.description ?? "",
    });

    setError("");
    setSuccess("");
    setShowForm(true);
  };

  const openEngagementEdit = (item: CollegeEngagement) => {
    setEditingEngagement(item);
    setEditingPartnership(null);

    setForm({
      institution_id: String(item.institution_id),
      name: item.engagement_name,
      type: item.engagement_type,
      start_date: item.start_date,
      end_date: item.end_date ?? "",
      academic_year: item.academic_year ?? "",
      description: item.description ?? "",
    });

    setError("");
    setSuccess("");
    setShowForm(true);
  };

  const closeForm = () => {
    if (saving) return;

    setShowForm(false);
    setEditingPartnership(null);
    setEditingEngagement(null);
    setForm(emptyForm);
  };

  // ----------------------------------------------------------
  // CREATE / UPDATE
  // ----------------------------------------------------------

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!canWrite) return;

    setError("");
    setSuccess("");

    if (!form.institution_id || !form.name.trim() || !form.start_date) {
      setError("Please complete all required fields.");
      return;
    }

    if (
      form.end_date &&
      form.end_date < form.start_date
    ) {
      setError("End date cannot be earlier than start date.");
      return;
    }

    if (
      activeTab === "SCHOOL" &&
      !form.academic_year.trim()
    ) {
      setError("Academic year is required for school partnerships.");
      return;
    }

    const institutionId = Number(form.institution_id);

    const payload =
      activeTab === "SCHOOL"
        ? {
            institution_id: institutionId,
            partnership_name: form.name.trim(),
            start_date: form.start_date,
            end_date: form.end_date || null,
            academic_year: form.academic_year.trim(),
            description: form.description.trim() || null,
          }
        : {
            institution_id: institutionId,
            engagement_name: form.name.trim(),
            engagement_type: form.type,
            start_date: form.start_date,
            end_date: form.end_date || null,
            academic_year: form.academic_year.trim() || null,
            description: form.description.trim() || null,
          };

    setSaving(true);

    try {
      if (activeTab === "SCHOOL") {
        if (editingPartnership) {
          await api.put(
            `/collaborations/school-partnerships/${editingPartnership.id}`,
            payload
          );
        } else {
          await api.post(
            "/collaborations/school-partnerships",
            payload
          );
        }
      } else {
        if (editingEngagement) {
          await api.put(
            `/collaborations/college-engagements/${editingEngagement.id}`,
            payload
          );
        } else {
          await api.post(
            "/collaborations/college-engagements",
            payload
          );
        }
      }

      setSuccess(
        activeTab === "SCHOOL"
          ? "School partnership saved successfully."
          : "College engagement saved successfully."
      );

      setShowForm(false);
      setEditingPartnership(null);
      setEditingEngagement(null);
      setForm(emptyForm);

      await fetchData();
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to save this collaboration.")
      );
    } finally {
      setSaving(false);
    }
  };

  // ----------------------------------------------------------
  // STATUS UPDATE
  // ----------------------------------------------------------

  const updateSchoolStatus = async (
    item: SchoolPartnership,
    status: PartnershipStatus
  ) => {
    if (!canWrite) return;
    setError("");
    setSuccess("");
    setActionLoadingId(item.id);

    try {
      await api.patch(
        `/collaborations/school-partnerships/${item.id}/status`,
        { partnership_status: status }
      );

      setSuccess("Partnership status updated.");
      await fetchData();
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to update partnership status.")
      );
    } finally {
      setActionLoadingId(null);
    }
  };

  const updateCollegeStatus = async (
    item: CollegeEngagement,
    status: EngagementStatus
  ) => {
    if (!canWrite) return;
    setError("");
    setSuccess("");
    setActionLoadingId(item.id);

    try {
      await api.patch(
        `/collaborations/college-engagements/${item.id}/status`,
        { engagement_status: status }
      );

      setSuccess("Engagement status updated.");
      await fetchData();
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to update engagement status.")
      );
    } finally {
      setActionLoadingId(null);
    }
  };

  // ----------------------------------------------------------
  // ACTIVE STATUS
  // ----------------------------------------------------------

  const toggleSchoolActive = async (item: SchoolPartnership) => {
    if (!canWrite) return;
    setError("");
    setSuccess("");
    setActionLoadingId(item.id);

    try {
      await api.patch(
        `/collaborations/school-partnerships/${item.id}/active-status`,
        { is_active: !item.is_active }
      );

      setSuccess("Partnership record status updated.");
      await fetchData();
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to update partnership record.")
      );
    } finally {
      setActionLoadingId(null);
    }
  };

  const toggleCollegeActive = async (item: CollegeEngagement) => {
    if (!canWrite) return;
    setError("");
    setSuccess("");
    setActionLoadingId(item.id);

    try {
      await api.patch(
        `/collaborations/college-engagements/${item.id}/active-status`,
        { is_active: !item.is_active }
      );

      setSuccess("Engagement record status updated.");
      await fetchData();
    } catch (err: unknown) {
      setError(
        getApiErrorMessage(err, "Unable to update engagement record.")
      );
    } finally {
      setActionLoadingId(null);
    }
  };

  // ----------------------------------------------------------
  // STATUS BADGE
  // ----------------------------------------------------------

  const StatusBadge = ({ status }: { status: string }) => {
    const styles: Record<string, string> = {
      ACTIVE: "bg-emerald-50 text-emerald-700",
      PAUSED: "bg-amber-50 text-amber-700",
      COMPLETED: "bg-blue-50 text-blue-700",
      TERMINATED: "bg-red-50 text-red-700",
      PLANNED: "bg-slate-100 text-slate-700",
      CANCELLED: "bg-red-50 text-red-700",
    };

    return (
      <span
        className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${
          styles[status] ?? "bg-slate-100 text-slate-700"
        }`}
      >
        {displayLabel(status)}
      </span>
    );
  };

  // ----------------------------------------------------------
  // RENDER
  // ----------------------------------------------------------

  const currentInstitutions = institutions.filter(
    (item) =>
      item.is_active &&
      item.institution_type === activeTab
  );

  return (
    <div className="space-y-6">

      {/* PAGE HEADER */}

      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm font-medium text-blue-600">
            Institutional relationships
          </p>

          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            Collaborations
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Manage school partnerships and college engagements.
          </p>
        </div>

        {canWrite && (
          <button
            onClick={openCreateForm}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          >
            <Plus size={17} />
            Create {activeTab === "SCHOOL" ? "Partnership" : "Engagement"}
          </button>
        )}
      </section>

      {/* NOTIFICATIONS */}

      {error && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertCircle size={18} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">
          <CheckCircle2 size={18} className="mt-0.5 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* STATISTICS */}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">

        {[
          {
            label: "School Partnerships",
            value: partnerships.length,
            icon: School,
          },
          {
            label: "Active Partnerships",
            value: activePartnerships,
            icon: Handshake,
          },
          {
            label: "College Engagements",
            value: engagements.length,
            icon: GraduationCap,
          },
          {
            label: "Completed Records",
            value: completedRecords,
            icon: CheckCircle2,
          },
        ].map((card) => {
          const Icon = card.icon;

          return (
            <div
              key={card.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm text-slate-500">
                  {card.label}
                </p>

                <div className="rounded-lg bg-blue-50 p-2 text-blue-700">
                  <Icon size={19} />
                </div>
              </div>

              <p className="mt-3 text-3xl font-bold text-slate-900">
                {card.value}
              </p>
            </div>
          );
        })}

      </section>

      {/* TABS */}

      <section className="flex gap-2 border-b border-slate-200">
        <button
          onClick={() => {
            setActiveTab("SCHOOL");
            setStatusFilter("ALL");
            setSearch("");
            setError("");
            setSuccess("");
          }}
          className={`inline-flex items-center gap-2 border-b-2 px-4 py-3 text-sm font-semibold ${
            activeTab === "SCHOOL"
              ? "border-blue-600 text-blue-700"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          <School size={17} />
          School Partnerships
        </button>

        <button
          onClick={() => {
            setActiveTab("COLLEGE");
            setStatusFilter("ALL");
            setSearch("");
            setError("");
            setSuccess("");
          }}
          className={`inline-flex items-center gap-2 border-b-2 px-4 py-3 text-sm font-semibold ${
            activeTab === "COLLEGE"
              ? "border-blue-600 text-blue-700"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          <GraduationCap size={17} />
          College Engagements
        </button>
      </section>

      {/* FILTERS */}

      <section className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 md:grid-cols-4">

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">
            Search
          </label>

          <div className="relative">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, institution or year"
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">
            Status
          </label>

          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
          >
            <option value="ALL">All statuses</option>

            {(activeTab === "SCHOOL"
              ? ["ACTIVE", "PAUSED", "COMPLETED", "TERMINATED"]
              : ["PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"]
            ).map((status) => (
              <option key={status} value={status}>
                {displayLabel(status)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">
            Academic year
          </label>

          <select
            value={academicYearFilter}
            onChange={(event) => setAcademicYearFilter(event.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
          >
            <option value="ALL">All academic years</option>
            {academicYears.map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-end">
          <button
            onClick={() => {
              setLoading(true);
              void fetchData();
            }}
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw
              size={16}
              className={loading ? "animate-spin" : ""}
            />
            Refresh
          </button>
        </div>

      </section>

      {/* DIRECTORY */}

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">

        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h2 className="font-semibold text-slate-900">
            {activeTab === "SCHOOL"
              ? "School Partnership Directory"
              : "College Engagement Directory"}
          </h2>

          <span className="text-xs text-slate-500">
            {activeTab === "SCHOOL"
              ? `${schoolRecords.length} shown`
              : `${collegeRecords.length} shown`}
          </span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 p-12 text-sm text-slate-500">
            <RefreshCw size={18} className="animate-spin" />
            Loading collaboration records...
          </div>
        ) : activeTab === "SCHOOL" ? (
          schoolRecords.length === 0 ? (
            <div className="p-12 text-center">
              <School className="mx-auto text-slate-300" size={35} />

              <p className="mt-3 font-medium text-slate-700">
                No school partnerships found
              </p>

              <p className="mt-1 text-sm text-slate-500">
                Create a partnership to get started.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[850px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-3">Partnership</th>
                    <th className="px-5 py-3">School</th>
                    <th className="px-5 py-3">Academic Year</th>
                    <th className="px-5 py-3">Dates</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Record</th>
                    <th className="px-5 py-3">Actions</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-100">
                  {schoolRecords.map((item) => {
                    const institution = institutions.find(
                      (record) => record.id === item.institution_id
                    );

                    const editable = ![
                      "COMPLETED",
                      "TERMINATED",
                    ].includes(item.partnership_status);

                    return (
                      <tr key={item.id} className="hover:bg-slate-50">
                        <td className="px-5 py-4">
                          <p className="font-semibold text-slate-900">
                            {item.partnership_name}
                          </p>
                          <p className="text-xs text-slate-500">
                            #{item.id}
                          </p>
                        </td>

                        <td className="px-5 py-4">
                          <p className="font-medium text-slate-700">
                            {institution?.name ?? `Institution #${item.institution_id}`}
                          </p>
                          <p className="text-xs text-slate-500">
                            {institution?.city ?? "—"}
                          </p>
                        </td>

                        <td className="px-5 py-4">
                          {item.academic_year}
                        </td>

                        <td className="px-5 py-4 text-xs text-slate-600">
                          <div>{formatDate(item.start_date)}</div>
                          <div>to {formatDate(item.end_date)}</div>
                        </td>

                        <td className="px-5 py-4">
                          <StatusBadge status={item.partnership_status} />
                        </td>

                        <td className="px-5 py-4">
                          <span className={`text-xs font-semibold ${
                            item.is_active
                              ? "text-emerald-700"
                              : "text-slate-400"
                          }`}>
                            {item.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>

                        <td className="px-5 py-4">
                          <div className="flex items-center gap-3">
                            {canWrite && editable && (
                              <button
                                onClick={() => openPartnershipEdit(item)}
                                className="text-sm font-semibold text-blue-600 hover:text-blue-800"
                              >
                                Edit
                              </button>
                            )}

                            {canWrite && ![
                              "COMPLETED",
                              "TERMINATED",
                            ].includes(item.partnership_status) && (
                              <select
                                value=""
                                disabled={actionLoadingId === item.id}
                                onChange={(event) => {
                                  if (event.target.value) {
                                    void updateSchoolStatus(
                                      item,
                                      event.target.value as PartnershipStatus
                                    );
                                  }
                                }}
                                className="max-w-36 rounded-md border border-slate-300 px-2 py-1.5 text-xs"
                              >
                                <option value="">Update status</option>
                                {(
                                  item.partnership_status === "ACTIVE"
                                    ? ["PAUSED", "COMPLETED", "TERMINATED"]
                                    : ["ACTIVE", "COMPLETED", "TERMINATED"]
                                ).map((status) => (
                                  <option key={status} value={status}>
                                    {displayLabel(status)}
                                  </option>
                                ))}
                              </select>
                            )}

                            {canWrite && item.partnership_status === "PAUSED" && (
                              <button
                                onClick={() => void toggleSchoolActive(item)}
                                disabled={actionLoadingId === item.id}
                                className="text-xs font-semibold text-slate-600 hover:text-blue-700"
                              >
                                {item.is_active ? "Deactivate" : "Reactivate"}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        ) : collegeRecords.length === 0 ? (
          <div className="p-12 text-center">
            <GraduationCap className="mx-auto text-slate-300" size={35} />

            <p className="mt-3 font-medium text-slate-700">
              No college engagements found
            </p>

            <p className="mt-1 text-sm text-slate-500">
              Create an engagement to get started.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3">Engagement</th>
                  <th className="px-5 py-3">College</th>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Academic Year</th>
                  <th className="px-5 py-3">Dates</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Record</th>
                  <th className="px-5 py-3">Actions</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {collegeRecords.map((item) => {
                  const institution = institutions.find(
                    (record) => record.id === item.institution_id
                  );

                  const editable = ![
                    "COMPLETED",
                    "CANCELLED",
                  ].includes(item.engagement_status);

                  return (
                    <tr key={item.id} className="hover:bg-slate-50">
                      <td className="px-5 py-4">
                        <p className="font-semibold text-slate-900">
                          {item.engagement_name}
                        </p>
                        <p className="text-xs text-slate-500">
                          #{item.id}
                        </p>
                      </td>

                      <td className="px-5 py-4">
                        <p className="font-medium text-slate-700">
                          {institution?.name ?? `Institution #${item.institution_id}`}
                        </p>
                        <p className="text-xs text-slate-500">
                          {institution?.city ?? "—"}
                        </p>
                      </td>

                      <td className="px-5 py-4">
                        {displayLabel(item.engagement_type)}
                      </td>

                      <td className="px-5 py-4">
                        {item.academic_year ?? "—"}
                      </td>

                      <td className="px-5 py-4 text-xs text-slate-600">
                        <div>{formatDate(item.start_date)}</div>
                        <div>to {formatDate(item.end_date)}</div>
                      </td>

                      <td className="px-5 py-4">
                        <StatusBadge status={item.engagement_status} />
                      </td>

                      <td className="px-5 py-4">
                        <span className={`text-xs font-semibold ${
                          item.is_active
                            ? "text-emerald-700"
                            : "text-slate-400"
                        }`}>
                          {item.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>

                      <td className="px-5 py-4">
                        <div className="flex items-center gap-3">
                          {canWrite && editable && (
                            <button
                              onClick={() => openEngagementEdit(item)}
                              className="text-sm font-semibold text-blue-600 hover:text-blue-800"
                            >
                              Edit
                            </button>
                          )}

                          {canWrite && editable && (
                            <select
                              value=""
                              disabled={actionLoadingId === item.id}
                              onChange={(event) => {
                                if (event.target.value) {
                                  void updateCollegeStatus(
                                    item,
                                    event.target.value as EngagementStatus
                                  );
                                }
                              }}
                              className="max-w-36 rounded-md border border-slate-300 px-2 py-1.5 text-xs"
                            >
                              <option value="">Update status</option>

                              {(
                                item.engagement_status === "PLANNED"
                                  ? ["ACTIVE", "CANCELLED"]
                                  : ["COMPLETED", "CANCELLED"]
                              ).map((status) => (
                                <option key={status} value={status}>
                                  {displayLabel(status)}
                                </option>
                              ))}
                            </select>
                          )}

                          {canWrite && item.engagement_status === "PLANNED" && (
                            <button
                              onClick={() => void toggleCollegeActive(item)}
                              disabled={actionLoadingId === item.id}
                              className="text-xs font-semibold text-slate-600 hover:text-blue-700"
                            >
                              {item.is_active ? "Deactivate" : "Reactivate"}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

      </section>

      {/* CREATE / EDIT MODAL */}

      {showForm && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center overflow-y-auto bg-slate-950/50 p-4">
          <div className="my-8 w-full max-w-2xl rounded-xl bg-white shadow-xl">

            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  {editingPartnership || editingEngagement ? "Edit" : "Create"}{" "}
                  {activeTab === "SCHOOL" ? "School Partnership" : "College Engagement"}
                </h2>

                <p className="mt-1 text-xs text-slate-500">
                  Enter the collaboration details below.
                </p>
              </div>

              <button
                onClick={closeForm}
                disabled={saving}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5 p-6">

              {/* INSTITUTION */}

              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">
                  {activeTab === "SCHOOL" ? "School" : "College"} *
                </label>

                <select
                  value={form.institution_id}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      institution_id: event.target.value,
                    }))
                  }
                  required
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                >
                  <option value="">Select institution</option>

                  {currentInstitutions.map((institution) => (
                    <option key={institution.id} value={institution.id}>
                      {institution.name}
                      {institution.city ? ` — ${institution.city}` : ""}
                    </option>
                  ))}
                </select>

                {currentInstitutions.length === 0 && (
                  <p className="mt-1 text-xs text-amber-700">
                    No active {activeTab === "SCHOOL" ? "schools" : "colleges"} found.
                    Add an active institution first.
                  </p>
                )}
              </div>

              {/* NAME */}

              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">
                  {activeTab === "SCHOOL" ? "Partnership Name" : "Engagement Name"} *
                </label>

                <input
                  value={form.name}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      name: event.target.value,
                    }))
                  }
                  required
                  minLength={2}
                  maxLength={200}
                  placeholder="Enter name"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                />
              </div>

              {/* COLLEGE TYPE */}

              {activeTab === "COLLEGE" && (
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">
                    Engagement Type *
                  </label>

                  <select
                    value={form.type}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        type: event.target.value as EngagementType,
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                  >
                    {ENGAGEMENT_TYPES.map((type) => (
                      <option key={type} value={type}>
                        {displayLabel(type)}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {(partnershipDetails || engagementDetails) && (() => {
                const isSchool = Boolean(partnershipDetails);
                const record = partnershipDetails ?? engagementDetails;
                if (!record) return null;
                const institution = institutions.find(
                  (item) => item.id === record.institution_id,
                );
                const name = isSchool
                  ? partnershipDetails?.partnership_name
                  : engagementDetails?.engagement_name;
                const status = isSchool
                  ? partnershipDetails?.partnership_status
                  : engagementDetails?.engagement_status;
                return (
                  <div
                    className="fixed inset-0 z-[110] flex items-center justify-center bg-slate-950/50 p-4"
                    onMouseDown={(event) => {
                      if (event.target === event.currentTarget) {
                        setPartnershipDetails(null);
                        setEngagementDetails(null);
                      }
                    }}
                  >
                    <section
                      role="dialog"
                      aria-modal="true"
                      aria-labelledby="collaboration-details-title"
                      className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wide text-blue-600">
                            {isSchool ? "School partnership" : "College engagement"}
                          </p>
                          <h2
                            id="collaboration-details-title"
                            className="mt-1 text-xl font-bold text-slate-900"
                          >
                            {name}
                          </h2>
                        </div>
                        <button
                          type="button"
                          onClick={() => {
                            setPartnershipDetails(null);
                            setEngagementDetails(null);
                          }}
                          aria-label="Close collaboration details"
                          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
                        >
                          <X size={20} />
                        </button>
                      </div>
                      <dl className="mt-6 grid gap-4 sm:grid-cols-2">
                        {[
                          ["Institution", institution?.name ?? `Institution #${record.institution_id}`],
                          ["City", institution?.city],
                          ["Academic year", isSchool ? partnershipDetails?.academic_year : engagementDetails?.academic_year],
                          ["Type", isSchool ? "School partnership" : engagementDetails?.engagement_type],
                          ["Status", status ? displayLabel(status) : null],
                          ["Start date", formatDate(record.start_date)],
                          ["End date", formatDate(record.end_date)],
                          ["Record", record.is_active ? "Active" : "Inactive"],
                          ["Description", record.description],
                          ["Created", new Date(record.created_at).toLocaleString()],
                          ["Last updated", new Date(record.updated_at).toLocaleString()],
                        ].map(([labelText, value]) => (
                          <div key={labelText} className="rounded-lg bg-slate-50 p-3">
                            <dt className="text-xs font-semibold text-slate-500">{labelText}</dt>
                            <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-800">
                              {value || "—"}
                            </dd>
                          </div>
                        ))}
                      </dl>
                      <RecordDocumentsPanel module={isSchool ? "SCHOOL_PARTNERSHIP" : "COLLEGE_ENGAGEMENT"} recordId={record.id} recordName={name ?? "collaboration"} />
                    </section>
                  </div>
                );
              })()}

              {/* DATES */}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">
                    Start Date *
                  </label>

                  <input
                    type="date"
                    value={form.start_date}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        start_date: event.target.value,
                      }))
                    }
                    required
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">
                    End Date
                  </label>

                  <input
                    type="date"
                    min={form.start_date || undefined}
                    value={form.end_date}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        end_date: event.target.value,
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                  />
                </div>
              </div>

              {/* ACADEMIC YEAR */}

              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">
                  Academic Year {activeTab === "SCHOOL" ? "*" : ""}
                </label>

                <input
                  value={form.academic_year}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      academic_year: event.target.value,
                    }))
                  }
                  required={activeTab === "SCHOOL"}
                  minLength={4}
                  maxLength={20}
                  placeholder="Example: 2026-2027"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                />
              </div>

              {/* DESCRIPTION */}

              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">
                  Description
                </label>

                <textarea
                  value={form.description}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      description: event.target.value,
                    }))
                  }
                  maxLength={10000}
                  rows={4}
                  placeholder="Add collaboration details..."
                  className="w-full resize-y rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500"
                />
              </div>

              {/* FORM ACTIONS */}

              <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
                <button
                  type="button"
                  onClick={closeForm}
                  disabled={saving}
                  className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  disabled={saving || currentInstitutions.length === 0}
                  className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {saving ? "Saving..." : "Save Collaboration"}
                </button>
              </div>

            </form>
          </div>
        </div>
      )}

    </div>
  );
}