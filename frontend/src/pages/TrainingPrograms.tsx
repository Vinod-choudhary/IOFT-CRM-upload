import RecordDocumentsPanel from "../components/documents/RecordDocumentsPanel";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { useRef } from "react";
import { useSearchParams } from "react-router-dom";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";

type ProgramStatus = "DRAFT" | "ACTIVE" | "COMPLETED" | "CANCELLED";
type InstitutionType = "SCHOOL" | "COLLEGE";
type BatchStatus = "PLANNED" | "ACTIVE" | "COMPLETED" | "CANCELLED";
type SessionStatus = "SCHEDULED" | "ONGOING" | "COMPLETED" | "CANCELLED";
type TrainingView = "PROGRAMS" | "BATCHES" | "SESSIONS";

interface Institution {
  id: number;
  name: string;
  institution_type: InstitutionType;
  city: string | null;
  is_active: boolean;
}
interface Program {
  id: number;
  program_name: string;
  program_code: string;
  description: string | null;
  program_category: string | null;
  institution_id: number | null;
  school_partnership_academic_year_id: number | null;
  college_engagement_id: number | null;
  start_date: string | null;
  end_date: string | null;
  program_status: ProgramStatus;
  is_active: boolean;
  created_by_id: number | null;
  created_at: string;
  updated_at: string;
}
interface Batch {
  id: number;
  training_program_id: number;
  batch_name: string;
  batch_code: string;
  start_date: string;
  end_date: string | null;
  capacity: number;
  expected_student_count: number;
  actual_student_count: number;
  batch_status: BatchStatus;
  location: string | null;
  remarks: string | null;
}
interface TrainingSession {
  id: number;
  batch_id: number;
  session_title: string;
  session_date: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  session_status: SessionStatus;
  topic: string | null;
  description: string | null;
  location: string | null;
}
interface SchoolPartnership { id: number; institution_id: number; partnership_name: string; academic_year: string; is_active: boolean; partnership_status: string; }
interface SchoolAcademicYear { id: number; school_partnership_id: number; academic_year: string; is_active: boolean; }
interface CollegeEngagement { id: number; institution_id: number; engagement_name: string; academic_year: string | null; is_active: boolean; engagement_status: string; }
interface ProgramProgress { total_batches: number; active_batches: number; completed_batches: number; expected_student_count: number; actual_student_count: number; total_sessions: number; completed_sessions: number; cancelled_sessions: number; progress_percentage: number; }
interface ListResponse<T> {
  total: number;
  batches?: T[];
  sessions?: T[];
}
interface FormState {
  program_name: string;
  program_code: string;
  description: string;
  program_category: string;
  institution_id: string;
  school_partnership_id: string;
  school_partnership_academic_year_id: string;
  college_engagement_id: string;
  start_date: string;
  end_date: string;
  program_status: ProgramStatus;
}
const emptyForm: FormState = {
  program_name: "", program_code: "", description: "", program_category: "",
  institution_id: "", school_partnership_id: "", school_partnership_academic_year_id: "", college_engagement_id: "", start_date: "", end_date: "", program_status: "DRAFT",
};
const statuses: ProgramStatus[] = ["DRAFT", "ACTIVE", "COMPLETED", "CANCELLED"];
const batchStatuses: BatchStatus[] = ["PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"];
const sessionStatuses: SessionStatus[] = ["SCHEDULED", "ONGOING", "COMPLETED", "CANCELLED"];
const input = "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-100";
const label = "block text-sm font-medium text-slate-700";
const titleCase = (v: string) => v.toLowerCase().replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
const minutesBetween = (start: string, end: string) => {
  if (!start || !end) return 0;
  const [startHour, startMinute] = start.split(":").map(Number);
  const [endHour, endMinute] = end.split(":").map(Number);
  return (endHour * 60 + endMinute) - (startHour * 60 + startMinute);
};

