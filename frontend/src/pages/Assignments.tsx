import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import {
  CalendarDays,
  ClipboardList,
  Plus,
  RefreshCw,
  Search,
  X,
} from "lucide-react";

import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";
import { useAuth } from "../context/AuthContext";
import { useSearchParams } from "react-router-dom";

type AssignmentStatus = "ASSIGNED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED";
type ConfirmationStatus = "PENDING" | "ACCEPTED" | "REJECTED";
type ProgramStatus = "DRAFT" | "ACTIVE" | "COMPLETED" | "CANCELLED";
type BatchStatus = "PLANNED" | "ACTIVE" | "COMPLETED" | "CANCELLED";
type SessionStatus = "SCHEDULED" | "ONGOING" | "COMPLETED" | "CANCELLED";

interface Assignment {
  id: number;
  trainer_id: number;
  training_program_id: number;
  batch_id: number | null;
  training_session_id: number | null;
  assignment_title: string;
  start_date: string;
  end_date: string | null;
  assignment_status: AssignmentStatus;
  confirmation_status: ConfirmationStatus;
  confirmation_responded_at: string | null;
  confirmation_remarks: string | null;
  remarks: string | null;
  created_by_id: number | null;
  created_at: string;
  updated_at: string;
}

interface AssignmentListResponse {
  total: number;
  assignments: Assignment[];
}

interface Trainer {
  id: number;
  full_name: string;
  is_active: boolean;
}

interface Program {
  id: number;
  program_name: string;
  program_code: string;
  program_status: ProgramStatus;
  is_active: boolean;
}

interface Batch {
  id: number;
  training_program_id: number;
  batch_name: string;
  batch_code: string;
  batch_status: BatchStatus;
}

interface TrainingSession {
  id: number;
  batch_id: number;
  session_title: string;
  session_date: string;
  start_time: string;
  end_time: string;
  session_status: SessionStatus;
}

interface ReferenceData {
  trainers: Trainer[];
  programs: Program[];
  batches: Batch[];
  sessions: TrainingSession[];
}

interface AssignmentForm {
  trainer_id: string;
  training_program_id: string;
  batch_id: string;
  training_session_id: string;
  assignment_title: string;
  start_date: string;
  end_date: string;
  remarks: string;
}

interface TrainerListResponse { trainers: Trainer[]; }
interface ProgramListResponse { programs: Program[]; }
interface BatchListResponse { batches: Batch[]; }
interface SessionListResponse { sessions: TrainingSession[]; }

const EMPTY_FORM: AssignmentForm = {
  trainer_id: "",
  training_program_id: "",
  batch_id: "",
  training_session_id: "",
  assignment_title: "",
  start_date: "",
  end_date: "",
  remarks: "",
};

const STATUSES: AssignmentStatus[] = [
  "ASSIGNED",
  "IN_PROGRESS",
  "COMPLETED",
  "CANCELLED",
];

const STATUS_STYLES: Record<AssignmentStatus, string> = {
  ASSIGNED: "bg-sky-50 text-sky-700",
  IN_PROGRESS: "bg-amber-50 text-amber-700",
  COMPLETED: "bg-emerald-50 text-emerald-700",
  CANCELLED: "bg-slate-100 text-slate-600",
};

const INPUT_CLASS =
  "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100";