function errorText(error: unknown): string {
  const e = error as { response?: { data?: { detail?: string | { msg?: string }[] } }; message?: string };
  const detail = e.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map(x => x.msg || "Invalid input").join(", ");
  return e.message || "Something went wrong. Please try again.";
}
function dateText(value: string | null) {
  return value ? new Date(`${value.slice(0, 10)}T00:00:00`).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" }) : "Not set";
}
function StatusBadge({ status }: { status: ProgramStatus | BatchStatus | SessionStatus }) {
  const styles: Record<string, string> = {
    DRAFT: "bg-slate-100 text-slate-700",
    PLANNED: "bg-slate-100 text-slate-700",
    SCHEDULED: "bg-blue-50 text-blue-700",
    ONGOING: "bg-amber-50 text-amber-700",
    ACTIVE: "bg-emerald-50 text-emerald-700",
    COMPLETED: "bg-blue-50 text-blue-700",
    CANCELLED: "bg-red-50 text-red-700",
  };
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${styles[status]}`}>{titleCase(status)}</span>;
}
function Stat({ label: caption, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-sm text-slate-500">{caption}</p><p className="mt-2 text-2xl font-bold text-slate-900">{value}</p></div>;
}
function Modal({
  children,
  onClose,
  title = "Training program details",
}: {
  children: React.ReactNode;
  onClose: () => void;
  title?: string;
}) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-3 sm:p-6" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
    <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:p-6">
      <div className="mb-5 flex items-center justify-between"><h2 className="text-lg font-bold text-slate-900">{title}</h2><button onClick={onClose} aria-label="Close" className="rounded-lg px-2 py-1 text-2xl leading-none text-slate-400 hover:bg-slate-100">×</button></div>
      {children}
    </div>
  </div>;
}

export default function TrainingPrograms() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();
  const role = user?.role?.toUpperCase() || "";
  const canWrite = ["ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"].includes(role);
  const canManageActive = ["ADMIN", "MANAGEMENT", "TRAINER_COORDINATOR"].includes(role);
  const canRecordAttendance = ["ADMIN", "TRAINER_COORDINATOR", "TRAINER"].includes(role);

  const [programs, setPrograms] = useState<Program[]>([]);
  const [programOptions, setProgramOptions] = useState<Program[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [sessions, setSessions] = useState<TrainingSession[]>([]);
  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [schoolPartnerships, setSchoolPartnerships] = useState<SchoolPartnership[]>([]);
  const [collegeEngagements, setCollegeEngagements] = useState<CollegeEngagement[]>([]);
  const [schoolAcademicYears, setSchoolAcademicYears] = useState<SchoolAcademicYear[]>([]);
  const [progress, setProgress] = useState<ProgramProgress | null>(null);
  const [progressLoading, setProgressLoading] = useState(false);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [institutionFilter, setInstitutionFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("");
  const [activeView, setActiveView] = useState<TrainingView>("PROGRAMS");
  const [scheduleLoading, setScheduleLoading] = useState(false);
  const [scheduleError, setScheduleError] = useState("");
  const [scheduleRefreshKey, setScheduleRefreshKey] = useState(0);
  const [scheduleSearch, setScheduleSearch] = useState("");
  const [scheduleFilter, setScheduleFilter] = useState("");
  const [showBatchForm, setShowBatchForm] = useState(false);
  const [editingBatch, setEditingBatch] = useState<Batch | null>(null);
  const [batchSaving, setBatchSaving] = useState(false);
  const [batchForm, setBatchForm] = useState({
    training_program_id: "", batch_name: "", batch_code: "",
    start_date: "", end_date: "", capacity: "30", expected_student_count: "0", actual_student_count: "0", location: "", remarks: "",
  });
  const [showSessionForm, setShowSessionForm] = useState(false);
  const [editingSession, setEditingSession] = useState<TrainingSession | null>(null);
  const [sessionSaving, setSessionSaving] = useState(false);
  const [attendanceSession, setAttendanceSession] = useState<TrainingSession | null>(null);
  const [attendanceSaving, setAttendanceSaving] = useState(false);
  const [attendanceForm, setAttendanceForm] = useState({ enrolled_count: "", present_count: "", absent_count: "", remarks: "" });
  const [sessionForm, setSessionForm] = useState({
    batch_id: "", session_title: "", session_date: "",
    start_time: "", end_time: "", topic: "", description: "", location: "",
  });
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<Program | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [actionId, setActionId] = useState<number | null>(null);
  const [programDetails, setProgramDetails] = useState<Program | null>(null);
  const [batchDetails, setBatchDetails] = useState<Batch | null>(null);
  const handledSearchTarget = useRef<string | null>(null);

  const fetchPrograms = useCallback(async () => {
    try {
      const params: Record<string, string | number | boolean> = { skip: 0, limit: 500 };
      if (statusFilter) params.program_status = statusFilter;
      if (institutionFilter) params.institution_id = Number(institutionFilter);
      if (activeFilter) params.is_active = activeFilter === "active";
      const response = await api.get("/training/programs", { params });
      setError("");
      setPrograms(response.data.programs ?? []);
      setTotal(response.data.total ?? 0);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, institutionFilter, activeFilter]);

  const fetchCollaborations = useCallback(async () => {
    try {
      const [schoolResponse, collegeResponse] = await Promise.all([
        api.get("/collaborations/school-partnerships", { params: { skip: 0, limit: 500 } }),
        api.get("/collaborations/college-engagements", { params: { skip: 0, limit: 500 } }),
      ]);
      const activePartnerships = (schoolResponse.data.partnerships ?? []).filter((item: SchoolPartnership) => item.is_active && item.partnership_status === "ACTIVE");
      setSchoolPartnerships(activePartnerships);
      setCollegeEngagements((collegeResponse.data.engagements ?? []).filter((item: CollegeEngagement) => item.is_active && !["COMPLETED", "CANCELLED"].includes(item.engagement_status)));
      const yearResponses = await Promise.all(activePartnerships.map((item: SchoolPartnership) =>
        api.get<SchoolAcademicYear[]>(`/collaborations/school-partnerships/${item.id}/academic-years`).then(response => response.data ?? []).catch(() => [])
      ));
      setSchoolAcademicYears(yearResponses.flat().filter(year => year.is_active));
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  const fetchInstitutions = useCallback(async () => {
    try {
      const response = await api.get("/institutions/", { params: { skip: 0, limit: 500 } });
      setError("");
      setInstitutions((response.data.institutions ?? []).filter((i: Institution) => i.is_active));
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  const fetchProgramOptions = useCallback(async () => {
    try {
      const response = await api.get("/training/programs", { params: { skip: 0, limit: 500 } });
      setProgramOptions(response.data.programs ?? []);
    } catch (e) {
      setScheduleError(errorText(e));
    }
  }, []);

  const fetchSchedule = useCallback(async () => {
    setScheduleLoading(true);
    setScheduleError("");
    try {
      const [batchResponse, sessionResponse] = await Promise.all([
        api.get<ListResponse<Batch>>("/training/batches", { params: { skip: 0, limit: 500 } }),
        api.get<ListResponse<TrainingSession>>("/training/sessions", { params: { skip: 0, limit: 500 } }),
      ]);
      setBatches(batchResponse.data.batches ?? []);
      setSessions(sessionResponse.data.sessions ?? []);
    } catch (e) {
      setScheduleError(errorText(e));
    } finally {
      setScheduleLoading(false);
    }
  }, []);

  useEffect(() => { void Promise.resolve().then(fetchPrograms); }, [fetchPrograms]);
  useEffect(() => { void Promise.resolve().then(fetchInstitutions); }, [fetchInstitutions]);
  useEffect(() => { void Promise.resolve().then(fetchCollaborations); }, [fetchCollaborations]);
  useEffect(() => { void Promise.resolve().then(fetchProgramOptions); }, [fetchProgramOptions]);
  useEffect(() => { void Promise.resolve().then(fetchSchedule); }, [fetchSchedule, scheduleRefreshKey]);

  useEffect(() => {
    const partnershipId = form.school_partnership_id;
    if (!partnershipId) { setSchoolAcademicYears([]); return; }
    let active = true;
    api.get<SchoolAcademicYear[]>(`/collaborations/school-partnerships/${partnershipId}/academic-years`)
      .then(response => { if (active) setSchoolAcademicYears((response.data ?? []).filter(year => year.is_active)); })
      .catch(error => { if (active) setError(errorText(error)); });
    return () => { active = false; };
  }, [form.school_partnership_id]);

  useEffect(() => {
    if (!programDetails) { setProgress(null); return; }
    let active = true;
    setProgressLoading(true);
    api.get<ProgramProgress>(`/training/programs/${programDetails.id}/progress`)
      .then(response => { if (active) setProgress(response.data); })
      .catch(error => { if (active) setScheduleError(errorText(error)); })
      .finally(() => { if (active) setProgressLoading(false); });
    return () => { active = false; };
  }, [programDetails]);

  useEffect(() => {
    const programId = searchParams.get("programId");
    const batchId = searchParams.get("batchId");
    const targetKey = programId
      ? `program:${programId}`
      : batchId
        ? `batch:${batchId}`
        : null;

    if (!targetKey) {
      handledSearchTarget.current = null;
      return;
    }
    if (handledSearchTarget.current === targetKey) return;

    handledSearchTarget.current = targetKey;
    const targetId = Number(programId ?? batchId);
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("programId");
    nextParams.delete("batchId");
    if (programId) {
      void api
        .get<Program>(`/training/programs/${targetId}`)
        .then((response) => {
          setActiveView("PROGRAMS");
          setProgramDetails(response.data);
        })
        .catch((requestError: unknown) => setError(errorText(requestError)))
        .finally(() => setSearchParams(nextParams, { replace: true }));
    } else {
      void api
        .get<Batch>(`/training/batches/${targetId}`)
        .then((response) => {
          setActiveView("BATCHES");
          setBatchDetails(response.data);
        })
        .catch((requestError: unknown) => setScheduleError(errorText(requestError)))
        .finally(() => setSearchParams(nextParams, { replace: true }));
    }
  }, [searchParams, setSearchParams]);

  const institutionMap = useMemo(() => new Map(institutions.map(i => [i.id, i])), [institutions]);
  const programMap = useMemo(() => new Map(programOptions.map(p => [p.id, p])), [programOptions]);
  const batchMap = useMemo(() => new Map(batches.map(batch => [batch.id, batch])), [batches]);
  const availablePrograms = programOptions.filter(p =>
    p.is_active && !["COMPLETED", "CANCELLED"].includes(p.program_status)
  );
  const availableBatches = batches.filter(batch =>
    !["COMPLETED", "CANCELLED"].includes(batch.batch_status)
  );
  const filteredBatches = useMemo(() => {
    const query = scheduleSearch.trim().toLowerCase();
    return batches.filter(batch => {
      const program = programMap.get(batch.training_program_id);
      return (!scheduleFilter || batch.batch_status === scheduleFilter) &&
        (!query || [batch.batch_name, batch.batch_code, batch.location || "", program?.program_name || ""]
          .some(value => value.toLowerCase().includes(query)));
    });
  }, [batches, programMap, scheduleSearch, scheduleFilter]);
  const filteredSessions = useMemo(() => {
    const query = scheduleSearch.trim().toLowerCase();
    return sessions.filter(session => {
      const batch = batchMap.get(session.batch_id);
      return (!scheduleFilter || session.session_status === scheduleFilter) &&
        (!query || [session.session_title, session.topic || "", session.location || "", batch?.batch_name || ""]
          .some(value => value.toLowerCase().includes(query)));
    });
  }, [sessions, batchMap, scheduleSearch, scheduleFilter]);
  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return programs;
    return programs.filter(p => {
      const inst = p.institution_id ? institutionMap.get(p.institution_id) : undefined;
      return [p.program_name, p.program_code, p.program_category || "", p.description || "", inst?.name || ""]
        .some(value => value.toLowerCase().includes(q));
    });
  }, [programs, search, institutionMap]);

  const draftCount = programs.filter(p => p.program_status === "DRAFT").length;
  const activeCount = programs.filter(p => p.program_status === "ACTIVE" && p.is_active).length;
  const completedCount = programs.filter(p => p.program_status === "COMPLETED").length;
  const inactiveCount = programs.filter(p => !p.is_active).length;

  function openCreate() {
    setEditing(null);
    setForm(emptyForm);
    setError("");
    setShowForm(true);
  }
  function openEdit(program: Program) {
    setEditing(program);
    setForm({
      program_name: program.program_name,
      program_code: program.program_code,
      description: program.description || "",
      program_category: program.program_category || "",
      institution_id: program.institution_id ? String(program.institution_id) : "",
      school_partnership_id: program.school_partnership_academic_year_id
        ? String(schoolAcademicYears.find(year => year.id === program.school_partnership_academic_year_id)?.school_partnership_id ?? "") : "",
      school_partnership_academic_year_id: program.school_partnership_academic_year_id ? String(program.school_partnership_academic_year_id) : "",
      college_engagement_id: program.college_engagement_id ? String(program.college_engagement_id) : "",
      start_date: program.start_date?.slice(0, 10) || "",
      end_date: program.end_date?.slice(0, 10) || "",
      program_status: program.program_status,
    });
    setError("");
    setShowForm(true);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload = {
      program_name: form.program_name.trim(),
      program_code: form.program_code.trim(),
      description: form.description.trim() || null,
      program_category: form.program_category.trim() || null,
      institution_id: form.institution_id ? Number(form.institution_id) : null,
      school_partnership_academic_year_id: form.school_partnership_academic_year_id ? Number(form.school_partnership_academic_year_id) : null,
      college_engagement_id: form.college_engagement_id ? Number(form.college_engagement_id) : null,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
      program_status: form.program_status,
    };
    try {
      if (editing) {
        const { program_status, ...updates } = payload;
        await api.put(`/training/programs/${editing.id}`, updates);
        if (program_status !== editing.program_status) {
          await api.patch(`/training/programs/${editing.id}/status`, { program_status });
        }
      } else {
        await api.post("/training/programs", payload);
      }
      setShowForm(false);
      setNotice(editing ? "Training program updated." : "Training program created.");
      await Promise.all([fetchPrograms(), fetchProgramOptions()]);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setSaving(false);
    }
  }

  function nextStatuses(status: ProgramStatus): ProgramStatus[] {
    if (status === "DRAFT") return ["ACTIVE", "CANCELLED"];
    if (status === "ACTIVE") return ["COMPLETED", "CANCELLED"];
    return [];
  }
  async function changeStatus(program: Program, next: ProgramStatus) {
    if (!window.confirm(`Change "${program.program_name}" to ${titleCase(next)}?`)) return;
    setActionId(program.id);
    setError("");
    try {
      await api.patch(`/training/programs/${program.id}/status`, { program_status: next });
      setNotice(`Program status changed to ${titleCase(next)}.`);
      await Promise.all([fetchPrograms(), fetchProgramOptions()]);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setActionId(null);
    }
  }
  async function changeActive(program: Program) {
    const next = !program.is_active;
    if (!window.confirm(`${next ? "Activate" : "Deactivate"} "${program.program_name}"?`)) return;
    setActionId(program.id);
    setError("");
    try {
      await api.patch(`/training/programs/${program.id}/active-status`, { is_active: next });
      setNotice(`Program ${next ? "activated" : "deactivated"}.`);
      await Promise.all([fetchPrograms(), fetchProgramOptions()]);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setActionId(null);
    }
  }

  function openBatchCreate() {
    setEditingBatch(null);
    setBatchForm({
      training_program_id: availablePrograms[0] ? String(availablePrograms[0].id) : "",
      batch_name: "", batch_code: "", start_date: "", end_date: "",
      capacity: "30", expected_student_count: "0", actual_student_count: "0", location: "", remarks: "",
    });
    setError("");
    setShowBatchForm(true);
  }

  function openBatchEdit(batch: Batch) {
    setEditingBatch(batch);
    setBatchForm({
      training_program_id: String(batch.training_program_id),
      batch_name: batch.batch_name, batch_code: batch.batch_code,
      start_date: batch.start_date.slice(0, 10), end_date: batch.end_date?.slice(0, 10) || "",
      capacity: String(batch.capacity), expected_student_count: String(batch.expected_student_count ?? 0), actual_student_count: String(batch.actual_student_count ?? 0), location: batch.location || "", remarks: batch.remarks || "",
    });
    setError("");
    setShowBatchForm(true);
  }

  async function submitBatch(event: FormEvent) {
    event.preventDefault();
    setBatchSaving(true);
    setError("");
    const payload = {
      training_program_id: Number(batchForm.training_program_id),
      batch_name: batchForm.batch_name.trim(),
      batch_code: batchForm.batch_code.trim(),
      start_date: batchForm.start_date,
      end_date: batchForm.end_date || null,
      capacity: Number(batchForm.capacity),
      expected_student_count: Number(batchForm.expected_student_count),
      actual_student_count: Number(batchForm.actual_student_count),
      location: batchForm.location.trim() || null,
      remarks: batchForm.remarks.trim() || null,
    };
    try {
      if (editingBatch) await api.put(`/training/batches/${editingBatch.id}`, payload);
      else await api.post("/training/batches", { ...payload, batch_status: "PLANNED" });
      setShowBatchForm(false);
      setNotice(editingBatch ? "Training batch updated." : "Training batch created.");
      setScheduleRefreshKey(value => value + 1);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBatchSaving(false);
    }
  }

  async function changeBatchStatus(batch: Batch, next: BatchStatus) {
    if (!window.confirm(`Change "${batch.batch_name}" to ${titleCase(next)}?`)) return;
    setActionId(batch.id);
    setScheduleError("");
    try {
      await api.patch(`/training/batches/${batch.id}/status`, { batch_status: next });
      setNotice(`Batch status changed to ${titleCase(next)}.`);
      setScheduleRefreshKey(value => value + 1);
    } catch (e) {
      setScheduleError(errorText(e));
    } finally {
      setActionId(null);
    }
  }

  function openSessionCreate() {
    setEditingSession(null);
    setSessionForm({
      batch_id: availableBatches[0] ? String(availableBatches[0].id) : "",
      session_title: "", session_date: "", start_time: "", end_time: "",
      topic: "", description: "", location: "",
    });
    setError("");
    setShowSessionForm(true);
  }

  function openSessionEdit(session: TrainingSession) {
    setEditingSession(session);
    setSessionForm({
      batch_id: String(session.batch_id),
      session_title: session.session_title,
      session_date: session.session_date.slice(0, 10),
      start_time: session.start_time.slice(0, 5),
      end_time: session.end_time.slice(0, 5),
      topic: session.topic || "", description: session.description || "",
      location: session.location || "",
    });
    setError("");
    setShowSessionForm(true);
  }

  async function submitSession(event: FormEvent) {
    event.preventDefault();
    setSessionSaving(true);
    setError("");
    const payload = {
      batch_id: Number(sessionForm.batch_id),
      session_title: sessionForm.session_title.trim(),
      session_date: sessionForm.session_date,
      start_time: sessionForm.start_time,
      end_time: sessionForm.end_time,
      duration_minutes: minutesBetween(sessionForm.start_time, sessionForm.end_time),
      topic: sessionForm.topic.trim() || null,
      description: sessionForm.description.trim() || null,
      location: sessionForm.location.trim() || null,
    };
    try {
      if (editingSession) await api.put(`/training/sessions/${editingSession.id}`, payload);
      else await api.post("/training/sessions", { ...payload, session_status: "SCHEDULED" });
      setShowSessionForm(false);
      setNotice(editingSession ? "Training session updated." : "Training session scheduled.");
      setScheduleRefreshKey(value => value + 1);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setSessionSaving(false);
    }
  }

  async function openAttendance(session: TrainingSession) {
    setScheduleError("");
    setAttendanceSession(session);
    setAttendanceForm({ enrolled_count: "", present_count: "", absent_count: "", remarks: "" });
    try {
      const response = await api.get(`/training/sessions/${session.id}/attendance`);
      const record = response.data;
      if (record) {
        setAttendanceForm({
          enrolled_count: String(record.enrolled_count),
          present_count: String(record.present_count),
          absent_count: String(record.absent_count),
          remarks: record.remarks || "",
        });
      }
    } catch (requestError) {
      setScheduleError(errorText(requestError));
      setAttendanceSession(null);
    }
  }

  async function submitAttendance(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!attendanceSession) return;
    const enrolled = Number(attendanceForm.enrolled_count);
    const present = Number(attendanceForm.present_count);
    const absent = Number(attendanceForm.absent_count);
    if (![enrolled, present, absent].every(Number.isInteger) || enrolled < 0 || present < 0 || absent < 0 || present + absent !== enrolled) {
      setScheduleError("Present count plus absent count must equal enrolled count.");
      return;
    }
    setAttendanceSaving(true);
    setScheduleError("");
    try {
      await api.put(`/training/sessions/${attendanceSession.id}/attendance`, {
        enrolled_count: enrolled,
        present_count: present,
        absent_count: absent,
        remarks: attendanceForm.remarks.trim() || null,
      });
      setNotice("Session attendance saved successfully.");
      setAttendanceSession(null);
      setScheduleRefreshKey(value => value + 1);
    } catch (requestError) {
      setScheduleError(errorText(requestError));
    } finally {
      setAttendanceSaving(false);
    }
  }

  async function changeSessionStatus(session: TrainingSession, next: SessionStatus) {
    if (!window.confirm(`Change "${session.session_title}" to ${titleCase(next)}?`)) return;
    setActionId(session.id);
    setScheduleError("");
    try {
      await api.patch(`/training/sessions/${session.id}/status`, { session_status: next });
      setNotice(`Session status changed to ${titleCase(next)}.`);
      setScheduleRefreshKey(value => value + 1);
    } catch (e) {
      setScheduleError(errorText(e));
    } finally {
      setActionId(null);
    }
  }

  return <div className="space-y-6">
    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
      <div><p className="text-sm font-medium text-blue-600">Training operations</p><h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">{activeView === "PROGRAMS" ? "Training Programs" : activeView === "BATCHES" ? "Training Batches" : "Training Sessions"}</h1><p className="mt-1 text-sm text-slate-500">Manage programs, their delivery batches and scheduled training sessions.</p></div>
      {canWrite && <button
        onClick={() => {
          if (activeView === "PROGRAMS") openCreate();
          else if (activeView === "BATCHES") openBatchCreate();
          else openSessionCreate();
        }}
        disabled={activeView === "BATCHES" ? availablePrograms.length === 0 : activeView === "SESSIONS" ? availableBatches.length === 0 : false}
        className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
      >
        + Create {activeView === "PROGRAMS" ? "Program" : activeView === "BATCHES" ? "Batch" : "Session"}
      </button>}
    </div>

    {notice && <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"><span>{notice}</span><button onClick={() => setNotice("")}>×</button></div>}
    {error && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <Stat label="Total programs" value={total}/>
      <Stat label="Draft programs" value={draftCount}/>
      <Stat label="Active programs" value={activeCount}/>
      <Stat label="Completed programs" value={completedCount}/>
    </div>

    <nav className="flex flex-wrap gap-2 border-b border-slate-200" aria-label="Training records">
      {(["PROGRAMS", "BATCHES", "SESSIONS"] as const).map(view => (
        <button
          key={view}
          type="button"
          onClick={() => {
            setActiveView(view);
            setScheduleSearch("");
            setScheduleFilter("");
            setError("");
          }}
          className={`border-b-2 px-4 py-3 text-sm font-semibold ${
            activeView === view ? "border-blue-600 text-blue-700" : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          {titleCase(view)}
        </button>
      ))}
    </nav>

    {activeView === "PROGRAMS" && <>
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="grid gap-3 md:grid-cols-4">
        <div><label className={label}>Search programs</label><input className={input} placeholder="Name, code, category or institution" value={search} onChange={e => setSearch(e.target.value)}/></div>
        <div><label className={label}>Program status</label><select className={input} value={statusFilter} onChange={e => { setLoading(true); setStatusFilter(e.target.value); }}><option value="">All statuses</option>{statuses.map(s => <option key={s} value={s}>{titleCase(s)}</option>)}</select></div>
        <div><label className={label}>Institution</label><select className={input} value={institutionFilter} onChange={e => { setLoading(true); setInstitutionFilter(e.target.value); }}><option value="">All institutions</option>{institutions.map(i => <option key={i.id} value={i.id}>{i.name} · {titleCase(i.institution_type)}</option>)}</select></div>
        <div><label className={label}>Record status</label><select className={input} value={activeFilter} onChange={e => { setLoading(true); setActiveFilter(e.target.value); }}><option value="">All records</option><option value="active">Active records</option><option value="inactive">Inactive records</option></select></div>
      </div>
    </section>

    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Program directory</h2><span className="text-xs text-slate-500">{filtered.length} shown · {inactiveCount} inactive</span></div>
      {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading training programs…</div> :
        filtered.length === 0 ? <div className="p-10 text-center"><p className="font-medium text-slate-700">No training programs found</p><p className="mt-1 text-sm text-slate-500">Create a program to connect institutions, batches and trainer assignments.</p></div> :
        <div className="overflow-x-auto"><table className="w-full min-w-[1050px] text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Program</th><th className="px-5 py-3">Institution</th><th className="px-5 py-3">Category</th><th className="px-5 py-3">Program dates</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Record</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{filtered.map(p => {
            const inst = p.institution_id ? institutionMap.get(p.institution_id) : undefined;
            return <tr key={p.id} className="hover:bg-slate-50/70">
              <td className="px-5 py-4"><p className="font-semibold text-slate-900">{p.program_name}</p><p className="mt-1 text-xs text-slate-500">{p.program_code}</p></td>
              <td className="px-5 py-4 text-slate-700">{inst ? <>{inst.name}<p className="text-xs text-slate-500">{titleCase(inst.institution_type)}{inst.city ? ` · ${inst.city}` : ""}</p></> : "Not linked"}</td>
              <td className="px-5 py-4 text-slate-600">{p.program_category || "—"}</td>
              <td className="px-5 py-4 text-slate-600">{dateText(p.start_date)}<p className="text-xs text-slate-500">to {dateText(p.end_date)}</p></td>
              <td className="px-5 py-4"><StatusBadge status={p.program_status}/></td>
              <td className="px-5 py-4"><span className={`text-xs font-semibold ${p.is_active ? "text-emerald-700" : "text-slate-500"}`}>{p.is_active ? "Active" : "Inactive"}</span></td>
              <td className="px-5 py-4"><div className="flex justify-end gap-3">
                <button onClick={() => openEdit(p)} disabled={!canWrite || ["COMPLETED", "CANCELLED"].includes(p.program_status)} className="font-medium text-blue-600 disabled:text-slate-300">Edit</button>
                {canWrite && nextStatuses(p.program_status).map(s => <button key={s} disabled={actionId === p.id} onClick={() => void changeStatus(p, s)} className="font-medium text-slate-600 hover:text-blue-700 disabled:opacity-40">{titleCase(s)}</button>)}
                {canManageActive && <button disabled={actionId === p.id || p.program_status === "COMPLETED" || p.program_status === "CANCELLED"} onClick={() => void changeActive(p)} className={`font-medium ${p.is_active ? "text-red-600" : "text-emerald-600"} disabled:text-slate-300`}>{p.is_active ? "Deactivate" : "Activate"}</button>}
              </div></td>
            </tr>;
          })}</tbody>
        </table></div>}
    </section>
    </>}

    {activeView !== "PROGRAMS" && <>
      {scheduleError && (
        <div role="alert" className="flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <span>{scheduleError}</span>
          <button type="button" onClick={() => setScheduleRefreshKey(value => value + 1)} className="font-semibold underline">Retry</button>
        </div>
      )}
      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid gap-3 md:grid-cols-2">
          <label className={label}>Search {activeView === "BATCHES" ? "batches" : "sessions"}
            <input className={input} value={scheduleSearch} onChange={event => setScheduleSearch(event.target.value)} placeholder={activeView === "BATCHES" ? "Batch, code, program or location" : "Session, topic, batch or location"}/>
          </label>
          <label className={label}>Status
            <select className={input} value={scheduleFilter} onChange={event => setScheduleFilter(event.target.value)}>
              <option value="">All statuses</option>
              {(activeView === "BATCHES" ? batchStatuses : sessionStatuses).map(status => <option key={status} value={status}>{titleCase(status)}</option>)}
            </select>
          </label>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <h2 className="font-semibold text-slate-900">{activeView === "BATCHES" ? "Batch directory" : "Training session schedule"}</h2>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span>{activeView === "BATCHES" ? `${filteredBatches.length} shown` : `${filteredSessions.length} shown`}</span>
            <button type="button" onClick={() => setScheduleRefreshKey(value => value + 1)} disabled={scheduleLoading} className="font-semibold text-blue-700 disabled:opacity-50">
              {scheduleLoading ? "Refreshing…" : "Refresh"}
            </button>
          </div>
        </div>
        {scheduleLoading ? <div className="p-10 text-center text-sm text-slate-500">Loading {activeView === "BATCHES" ? "batches" : "sessions"}…</div>
          : activeView === "BATCHES" ? filteredBatches.length === 0
            ? <div className="p-10 text-center text-sm text-slate-500">No batches found. Create a batch under an active program.</div>
            : <div className="overflow-x-auto"><table className="w-full min-w-[950px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Batch</th><th className="px-5 py-3">Program</th><th className="px-5 py-3">Dates</th><th className="px-5 py-3">Capacity</th><th className="px-5 py-3">Students (Expected / Actual)</th><th className="px-5 py-3">Location</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{filteredBatches.map(batch => {
                const program = programMap.get(batch.training_program_id);
                const nextStatuses: BatchStatus[] = batch.batch_status === "PLANNED" ? ["ACTIVE", "CANCELLED"] : batch.batch_status === "ACTIVE" ? ["COMPLETED", "CANCELLED"] : [];
                return <tr key={batch.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-4"><p className="font-semibold text-slate-900">{batch.batch_name}</p><p className="mt-1 text-xs text-slate-500">{batch.batch_code}</p></td>
                  <td className="px-5 py-4 text-slate-700">{program?.program_name ?? `Program #${batch.training_program_id}`}</td>
                  <td className="px-5 py-4 text-slate-600">{dateText(batch.start_date)}<p className="text-xs text-slate-500">to {dateText(batch.end_date)}</p></td>
                  <td className="px-5 py-4 text-slate-600">{batch.capacity}</td>
                  <td className="px-5 py-4 text-slate-600">{batch.expected_student_count ?? 0} / {batch.actual_student_count ?? 0}</td>
                  <td className="px-5 py-4 text-slate-600">{batch.location || "—"}</td>
                  <td className="px-5 py-4"><StatusBadge status={batch.batch_status}/></td>
                  <td className="px-5 py-4"><div className="flex justify-end gap-3">
                    <button type="button" onClick={() => openBatchEdit(batch)} disabled={!canWrite || !nextStatuses.length} className="font-medium text-blue-600 disabled:text-slate-300">Edit</button>
                    {canWrite && nextStatuses.map(next => <button key={next} type="button" disabled={actionId === batch.id} onClick={() => void changeBatchStatus(batch, next)} className="font-medium text-slate-600 hover:text-blue-700 disabled:opacity-40">{titleCase(next)}</button>)}
                  </div></td>
                </tr>;
              })}</tbody>
            </table></div>
          : filteredSessions.length === 0
            ? <div className="p-10 text-center text-sm text-slate-500">No sessions found. Schedule a session for an active batch.</div>
            : <div className="overflow-x-auto"><table className="w-full min-w-[1000px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-5 py-3">Session</th><th className="px-5 py-3">Batch</th><th className="px-5 py-3">Date and time</th><th className="px-5 py-3">Duration</th><th className="px-5 py-3">Location</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{filteredSessions.map(session => {
                const batch = batchMap.get(session.batch_id);
                const nextStatuses: SessionStatus[] = session.session_status === "SCHEDULED" ? ["ONGOING", "COMPLETED", "CANCELLED"] : session.session_status === "ONGOING" ? ["COMPLETED", "CANCELLED"] : [];
                return <tr key={session.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-4"><p className="font-semibold text-slate-900">{session.session_title}</p>{session.topic && <p className="mt-1 text-xs text-slate-500">{session.topic}</p>}</td>
                  <td className="px-5 py-4 text-slate-700">{batch?.batch_name ?? `Batch #${session.batch_id}`}</td>
                  <td className="px-5 py-4 text-slate-600">{dateText(session.session_date)}<p className="text-xs text-slate-500">{session.start_time.slice(0, 5)}–{session.end_time.slice(0, 5)}</p></td>
                  <td className="px-5 py-4 text-slate-600">{session.duration_minutes} min</td>
                  <td className="px-5 py-4 text-slate-600">{session.location || "—"}</td>
                  <td className="px-5 py-4"><StatusBadge status={session.session_status}/></td>
                  <td className="px-5 py-4"><div className="flex justify-end gap-3">
                    {canRecordAttendance && <button type="button" onClick={() => void openAttendance(session)} className="font-medium text-emerald-700">Attendance</button>}
                    <button type="button" onClick={() => openSessionEdit(session)} disabled={!canWrite || !nextStatuses.length} className="font-medium text-blue-600 disabled:text-slate-300">Edit</button>
                    {canWrite && nextStatuses.map(next => <button key={next} type="button" disabled={actionId === session.id} onClick={() => void changeSessionStatus(session, next)} className="font-medium text-slate-600 hover:text-blue-700 disabled:opacity-40">{titleCase(next)}</button>)}
                  </div></td>
                </tr>;
              })}</tbody>
            </table></div>}
      </section>
    </>}

    {programDetails && <Modal title="Training program details" onClose={() => setProgramDetails(null)}>
      <dl className="grid gap-4 sm:grid-cols-2">
        {[
          ["Program", programDetails.program_name],
          ["Code", programDetails.program_code],
          ["Category", programDetails.program_category],
          ["Status", titleCase(programDetails.program_status)],
          ["Institution", programDetails.institution_id ? institutionMap.get(programDetails.institution_id)?.name ?? `Institution #${programDetails.institution_id}` : "Not linked"],
          ["Start date", dateText(programDetails.start_date)],
          ["End date", dateText(programDetails.end_date)],
          ["Record", programDetails.is_active ? "Active" : "Inactive"],
          ["Description", programDetails.description],
        ].map(([labelText, value]) => (
          <div key={labelText} className="rounded-lg bg-slate-50 p-3">
            <dt className="text-xs font-semibold text-slate-500">{labelText}</dt>
            <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-800">{value || "—"}</dd>
          </div>
        ))}
      </dl>
      <section className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
        <h3 className="font-semibold text-slate-900">Program progress</h3>
        {progressLoading ? <p className="mt-2 text-sm text-slate-500">Loading progress…</p> : progress ? <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[["Progress", `${progress.progress_percentage}%`], ["Batches", String(progress.total_batches)], ["Expected students", String(progress.expected_student_count)], ["Actual students", String(progress.actual_student_count)], ["Sessions", String(progress.total_sessions)], ["Completed sessions", String(progress.completed_sessions)], ["Active batches", String(progress.active_batches)], ["Completed batches", String(progress.completed_batches)]].map(([caption, value]) => <div key={caption} className="rounded-lg bg-white p-3"><p className="text-xs text-slate-500">{caption}</p><p className="mt-1 text-lg font-bold text-slate-900">{value}</p></div>)}
        </div> : <p className="mt-2 text-sm text-slate-500">Progress information is not available.</p>}
      </section>
      <RecordDocumentsPanel module="TRAINING_PROGRAM" recordId={programDetails.id} recordName={programDetails.program_name} />
    </Modal>}

    {batchDetails && <Modal title="Batch details" onClose={() => setBatchDetails(null)}>
      <dl className="grid gap-4 sm:grid-cols-2">
        {[
          ["Batch", batchDetails.batch_name],
          ["Code", batchDetails.batch_code],
          ["Program", programMap.get(batchDetails.training_program_id)?.program_name ?? `Program #${batchDetails.training_program_id}`],
          ["Status", titleCase(batchDetails.batch_status)],
          ["Start date", dateText(batchDetails.start_date)],
          ["End date", dateText(batchDetails.end_date)],
          ["Capacity", String(batchDetails.capacity)],
          ["Expected students", String(batchDetails.expected_student_count ?? 0)],
          ["Actual students", String(batchDetails.actual_student_count ?? 0)],
          ["Location", batchDetails.location],
          ["Remarks", batchDetails.remarks],
        ].map(([labelText, value]) => (
          <div key={labelText} className="rounded-lg bg-slate-50 p-3">
            <dt className="text-xs font-semibold text-slate-500">{labelText}</dt>
            <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-800">{value || "—"}</dd>
          </div>
        ))}
      </dl>
      <RecordDocumentsPanel module="BATCH" recordId={batchDetails.id} recordName={batchDetails.batch_name} />
    </Modal>}

    {showForm && <Modal onClose={() => setShowForm(false)}>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className={label}>Program name *<input required minLength={2} maxLength={200} className={input} value={form.program_name} onChange={e => setForm({...form,program_name:e.target.value})} placeholder="e.g. Applied AI and Machine Learning"/></label>
          <label className={label}>Program code *<input required minLength={2} maxLength={50} pattern="[A-Za-z0-9_-]+" title="Use letters, numbers, hyphens or underscores only." className={input} value={form.program_code} onChange={e => setForm({...form,program_code:e.target.value.toUpperCase()})} placeholder="e.g. AI-2026-01"/></label>
          <label className={label}>Program category<input minLength={2} maxLength={100} className={input} value={form.program_category} onChange={e => setForm({...form,program_category:e.target.value})} placeholder="e.g. Artificial Intelligence"/></label>
          <label className={label}>Institution (optional)<select className={input} value={form.institution_id} onChange={e => setForm({...form,institution_id:e.target.value,school_partnership_id:"",school_partnership_academic_year_id:"",college_engagement_id:""})}><option value="">No institution linked</option>{institutions.map(i => <option key={i.id} value={i.id}>{i.name} · {titleCase(i.institution_type)}</option>)}</select></label>
          {form.institution_id && institutionMap.get(Number(form.institution_id))?.institution_type === "SCHOOL" && <>
            <label className={label}>School partnership<select className={input} value={form.school_partnership_id} onChange={e => setForm({...form,school_partnership_id:e.target.value,school_partnership_academic_year_id:"",college_engagement_id:""})}><option value="">Select partnership</option>{schoolPartnerships.filter(item => item.institution_id === Number(form.institution_id)).map(item => <option key={item.id} value={item.id}>{item.partnership_name}</option>)}</select></label>
            <label className={label}>Partnership academic year<select className={input} value={form.school_partnership_academic_year_id} onChange={e => setForm({...form,school_partnership_academic_year_id:e.target.value,college_engagement_id:""})}><option value="">No academic year linked</option>{schoolAcademicYears.filter(year => year.school_partnership_id === Number(form.school_partnership_id)).map(year => <option key={year.id} value={year.id}>{year.academic_year}</option>)}</select></label>
          </>}
          {form.institution_id && institutionMap.get(Number(form.institution_id))?.institution_type === "COLLEGE" && <label className={label}>College engagement<select className={input} value={form.college_engagement_id} onChange={e => setForm({...form,college_engagement_id:e.target.value,school_partnership_id:"",school_partnership_academic_year_id:""})}><option value="">No engagement linked</option>{collegeEngagements.filter(item => item.institution_id === Number(form.institution_id)).map(item => <option key={item.id} value={item.id}>{item.engagement_name}{item.academic_year ? ` · ${item.academic_year}` : ""}</option>)}</select></label>}
          <label className={label}>Start date<input type="date" className={input} value={form.start_date} onChange={e => setForm({...form,start_date:e.target.value})}/></label>
          <label className={label}>End date<input type="date" min={form.start_date || undefined} className={input} value={form.end_date} onChange={e => setForm({...form,end_date:e.target.value})}/></label>
          {!editing && <label className={label}>Initial status<select className={input} value={form.program_status} onChange={e => setForm({...form,program_status:e.target.value as ProgramStatus})}><option value="DRAFT">Draft</option><option value="ACTIVE">Active</option></select></label>}
        </div>
        <label className={label}>Description<textarea rows={4} maxLength={10000} className={input} value={form.description} onChange={e => setForm({...form,description:e.target.value})} placeholder="Describe objectives, coverage and expected outcomes."/></label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setShowForm(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700">Cancel</button><button disabled={saving || (!!form.end_date && !!form.start_date && form.end_date < form.start_date)} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Saving…" : editing ? "Save changes" : "Create program"}</button></div>
      </form>
    </Modal>}
    {showBatchForm && <Modal onClose={() => setShowBatchForm(false)}>
      <form onSubmit={submitBatch} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className={label}>Training program *<select required className={input} value={batchForm.training_program_id} onChange={event => setBatchForm({...batchForm,training_program_id:event.target.value})}><option value="">Select a program</option>{availablePrograms.map(program => <option key={program.id} value={program.id}>{program.program_name} · {program.program_code}</option>)}{editingBatch && !availablePrograms.some(program => program.id === editingBatch.training_program_id) && <option value={editingBatch.training_program_id}>{programMap.get(editingBatch.training_program_id)?.program_name ?? `Program #${editingBatch.training_program_id}`}</option>}</select></label>
          <label className={label}>Batch name *<input required minLength={2} maxLength={150} className={input} value={batchForm.batch_name} onChange={event => setBatchForm({...batchForm,batch_name:event.target.value})}/></label>
          <label className={label}>Batch code *<input required minLength={2} maxLength={50} pattern="[A-Za-z0-9_-]+" title="Use letters, numbers, hyphens or underscores only." className={input} value={batchForm.batch_code} onChange={event => setBatchForm({...batchForm,batch_code:event.target.value.toUpperCase()})}/></label>
          <label className={label}>Capacity *<input required type="number" min="1" className={input} value={batchForm.capacity} onChange={event => setBatchForm({...batchForm,capacity:event.target.value})}/></label>
          <label className={label}>Expected students<input required type="number" min="0" className={input} value={batchForm.expected_student_count} onChange={event => setBatchForm({...batchForm,expected_student_count:event.target.value})}/></label>
          <label className={label}>Actual students<input required type="number" min="0" max={batchForm.capacity || undefined} className={input} value={batchForm.actual_student_count} onChange={event => setBatchForm({...batchForm,actual_student_count:event.target.value})}/></label>
          <label className={label}>Start date *<input required type="date" className={input} value={batchForm.start_date} onChange={event => setBatchForm({...batchForm,start_date:event.target.value})}/></label>
          <label className={label}>End date<input type="date" min={batchForm.start_date || undefined} className={input} value={batchForm.end_date} onChange={event => setBatchForm({...batchForm,end_date:event.target.value})}/></label>
          <label className={label}>Location<input maxLength={200} minLength={2} className={input} value={batchForm.location} onChange={event => setBatchForm({...batchForm,location:event.target.value})}/></label>
        </div>
        <label className={label}>Remarks<textarea maxLength={10000} rows={3} className={input} value={batchForm.remarks} onChange={event => setBatchForm({...batchForm,remarks:event.target.value})}/></label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setShowBatchForm(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700">Cancel</button><button disabled={batchSaving || !batchForm.training_program_id || (!!batchForm.end_date && batchForm.end_date < batchForm.start_date) || Number(batchForm.actual_student_count) > Number(batchForm.capacity) || Number(batchForm.expected_student_count) < 0 || Number(batchForm.actual_student_count) < 0} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{batchSaving ? "Saving…" : editingBatch ? "Save batch" : "Create batch"}</button></div>
      </form>
    </Modal>}
    {showSessionForm && <Modal onClose={() => setShowSessionForm(false)}>
      <form onSubmit={submitSession} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className={label}>Batch *<select required className={input} value={sessionForm.batch_id} onChange={event => setSessionForm({...sessionForm,batch_id:event.target.value})}><option value="">Select a batch</option>{availableBatches.map(batch => <option key={batch.id} value={batch.id}>{batch.batch_name} · {batch.batch_code}</option>)}{editingSession && !availableBatches.some(batch => batch.id === editingSession.batch_id) && <option value={editingSession.batch_id}>{batchMap.get(editingSession.batch_id)?.batch_name ?? `Batch #${editingSession.batch_id}`}</option>}</select></label>
          <label className={label}>Session title *<input required minLength={2} maxLength={200} className={input} value={sessionForm.session_title} onChange={event => setSessionForm({...sessionForm,session_title:event.target.value})}/></label>
          <label className={label}>Session date *<input required type="date" min={batchMap.get(Number(sessionForm.batch_id))?.start_date.slice(0, 10)} max={batchMap.get(Number(sessionForm.batch_id))?.end_date?.slice(0, 10)} className={input} value={sessionForm.session_date} onChange={event => setSessionForm({...sessionForm,session_date:event.target.value})}/></label>
          <label className={label}>Topic<input minLength={2} maxLength={255} className={input} value={sessionForm.topic} onChange={event => setSessionForm({...sessionForm,topic:event.target.value})}/></label>
          <label className={label}>Start time *<input required type="time" className={input} value={sessionForm.start_time} onChange={event => setSessionForm({...sessionForm,start_time:event.target.value})}/></label>
          <label className={label}>End time *<input required type="time" min={sessionForm.start_time || undefined} className={input} value={sessionForm.end_time} onChange={event => setSessionForm({...sessionForm,end_time:event.target.value})}/></label>
          <label className={label}>Location<input minLength={2} maxLength={200} className={input} value={sessionForm.location} onChange={event => setSessionForm({...sessionForm,location:event.target.value})}/></label>
        </div>
        <p className="text-xs text-slate-500">Duration: {minutesBetween(sessionForm.start_time, sessionForm.end_time) > 0 ? `${minutesBetween(sessionForm.start_time, sessionForm.end_time)} minutes` : "Enter a valid start and end time."}</p>
        <label className={label}>Description<textarea maxLength={10000} rows={3} className={input} value={sessionForm.description} onChange={event => setSessionForm({...sessionForm,description:event.target.value})}/></label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setShowSessionForm(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700">Cancel</button><button disabled={sessionSaving || !sessionForm.batch_id || minutesBetween(sessionForm.start_time, sessionForm.end_time) <= 0} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{sessionSaving ? "Saving…" : editingSession ? "Save session" : "Schedule session"}</button></div>
      </form>
    </Modal>}
    {attendanceSession && <Modal title={`Attendance · ${attendanceSession.session_title}`} onClose={() => !attendanceSaving && setAttendanceSession(null)}>
      <form onSubmit={submitAttendance} className="space-y-4">
        <p className="text-sm text-slate-500">Record student participation for {dateText(attendanceSession.session_date)}.</p>
        <div className="grid gap-4 sm:grid-cols-3">
          <label className={label}>Enrolled students *<input required type="number" min="0" className={input} value={attendanceForm.enrolled_count} onChange={event => setAttendanceForm({...attendanceForm,enrolled_count:event.target.value})}/></label>
          <label className={label}>Present *<input required type="number" min="0" className={input} value={attendanceForm.present_count} onChange={event => setAttendanceForm({...attendanceForm,present_count:event.target.value})}/></label>
          <label className={label}>Absent *<input required type="number" min="0" className={input} value={attendanceForm.absent_count} onChange={event => setAttendanceForm({...attendanceForm,absent_count:event.target.value})}/></label>
        </div>
        <p className="text-xs text-slate-500">Present + absent must equal enrolled students.</p>
        <label className={label}>Remarks<textarea rows={3} maxLength={5000} className={input} value={attendanceForm.remarks} onChange={event => setAttendanceForm({...attendanceForm,remarks:event.target.value})}/></label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={() => setAttendanceSession(null)} disabled={attendanceSaving} className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700">Cancel</button><button disabled={attendanceSaving || !attendanceForm.enrolled_count || Number(attendanceForm.present_count) + Number(attendanceForm.absent_count) !== Number(attendanceForm.enrolled_count)} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{attendanceSaving ? "Saving…" : "Save attendance"}</button></div>
      </form>
    </Modal>}
  </div>;
}