function titleCase(value: string) {
  return value
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function dateLabel(value: string | null) {
  if (!value) return "Not set";
  const parsed = new Date(`${value.slice(0, 10)}T00:00:00`);
  return Number.isNaN(parsed.getTime())
    ? value
    : parsed.toLocaleDateString(undefined, {
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
}

function nextStatuses(status: AssignmentStatus): AssignmentStatus[] {
  if (status === "ASSIGNED") {
    return ["IN_PROGRESS", "COMPLETED", "CANCELLED"];
  }
  if (status === "IN_PROGRESS") {
    return ["COMPLETED", "CANCELLED"];
  }
  return [];
}

function StatusBadge({ status }: { status: AssignmentStatus }) {
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${STATUS_STYLES[status]}`}
    >
      {titleCase(status)}
    </span>
  );
}

function AssignmentModal({
  title,
  children,
  onClose,
}: {
  title: string;
  children: React.ReactNode;
  onClose: () => void;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-3 sm:p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:p-6"
      >
        <div className="mb-5 flex items-center justify-between border-b border-slate-100 pb-4">
          <h2 className="text-lg font-bold text-slate-900">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X size={19} />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}

export default function Assignments() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const handledAssignmentTarget = useRef<string | null>(null);
  const role = user?.role?.trim().toUpperCase().replace(/[\s-]+/g, "_") ?? "";
  const canWrite = ["ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"].includes(role);
  const isTrainer = role === "TRAINER";

  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [total, setTotal] = useState(0);
  const [references, setReferences] = useState<ReferenceData>({
    trainers: [],
    programs: [],
    batches: [],
    sessions: [],
  });
  const [loading, setLoading] = useState(true);
  const [referencesLoading, setReferencesLoading] = useState(true);
  const [error, setError] = useState("");
  const [referencesError, setReferencesError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [trainerFilter, setTrainerFilter] = useState("");
  const [programFilter, setProgramFilter] = useState("");
  const [page, setPage] = useState(0);
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<Assignment | null>(null);
  const [detail, setDetail] = useState<Assignment | null>(null);
  const [form, setForm] = useState<AssignmentForm>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [actionId, setActionId] = useState<number | null>(null);
  const [notice, setNotice] = useState("");

  const loadReferences = useCallback(async (): Promise<ReferenceData> => {
    const trainerRequest: Promise<{ data: TrainerListResponse }> = isTrainer
      ? Promise.resolve({ data: { trainers: [] as Trainer[] } })
      : api.get<TrainerListResponse>("/trainers/", {
          params: { skip: 0, limit: 100 },
        }).then((response) => ({ data: response.data }));

    const [trainerResponse, programResponse, batchResponse, sessionResponse] =
      await Promise.all([
        trainerRequest,
        api.get<ProgramListResponse>("/training/programs", {
          params: { skip: 0, limit: 500 },
        }),
        api.get<BatchListResponse>("/training/batches", {
          params: { skip: 0, limit: 500 },
        }),
        api.get<SessionListResponse>("/training/sessions", {
          params: { skip: 0, limit: 500 },
        }),
      ]);

    return {
      trainers: trainerResponse.data.trainers,
      programs: programResponse.data.programs,
      batches: batchResponse.data.batches,
      sessions: sessionResponse.data.sessions,
    };
  }, [isTrainer]);

  const loadAssignments = useCallback(async (): Promise<AssignmentListResponse> => {
    const response = await api.get<AssignmentListResponse>(
      "/training/assignments",
      {
        params: {
          skip: page * 50,
          limit: 50,
          assignment_status: statusFilter || undefined,
          trainer_id: trainerFilter ? Number(trainerFilter) : undefined,
          training_program_id: programFilter
            ? Number(programFilter)
            : undefined,
        },
      },
    );
    return response.data;
  }, [page, programFilter, statusFilter, trainerFilter]);

  useEffect(() => {
    let active = true;
    loadReferences()
      .then((data) => {
        if (!active) return;
        setReferences(data);
        setReferencesError("");
      })
      .catch((requestError: unknown) => {
        if (active) {
          setReferencesError(
            getApiErrorMessage(requestError, "Unable to load assignment options."),
          );
        }
      })
      .finally(() => {
        if (active) setReferencesLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadReferences]);

  useEffect(() => {
    let active = true;
    loadAssignments()
      .then((response) => {
        if (!active) return;
        setAssignments(response.assignments);
        setTotal(response.total);
        setError("");
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            getApiErrorMessage(requestError, "Unable to load assignments."),
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadAssignments]);

  useEffect(() => {
    const assignmentId = searchParams.get("assignmentId");
    if (!assignmentId) {
      handledAssignmentTarget.current = null;
      return;
    }

    const targetKey = `assignment:${assignmentId}`;
    if (handledAssignmentTarget.current === targetKey) return;
    const numericId = Number(assignmentId);
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("assignmentId");

    if (!Number.isSafeInteger(numericId) || numericId < 1) {
      handledAssignmentTarget.current = null;
      setSearchParams(nextParams, { replace: true });
      setError("The assignment link is invalid.");
      return;
    }

    handledAssignmentTarget.current = targetKey;
    let active = true;
    api.get<Assignment>(`/training/assignments/${numericId}`)
      .then((response) => {
        if (active) setDetail(response.data);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, "Unable to open this assignment."));
        }
      })
      .finally(() => {
        if (active) setSearchParams(nextParams, { replace: true });
      });

    return () => {
      active = false;
    };
  }, [searchParams, setSearchParams]);

  const trainerMap = useMemo(
    () => new Map(references.trainers.map((trainer) => [trainer.id, trainer])),
    [references.trainers],
  );
  const programMap = useMemo(
    () => new Map(references.programs.map((program) => [program.id, program])),
    [references.programs],
  );
  const batchMap = useMemo(
    () => new Map(references.batches.map((batch) => [batch.id, batch])),
    [references.batches],
  );
  const sessionMap = useMemo(
    () =>
      new Map(references.sessions.map((session) => [session.id, session])),
    [references.sessions],
  );

  const visibleAssignments = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return assignments;

    return assignments.filter((assignment) => {
      const trainer = trainerMap.get(assignment.trainer_id);
      const program = programMap.get(assignment.training_program_id);
      const batch = assignment.batch_id
        ? batchMap.get(assignment.batch_id)
        : undefined;
      const session = assignment.training_session_id
        ? sessionMap.get(assignment.training_session_id)
        : undefined;

      return [
        assignment.assignment_title,
        trainer?.full_name ?? "",
        program?.program_name ?? "",
        program?.program_code ?? "",
        batch?.batch_name ?? "",
        session?.session_title ?? "",
      ].some((value) => value.toLowerCase().includes(query));
    });
  }, [assignments, batchMap, programMap, search, sessionMap, trainerMap]);

  const activePrograms = references.programs.filter(
    (program) =>
      program.is_active &&
      !["COMPLETED", "CANCELLED"].includes(program.program_status),
  );
  const formProgramId = Number(form.training_program_id);
  const formBatchId = Number(form.batch_id);
  const availableBatches = references.batches.filter(
    (batch) =>
      batch.training_program_id === formProgramId &&
      !["COMPLETED", "CANCELLED"].includes(batch.batch_status),
  );
  const availableSessions = references.sessions.filter(
    (session) =>
      session.batch_id === formBatchId && session.session_status !== "CANCELLED",
  );

  const assignedCount = assignments.filter(
    (item) => item.assignment_status === "ASSIGNED",
  ).length;
  const inProgressCount = assignments.filter(
    (item) => item.assignment_status === "IN_PROGRESS",
  ).length;
  const completedCount = assignments.filter(
    (item) => item.assignment_status === "COMPLETED",
  ).length;

  async function refreshAssignments() {
    setLoading(true);
    try {
      const response = await loadAssignments();
      setAssignments(response.assignments);
      setTotal(response.total);
      setError("");
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, "Unable to load assignments."));
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setError("");
    setReferencesError("");
    setShowForm(true);
  }

  function openEdit(assignment: Assignment) {
    setEditing(assignment);
    setForm({
      trainer_id: String(assignment.trainer_id),
      training_program_id: String(assignment.training_program_id),
      batch_id: assignment.batch_id ? String(assignment.batch_id) : "",
      training_session_id: assignment.training_session_id
        ? String(assignment.training_session_id)
        : "",
      assignment_title: assignment.assignment_title,
      start_date: assignment.start_date.slice(0, 10),
      end_date: assignment.end_date?.slice(0, 10) ?? "",
      remarks: assignment.remarks ?? "",
    });
    setError("");
    setReferencesError("");
    setShowForm(true);
  }

  function closeForm() {
    if (saving) return;
    setShowForm(false);
    setEditing(null);
    setForm(EMPTY_FORM);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canWrite) return;

    if (
      !form.trainer_id ||
      !form.training_program_id ||
      form.assignment_title.trim().length < 2 ||
      !form.start_date
    ) {
      setError("Select a trainer and program, then complete the required fields.");
      return;
    }
    if (form.end_date && form.end_date < form.start_date) {
      setError("End date cannot be earlier than start date.");
      return;
    }

    const payload = {
      trainer_id: Number(form.trainer_id),
      training_program_id: Number(form.training_program_id),
      batch_id: form.batch_id ? Number(form.batch_id) : null,
      training_session_id: form.training_session_id
        ? Number(form.training_session_id)
        : null,
      assignment_title: form.assignment_title.trim(),
      start_date: form.start_date,
      end_date: form.end_date || null,
      remarks: form.remarks.trim() || null,
    };

    setSaving(true);
    setError("");
    try {
      if (editing) {
        await api.put(`/training/assignments/${editing.id}`, payload);
        setNotice("Assignment updated.");
      } else {
        await api.post("/training/assignments", {
          ...payload,
          assignment_status: "ASSIGNED",
        });
        setNotice("Trainer assigned successfully.");
      }
      setShowForm(false);
      setEditing(null);
      setForm(EMPTY_FORM);
      await refreshAssignments();
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(requestError, "Unable to save this assignment."),
      );
    } finally {
      setSaving(false);
    }
  }

  async function respondToAssignment(
    assignment: Assignment,
    confirmationStatus: "ACCEPTED" | "REJECTED",
  ) {
    const actionLabel = confirmationStatus === "ACCEPTED" ? "accept" : "reject";
    if (!window.confirm(`Are you sure you want to ${actionLabel} this assignment?`)) return;
    setActionId(assignment.id);
    setError("");
    setNotice("");
    try {
      await api.patch(`/training/assignments/${assignment.id}/confirmation`, {
        confirmation_status: confirmationStatus,
      });
      setNotice(confirmationStatus === "ACCEPTED" ? "Assignment accepted successfully." : "Assignment rejected successfully.");
      await refreshAssignments();
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, "Unable to submit your assignment response."));
    } finally {
      setActionId(null);
    }
  }

  async function changeStatus(
    assignment: Assignment,
    assignmentStatus: AssignmentStatus,
  ) {
    setActionId(assignment.id);
    setError("");
    setNotice("");
    try {
      await api.patch(`/training/assignments/${assignment.id}/status`, {
        assignment_status: assignmentStatus,
      });
      setNotice(`Assignment marked ${titleCase(assignmentStatus).toLowerCase()}.`);
      await refreshAssignments();
    } catch (requestError: unknown) {
      setError(
        getApiErrorMessage(requestError, "Unable to update assignment status."),
      );
    } finally {
      setActionId(null);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm font-medium text-blue-600">Training operations</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
            Trainer Assignments
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Coordinate trainers, programs, batches, sessions and delivery dates.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => void refreshAssignments()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
            Refresh
          </button>
          {canWrite && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <Plus size={17} />
              New Assignment
            </button>
          )}
        </div>
      </header>

      {notice && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          {notice}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Assignments", total],
          ["Assigned", assignedCount],
          ["In progress", inProgressCount],
          ["Completed", completedCount],
        ].map(([label, value]) => (
          <div
            key={label}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <p className="text-sm text-slate-500">{label}</p>
            <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
          </div>
        ))}
      </div>

      <section className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-4">
        <label className="text-xs font-semibold text-slate-600">
          Search assignments
          <span className="relative mt-1 block">
            <Search
              size={16}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Title, trainer or program"
              className={`${INPUT_CLASS} pl-9`}
            />
          </span>
        </label>
        <label className="text-xs font-semibold text-slate-600">
          Assignment status
          <select
            value={statusFilter}
            onChange={(event) => {
              setLoading(true);
              setPage(0);
              setStatusFilter(event.target.value);
            }}
            className={INPUT_CLASS}
          >
            <option value="">All statuses</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {titleCase(status)}
              </option>
            ))}
          </select>
        </label>
        {!isTrainer && (
          <label className="text-xs font-semibold text-slate-600">
            Trainer
            <select
              value={trainerFilter}
              onChange={(event) => {
                setLoading(true);
                setPage(0);
                setTrainerFilter(event.target.value);
              }}
              className={INPUT_CLASS}
            >
              <option value="">All trainers</option>
              {references.trainers.map((trainer) => (
                <option key={trainer.id} value={trainer.id}>
                  {trainer.full_name}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="text-xs font-semibold text-slate-600">
          Training program
          <select
            value={programFilter}
            onChange={(event) => {
              setLoading(true);
              setPage(0);
              setProgramFilter(event.target.value);
            }}
            className={INPUT_CLASS}
          >
            <option value="">All programs</option>
            {references.programs.map((program) => (
              <option key={program.id} value={program.id}>
                {program.program_name} · {program.program_code}
              </option>
            ))}
          </select>
        </label>
      </section>

      {referencesError && canWrite && (
        <div
          role="alert"
          className="flex items-center justify-between rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
        >
          <span>{referencesError}</span>
          <button
            type="button"
            onClick={() => {
              setReferencesLoading(true);
              void loadReferences()
                .then((data) => {
                  setReferences(data);
                  setReferencesError("");
                })
                .catch((requestError: unknown) => {
                  setReferencesError(
                    getApiErrorMessage(
                      requestError,
                      "Unable to load assignment options.",
                    ),
                  );
                })
                .finally(() => setReferencesLoading(false));
            }}
            className="font-semibold underline"
          >
            Retry
          </button>
        </div>
      )}

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-2">
            <ClipboardList size={18} className="text-blue-600" />
            <h2 className="font-semibold text-slate-900">Assignment directory</h2>
          </div>
          <span className="text-xs text-slate-500">
            {visibleAssignments.length} shown · {total} total
          </span>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 p-12 text-sm text-slate-500">
            <RefreshCw size={17} className="animate-spin" />
            Loading assignments...
          </div>
        ) : visibleAssignments.length === 0 ? (
          <div className="p-12 text-center">
            <p className="font-medium text-slate-700">No assignments found</p>
            <p className="mt-1 text-sm text-slate-500">
              {canWrite
                ? "Create an assignment to link a trainer to a program."
                : "No assignments are available for this account."}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1050px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">Assignment</th>
                  {!isTrainer && <th className="px-5 py-3">Trainer</th>}
                  <th className="px-5 py-3">Program / Batch</th>
                  <th className="px-5 py-3">Schedule</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {visibleAssignments.map((assignment) => {
                  const program = programMap.get(
                    assignment.training_program_id,
                  );
                  const batch = assignment.batch_id
                    ? batchMap.get(assignment.batch_id)
                    : undefined;
                  const trainer = trainerMap.get(assignment.trainer_id);

                  return (
                    <tr key={assignment.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-4">
                        <button
                          type="button"
                          onClick={() => setDetail(assignment)}
                          className="text-left font-semibold text-blue-700 hover:underline"
                        >
                          {assignment.assignment_title}
                        </button>
                        <p className="mt-1 text-xs text-slate-500">
                          Assignment #{assignment.id}
                        </p>
                      </td>
                      {!isTrainer && (
                        <td className="px-5 py-4 text-slate-700">
                          {trainer?.full_name ?? `Trainer #${assignment.trainer_id}`}
                        </td>
                      )}
                      <td className="px-5 py-4">
                        <p className="font-medium text-slate-800">
                          {program?.program_name ??
                            `Program #${assignment.training_program_id}`}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          {batch?.batch_name ??
                            (assignment.batch_id
                              ? `Batch #${assignment.batch_id}`
                              : "No batch")}
                        </p>
                      </td>
                      <td className="px-5 py-4 text-slate-600">
                        <span className="inline-flex items-center gap-1">
                          <CalendarDays size={14} />
                          {dateLabel(assignment.start_date)}
                        </span>
                        <p className="mt-1 text-xs text-slate-500">
                          to {dateLabel(assignment.end_date)}
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <StatusBadge status={assignment.assignment_status} />
                        <p className="mt-1 text-xs text-slate-500">
                          Response: {titleCase(assignment.confirmation_status || "PENDING")}
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex flex-wrap justify-end gap-2">
                          {isTrainer && assignment.confirmation_status === "PENDING" && (
                            <>
                              <button
                                type="button"
                                disabled={actionId === assignment.id}
                                onClick={() => void respondToAssignment(assignment, "ACCEPTED")}
                                className="font-medium text-emerald-700 disabled:opacity-40"
                              >Accept</button>
                              <button
                                type="button"
                                disabled={actionId === assignment.id}
                                onClick={() => void respondToAssignment(assignment, "REJECTED")}
                                className="font-medium text-red-600 disabled:opacity-40"
                              >Reject</button>
                            </>
                          )}
                          {canWrite && (
                            <>
                              <button
                                type="button"
                                disabled={
                                  actionId === assignment.id ||
                                  ["COMPLETED", "CANCELLED"].includes(
                                    assignment.assignment_status,
                                  )
                                }
                                onClick={() => openEdit(assignment)}
                                className="font-medium text-blue-600 disabled:text-slate-300"
                              >
                                Edit
                              </button>
                              {nextStatuses(assignment.assignment_status).map(
                                (status) => (
                                  <button
                                    key={status}
                                    type="button"
                                    disabled={actionId === assignment.id}
                                    onClick={() =>
                                      void changeStatus(assignment, status)
                                    }
                                    className="font-medium text-slate-600 hover:text-blue-700 disabled:opacity-40"
                                  >
                                    {titleCase(status)}
                                  </button>
                                ),
                              )}
                            </>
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

        <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3">
          <span className="text-xs text-slate-500">
            Page {page + 1} of {Math.max(1, Math.ceil(total / 50))}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page === 0 || loading}
              onClick={() => {
                setLoading(true);
                setPage((current) => Math.max(0, current - 1));
              }}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={(page + 1) * 50 >= total || loading}
              onClick={() => {
                setLoading(true);
                setPage((current) => current + 1);
              }}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </section>

      {showForm && (
        <AssignmentModal
          title={editing ? "Edit trainer assignment" : "Create trainer assignment"}
          onClose={closeForm}
        >
          {referencesLoading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <RefreshCw size={16} className="animate-spin" />
              Loading assignment options...
            </div>
          ) : referencesError ? (
            <div role="alert" className="rounded-lg bg-red-50 p-4 text-sm text-red-700">
              {referencesError}
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="text-sm font-medium text-slate-700">
                  Trainer *
                  <select
                    required
                    value={form.trainer_id}
                    onChange={(event) =>
                      setForm({ ...form, trainer_id: event.target.value })
                    }
                    className={INPUT_CLASS}
                  >
                    <option value="">Select a trainer</option>
                    {references.trainers
                      .filter(
                        (trainer) =>
                          trainer.is_active ||
                          String(trainer.id) === form.trainer_id,
                      )
                      .map((trainer) => (
                        <option key={trainer.id} value={trainer.id}>
                          {trainer.full_name}
                        </option>
                      ))}
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Training program *
                  <select
                    required
                    value={form.training_program_id}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        training_program_id: event.target.value,
                        batch_id: "",
                        training_session_id: "",
                      })
                    }
                    className={INPUT_CLASS}
                  >
                    <option value="">Select a program</option>
                    {activePrograms
                      .filter(
                        (program) =>
                          String(program.id) === form.training_program_id ||
                          program.is_active,
                      )
                      .map((program) => (
                        <option key={program.id} value={program.id}>
                          {program.program_name} · {program.program_code}
                        </option>
                      ))}
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Batch (optional)
                  <select
                    value={form.batch_id}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        batch_id: event.target.value,
                        training_session_id: "",
                      })
                    }
                    disabled={!form.training_program_id}
                    className={INPUT_CLASS}
                  >
                    <option value="">No batch</option>
                    {availableBatches.map((batch) => (
                      <option key={batch.id} value={batch.id}>
                        {batch.batch_name} · {batch.batch_code}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Session (optional)
                  <select
                    value={form.training_session_id}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        training_session_id: event.target.value,
                      })
                    }
                    disabled={!form.batch_id}
                    className={INPUT_CLASS}
                  >
                    <option value="">No specific session</option>
                    {availableSessions.map((session) => (
                      <option key={session.id} value={session.id}>
                        {dateLabel(session.session_date)} · {session.session_title}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm font-medium text-slate-700 sm:col-span-2">
                  Assignment title *
                  <input
                    required
                    minLength={2}
                    maxLength={200}
                    value={form.assignment_title}
                    onChange={(event) =>
                      setForm({ ...form, assignment_title: event.target.value })
                    }
                    className={INPUT_CLASS}
                    placeholder="e.g. Deliver introductory robotics workshop"
                  />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Start date *
                  <input
                    required
                    type="date"
                    value={form.start_date}
                    onChange={(event) =>
                      setForm({ ...form, start_date: event.target.value })
                    }
                    className={INPUT_CLASS}
                  />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  End date
                  <input
                    type="date"
                    min={form.start_date || undefined}
                    value={form.end_date}
                    onChange={(event) =>
                      setForm({ ...form, end_date: event.target.value })
                    }
                    className={INPUT_CLASS}
                  />
                </label>
              </div>
              <label className="block text-sm font-medium text-slate-700">
                Remarks
                <textarea
                  rows={3}
                  maxLength={10000}
                  value={form.remarks}
                  onChange={(event) =>
                    setForm({ ...form, remarks: event.target.value })
                  }
                  className={INPUT_CLASS}
                />
              </label>
              <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
                <button
                  type="button"
                  onClick={closeForm}
                  disabled={saving}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving || referencesLoading}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
                >
                  {saving
                    ? "Saving..."
                    : editing
                      ? "Save changes"
                      : "Create assignment"}
                </button>
              </div>
            </form>
          )}
        </AssignmentModal>
      )}

      {detail && (
        <AssignmentModal
          title="Assignment details"
          onClose={() => setDetail(null)}
        >
          <dl className="grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Assignment
              </dt>
              <dd className="mt-1 font-medium text-slate-900">
                {detail.assignment_title}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Status
              </dt>
              <dd className="mt-1">
                <StatusBadge status={detail.assignment_status} />
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Trainer
              </dt>
              <dd className="mt-1 text-sm text-slate-800">
                {isTrainer
                  ? "Your assignment"
                  : trainerMap.get(detail.trainer_id)?.full_name ??
                    `Trainer #${detail.trainer_id}`}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Program
              </dt>
              <dd className="mt-1 text-sm text-slate-800">
                {programMap.get(detail.training_program_id)?.program_name ??
                  `Program #${detail.training_program_id}`}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Batch
              </dt>
              <dd className="mt-1 text-sm text-slate-800">
                {detail.batch_id
                  ? batchMap.get(detail.batch_id)?.batch_name ??
                    `Batch #${detail.batch_id}`
                  : "Not assigned"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Session
              </dt>
              <dd className="mt-1 text-sm text-slate-800">
                {detail.training_session_id
                  ? sessionMap.get(detail.training_session_id)?.session_title ??
                    `Session #${detail.training_session_id}`
                  : "Not assigned"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Dates
              </dt>
              <dd className="mt-1 text-sm text-slate-800">
                {dateLabel(detail.start_date)} – {dateLabel(detail.end_date)}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase text-slate-500">
                Created
              </dt>
              <dd className="mt-1 text-sm text-slate-800">
                {new Date(detail.created_at).toLocaleString()}
              </dd>
            </div>
            {detail.remarks && (
              <div className="sm:col-span-2">
                <dt className="text-xs font-semibold uppercase text-slate-500">
                  Remarks
                </dt>
                <dd className="mt-1 whitespace-pre-wrap text-sm text-slate-800">
                  {detail.remarks}
                </dd>
              </div>
            )}
          </dl>
        </AssignmentModal>
      )}
    </div>
  );
}
