import RecordDocumentsPanel from "../components/documents/RecordDocumentsPanel";
import LeadImportPanel from "../components/leads/LeadImportPanel";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import {
  AlertCircle, CalendarDays, CheckCircle2, Clock3, Filter, Plus, RefreshCw,
  Search, UserRound, X, Pencil, Phone, Mail, Building2, ArrowRightLeft, Eye,
  Activity,
} from "lucide-react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";

type LeadStatus = "NEW" | "CONTACTED" | "QUALIFIED" | "PROPOSAL" | "CONVERTED" | "LOST";
type Category = "SCHOOL" | "COLLEGE";
type Priority = "LOW" | "MEDIUM" | "HIGH";

interface InstitutionOption {
  id: number;
  name: string;
  institution_type: Category;
  city: string | null;
  status?: string | null;
  is_active: boolean;
  archived_at?: string | null;
}
interface InstitutionListResponse { institutions: InstitutionOption[]; }
interface ContactOption {
  id: number;
  full_name: string;
  designation: string | null;
  phone: string | null;
  email: string | null;
  archived_at?: string | null;
}
interface ContactListResponse { contacts: ContactOption[]; }
interface AssignableUser { id: number; full_name: string; role: string; }
interface AssignableUserListResponse { users: AssignableUser[]; }

interface Lead {
  id: number;
  lead_name: string;
  institution_id: number | null;
  institution_name: string | null;
  institution_category: Category;
  contact_person: string | null;
  contact_number: string | null;
  email: string | null;
  lead_source: string | null;
  lead_status: LeadStatus;
  assigned_employee_id: number | null;
  priority: Priority;
  expected_opportunity: string | null;
  expected_collaboration_date: string | null;
  last_contact_date: string | null;
  next_follow_up_date: string | null;
  conversion_date: string | null;
  lost_reason: string | null;
  remarks: string | null;
  created_by_id: number | null;
  created_at: string;
  updated_at: string;
}
interface LeadListResponse { total: number; skip: number; limit: number; leads: Lead[]; }
interface FollowUp {
  id: number; lead_id: number | null; institution_id?: number | null;
  interaction_type: string; interaction_date: string;
  notes: string | null; outcome: string | null; next_follow_up_date: string | null;
  follow_up_status: "SCHEDULED" | "COMPLETED" | "CANCELLED"; assigned_user_id: number | null;
}
interface FollowUpListResponse { total: number; follow_ups: FollowUp[]; }
interface AuditActivity {
  id: number;
  actor_id: number | null;
  action: string;
  module_name: string;
  entity_type: string;
  entity_id: string | null;
  description: string | null;
  created_at: string;
}
interface AuditActivityListResponse { total: number; records: AuditActivity[]; }
interface LeadFormState {
  lead_name: string; institution_id: string; institution_name: string; institution_category: Category;
  contact_person: string; contact_number: string; email: string; lead_source: string;
  priority: Priority; expected_opportunity: string; expected_collaboration_date: string;
  next_follow_up_date: string; remarks: string; assigned_employee_id: string;
}
interface FollowUpFormState {
  interaction_type: string;
  interaction_date: string;
  notes: string;
  outcome: string;
  next_follow_up_date: string;
  assigned_user_id: string;
}

const CRM_TIME_ZONE = "Asia/Kolkata";
const CRM_DATE_TIME_FORMATTER = new Intl.DateTimeFormat("en-CA", {
  timeZone: CRM_TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function crmDateTimeLocal(value: Date | string) {
  const parts = Object.fromEntries(
    CRM_DATE_TIME_FORMATTER.formatToParts(new Date(value))
      .filter(part => part.type !== "literal")
      .map(part => [part.type, part.value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

function crmToday() {
  return crmDateTimeLocal(new Date()).slice(0, 10);
}

function crmDateTimeToIso(value: string) {
  const parsed = new Date(`${value}:00+05:30`);
  if (Number.isNaN(parsed.getTime())) {
    throw new Error("Enter a valid India Standard Time date and time.");
  }
  return parsed.toISOString();
}

function createFollowUpFormState(
  assignedUserId: number | null = null,
): FollowUpFormState {
  return {
    interaction_type: "PHONE_CALL",
    interaction_date: crmDateTimeLocal(new Date()),
    notes: "",
    outcome: "",
    next_follow_up_date: "",
    assigned_user_id: assignedUserId?.toString() ?? "",
  };
}

const emptyForm: LeadFormState = {
  lead_name: "", institution_id: "", institution_name: "", institution_category: "SCHOOL",
  contact_person: "", contact_number: "", email: "", lead_source: "", priority: "MEDIUM",
  expected_opportunity: "", expected_collaboration_date: "", next_follow_up_date: "",
  remarks: "", assigned_employee_id: "",
};
const statuses: LeadStatus[] = ["NEW", "CONTACTED", "QUALIFIED", "PROPOSAL", "CONVERTED", "LOST"];
const interactionTypes = ["PHONE_CALL", "EMAIL", "MEETING", "SCHOOL_VISIT", "COLLEGE_VISIT", "DEMONSTRATION", "EXHIBITION", "OTHER"];
const statusLabels: Record<LeadStatus, string> = {
  NEW: "New",
  CONTACTED: "Contacted",
  QUALIFIED: "Qualified",
  PROPOSAL: "Proposal",
  CONVERTED: "Converted",
  LOST: "Lost",
};

function messageFrom(error: unknown, fallback: string) {
  const response = error as { response?: { data?: { detail?: unknown } } };
  const detail = response.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}
function dateLabel(value: string | null) {
  if (!value) return "—";
  const parsed = new Date(`${value.slice(0, 10)}T00:00:00+05:30`);
  return Number.isNaN(parsed.getTime())
    ? value
    : new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeZone: CRM_TIME_ZONE,
    }).format(parsed);
}
function followUpDateTime(value: string) {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime())
    ? value
    : new Intl.DateTimeFormat(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: CRM_TIME_ZONE,
    }).format(parsed);
}
function summarizeFollowUps(followUps: FollowUp[]) {
  const scheduled = followUps
    .filter(item => item.follow_up_status === "SCHEDULED" && item.next_follow_up_date)
    .sort((a, b) => new Date(a.next_follow_up_date!).getTime() - new Date(b.next_follow_up_date!).getTime());
  const now = Date.now();
  const today = crmToday();
  const overdue = scheduled.filter(item => new Date(item.next_follow_up_date!).getTime() < now);
  const upcoming = scheduled.filter(item => new Date(item.next_follow_up_date!).getTime() >= now);
  const dueToday = scheduled.filter(
    item => crmDateTimeLocal(item.next_follow_up_date!).slice(0, 10) === today,
  );
  return {
    overdue,
    upcoming,
    dueToday,
    next: upcoming[0] ?? overdue[overdue.length - 1] ?? null,
  };
}
function StatusBadge({ status }: { status: LeadStatus }) {
  const styles: Record<LeadStatus, string> = {
    NEW: "bg-sky-50 text-sky-700", CONTACTED: "bg-indigo-50 text-indigo-700",
    QUALIFIED: "bg-violet-50 text-violet-700", PROPOSAL: "bg-amber-50 text-amber-700",
    CONVERTED: "bg-green-50 text-green-700", LOST: "bg-red-50 text-red-700",
  };
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${styles[status]}`}>{status.replace("_", " ")}</span>;
}
function Field({ label, children, required = false }: { label: string; children: React.ReactNode; required?: boolean }) {
  return <label className="block"><span className="mb-1.5 block text-xs font-semibold text-slate-600">{label}{required && <span className="text-red-500"> *</span>}</span>{children}</label>;
}
const inputClass = "h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100";

export default function Leads() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();
  const role = user?.role?.toUpperCase() ?? "";
  const canWrite = ["ADMIN", "MANAGEMENT", "EMPLOYEE"].includes(role);
  const canImport = ["ADMIN", "MANAGEMENT", "EMPLOYEE", "REGIONAL_MANAGER"].includes(role);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [priorityFilter, setPriorityFilter] = useState("ALL");
  const [assignedEmployeeFilter, setAssignedEmployeeFilter] = useState("ALL");
  const [leadSourceFilter, setLeadSourceFilter] = useState("");
  const [createdFromFilter, setCreatedFromFilter] = useState("");
  const [createdToFilter, setCreatedToFilter] = useState("");
  const [nextFollowUpFromFilter, setNextFollowUpFromFilter] = useState("");
  const [nextFollowUpToFilter, setNextFollowUpToFilter] = useState("");
  const [sortBy, setSortBy] = useState<"NEWEST" | "OLDEST" | "NAME" | "PRIORITY">("NEWEST");
  const [leadPage, setLeadPage] = useState(0);
  const [followUpStatusFilter, setFollowUpStatusFilter] = useState("ALL");
  const [followUpDueFilter, setFollowUpDueFilter] = useState("ALL");
  const [viewMode, setViewMode] = useState<"list" | "pipeline">("list");
  const [pipelineFollowUps, setPipelineFollowUps] = useState<FollowUp[]>([]);
  const [pipelineFollowUpsLoading, setPipelineFollowUpsLoading] = useState(false);
  const [pipelineFollowUpsError, setPipelineFollowUpsError] = useState("");
  const [pipelineRefreshKey, setPipelineRefreshKey] = useState(0);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Lead | null>(null);
  const [form, setForm] = useState<LeadFormState>(emptyForm);
  const [institutions, setInstitutions] = useState<InstitutionOption[]>([]);
  const [institutionsLoading, setInstitutionsLoading] = useState(false);
  const [institutionsError, setInstitutionsError] = useState("");
  const [contacts, setContacts] = useState<ContactOption[]>([]);
  const [contactsLoading, setContactsLoading] = useState(false);
  const [contactsError, setContactsError] = useState("");
  const [selectedContactId, setSelectedContactId] = useState("");
  const [employees, setEmployees] = useState<AssignableUser[]>([]);
  const [employeesLoading, setEmployeesLoading] = useState(false);
  const [employeesError, setEmployeesError] = useState("");
  const [saving, setSaving] = useState(false);
  const [statusLead, setStatusLead] = useState<Lead | null>(null);
  const [nextStatus, setNextStatus] = useState<LeadStatus>("CONTACTED");
  const [lostReason, setLostReason] = useState("");
  const [statusSaving, setStatusSaving] = useState(false);
  const [savingStatusLeadId, setSavingStatusLeadId] = useState<number | null>(null);
  const [dragLeadId, setDragLeadId] = useState<number | null>(null);
  const [dragOverStatus, setDragOverStatus] = useState<LeadStatus | null>(null);
  const [followLead, setFollowLead] = useState<Lead | null>(null);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [followLoading, setFollowLoading] = useState(false);
  const [linkedFollowUp, setLinkedFollowUp] = useState<FollowUp | null>(null);
  const [linkedFollowUpLoading, setLinkedFollowUpLoading] = useState(false);
  const [linkedFollowUpError, setLinkedFollowUpError] = useState("");
  const [followFormOpen, setFollowFormOpen] = useState(false);
  const [editingFollowUpId, setEditingFollowUpId] = useState<number | null>(null);
  const [followSaving, setFollowSaving] = useState(false);
  const [followForm, setFollowForm] = useState<FollowUpFormState>(
    () => createFollowUpFormState(),
  );
  const [assignmentLead, setAssignmentLead] = useState<Lead | null>(null);
  const [assignmentUserId, setAssignmentUserId] = useState("");
  const [assignmentSaving, setAssignmentSaving] = useState(false);
  const [conversionLead, setConversionLead] = useState<Lead | null>(null);
  const [conversionSaving, setConversionSaving] = useState(false);
  const [conversionForm, setConversionForm] = useState({
    institution_id: "", institution_name: "", institution_category: "SCHOOL" as Category,
    city: "", address: "", state: "", pincode: "",
    conversion_date: crmToday(),
    start_date: crmToday(), end_date: "",
    collaboration_name: "", academic_year: "2026-2027", engagement_type: "WORKSHOP",
    description: "", remarks: "",
  });
  const [success, setSuccess] = useState("");
  const [detailLead, setDetailLead] = useState<Lead | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [detailFollowUps, setDetailFollowUps] = useState<FollowUp[]>([]);
  const [detailFollowLoading, setDetailFollowLoading] = useState(false);
  const [detailFollowError, setDetailFollowError] = useState("");
  const [detailActivities, setDetailActivities] = useState<AuditActivity[]>([]);
  const [detailActivityLoading, setDetailActivityLoading] = useState(false);
  const [detailActivityError, setDetailActivityError] = useState("");
  const detailRequestId = useRef(0);
  const leadsRequestId = useRef(0);
  const handledLeadDeepLink = useRef<string | null>(null);
  const handledFollowUpDeepLink = useRef<string | null>(null);
  const canViewAudit = ["ADMIN", "MANAGEMENT"].includes(role);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      if (!active) return;
      setInstitutionsLoading(true);
      setInstitutionsError("");
      try {
        const response = await api.get<InstitutionListResponse>("/institutions/", { params: { skip: 0, limit: 500 } });
        if (!active) return;
        setInstitutions((response.data.institutions ?? []).filter(institution =>
          institution.is_active && !institution.archived_at && institution.status !== "ARCHIVED"
        ));
      } catch (err) {
        if (active) setInstitutionsError(messageFrom(err, "Unable to load institutions."));
      } finally {
        if (active) setInstitutionsLoading(false);
      }
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      if (!active) return;
      setEmployeesLoading(true);
      setEmployeesError("");
      try {
        const response = await api.get<AssignableUserListResponse>("/leads/assignable-users");
        if (active) setEmployees(response.data.users ?? []);
      } catch (err) {
        if (active) setEmployeesError(messageFrom(err, "Unable to load assignable employees."));
      } finally {
        if (active) setEmployeesLoading(false);
      }
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!formOpen || !form.institution_id) return;

    let active = true;
    const institutionId = form.institution_id;
    void Promise.resolve().then(async () => {
      if (!active) return;
      setContactsLoading(true);
      setContactsError("");
      try {
        const response = await api.get<ContactListResponse>(`/institutions/${institutionId}/contacts`);
        if (!active) return;
        const availableContacts = (response.data.contacts ?? []).filter(contact => !contact.archived_at);
        setContacts(availableContacts);
        const matchingContact = editing?.institution_id === Number(institutionId)
          ? availableContacts.find(contact =>
            contact.full_name === editing.contact_person &&
            (!editing.contact_number || contact.phone === editing.contact_number) &&
            (!editing.email || contact.email === editing.email)
          )
          : undefined;
        if (matchingContact) setSelectedContactId(String(matchingContact.id));
      } catch (err) {
        if (active) setContactsError(messageFrom(err, "Unable to load institution contacts."));
      } finally {
        if (active) setContactsLoading(false);
      }
    });
    return () => { active = false; };
  }, [formOpen, form.institution_id, editing]);

  const fetchLeads = useCallback(async () => {
    const requestId = ++leadsRequestId.current;
    setLoading(true); setError("");
    try {
      const loadedLeads: Lead[] = [];
      let totalCount = Number.POSITIVE_INFINITY;
      while (loadedLeads.length < totalCount) {
        if (requestId !== leadsRequestId.current) return;
        const response = await api.get<LeadListResponse>("/leads/", {
          params: {
            skip: loadedLeads.length, limit: 200, search: search.trim() || undefined,
            lead_status: statusFilter === "ALL" ? undefined : statusFilter,
            institution_category: categoryFilter === "ALL" ? undefined : categoryFilter,
            priority: priorityFilter === "ALL" ? undefined : priorityFilter,
            assigned_employee_id: assignedEmployeeFilter !== "ALL" && assignedEmployeeFilter !== "UNASSIGNED"
              ? Number(assignedEmployeeFilter)
              : undefined,
            lead_source: leadSourceFilter.trim() || undefined,
            created_from: createdFromFilter || undefined,
            created_to: createdToFilter || undefined,
            next_follow_up_from: nextFollowUpFromFilter || undefined,
            next_follow_up_to: nextFollowUpToFilter || undefined,
          },
        });
        const page = response.data.leads ?? [];
        loadedLeads.push(...page);
        totalCount = response.data.total;
        if (page.length === 0) break;
      }
      if (requestId !== leadsRequestId.current) return;
      setLeads(loadedLeads);
      setTotal(Number.isFinite(totalCount) ? totalCount : loadedLeads.length);
      setLeadPage(0);
    } catch (err) {
      if (requestId === leadsRequestId.current) setError(messageFrom(err, "Unable to load leads. Please try again."));
    } finally {
      if (requestId === leadsRequestId.current) setLoading(false);
    }
  }, [
    search,
    statusFilter,
    categoryFilter,
    priorityFilter,
    assignedEmployeeFilter,
    leadSourceFilter,
    createdFromFilter,
    createdToFilter,
    nextFollowUpFromFilter,
    nextFollowUpToFilter,
  ]);

  useEffect(() => {
    void Promise.resolve().then(() => fetchLeads());
  }, [fetchLeads]);

  const shouldLoadPipelineFollowUps = viewMode === "pipeline" ||
    followUpStatusFilter !== "ALL" || followUpDueFilter !== "ALL";
  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      if (!active) return;
      if (!shouldLoadPipelineFollowUps) {
        setPipelineFollowUpsLoading(false);
        return;
      }
      setPipelineFollowUpsLoading(true);
      setPipelineFollowUpsError("");
      try {
        const history: FollowUp[] = [];
        let totalCount = Number.POSITIVE_INFINITY;
        while (history.length < totalCount) {
          if (!active) return;
          const response = await api.get<FollowUpListResponse>("/follow-ups/", {
            params: { skip: history.length, limit: 500 },
          });
          const page = response.data.follow_ups ?? [];
          history.push(...page);
          totalCount = response.data.total;
          if (page.length === 0) break;
        }
        if (active) setPipelineFollowUps(history);
      } catch (err) {
        if (active) setPipelineFollowUpsError(messageFrom(err, "Unable to load follow-up records for the pipeline."));
      } finally {
        if (active) setPipelineFollowUpsLoading(false);
      }
    });
    return () => { active = false; };
  }, [shouldLoadPipelineFollowUps, pipelineRefreshKey]);

  const followUpsByLead = useMemo(() => {
    const grouped = new Map<number, FollowUp[]>();
    for (const followUp of pipelineFollowUps) {
      if (followUp.lead_id === null) continue;
      const current = grouped.get(followUp.lead_id) ?? [];
      current.push(followUp);
      grouped.set(followUp.lead_id, current);
    }
    return grouped;
  }, [pipelineFollowUps]);

  const visibleLeads = useMemo(() => leads.filter(lead => {
    if (assignedEmployeeFilter === "UNASSIGNED" && lead.assigned_employee_id !== null) return false;
    const followUps = followUpsByLead.get(lead.id) ?? [];
    if (followUpStatusFilter !== "ALL" &&
      !followUps.some(item => item.follow_up_status === followUpStatusFilter)) return false;
    if (followUpDueFilter !== "ALL") {
      const summary = summarizeFollowUps(followUps);
      if (followUpDueFilter === "OVERDUE" && summary.overdue.length === 0) return false;
      if (followUpDueFilter === "UPCOMING" && summary.upcoming.length === 0) return false;
      if (followUpDueFilter === "DUE_TODAY" && summary.dueToday.length === 0) return false;
    }
    return true;
  }), [leads, assignedEmployeeFilter, followUpStatusFilter, followUpDueFilter, followUpsByLead]);
  const sortedVisibleLeads = useMemo(() => {
    const priorityRank: Record<Priority, number> = { HIGH: 0, MEDIUM: 1, LOW: 2 };
    return [...visibleLeads].sort((a, b) => {
      if (sortBy === "NAME") return a.lead_name.localeCompare(b.lead_name) || a.id - b.id;
      if (sortBy === "PRIORITY") {
        return priorityRank[a.priority] - priorityRank[b.priority] ||
          new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
      }
      const direction = sortBy === "OLDEST" ? 1 : -1;
      return direction * (
        new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
      ) || a.id - b.id;
    });
  }, [visibleLeads, sortBy]);
  const leadPageSize = 25;
  const leadPageCount = Math.max(1, Math.ceil(sortedVisibleLeads.length / leadPageSize));
  const pageLeads = sortedVisibleLeads.slice(
    leadPage * leadPageSize,
    (leadPage + 1) * leadPageSize,
  );
  const followUpFiltersUnavailable = shouldLoadPipelineFollowUps &&
    Boolean(pipelineFollowUpsError) &&
    (followUpStatusFilter !== "ALL" || followUpDueFilter !== "ALL");

  const stats = useMemo(() => ({
    total,
    open: leads.filter(x => !["CONVERTED", "LOST"].includes(x.lead_status)).length,
    qualified: leads.filter(x => ["QUALIFIED", "PROPOSAL"].includes(x.lead_status)).length,
    converted: leads.filter(x => x.lead_status === "CONVERTED").length,
  }), [leads, total]);

  const openCreate = () => { setEditing(null); setContacts([]); setContactsError(""); setSelectedContactId(""); setForm(emptyForm); setFormOpen(true); };
  const openEdit = (lead: Lead) => {
    setEditing(lead);
    setContacts([]);
    setContactsError("");
    setSelectedContactId("");
    setForm({
      lead_name: lead.lead_name, institution_id: lead.institution_id?.toString() ?? "",
      institution_name: lead.institution_name ?? "", institution_category: lead.institution_category,
      contact_person: lead.contact_person ?? "", contact_number: lead.contact_number ?? "",
      email: lead.email ?? "", lead_source: lead.lead_source ?? "", priority: lead.priority,
      expected_opportunity: lead.expected_opportunity ?? "",
      expected_collaboration_date: lead.expected_collaboration_date ?? "",
      next_follow_up_date: lead.next_follow_up_date ?? "", remarks: lead.remarks ?? "",
      assigned_employee_id: lead.assigned_employee_id?.toString() ?? "",
    });
    setFormOpen(true);
  };

  const saveLead = async (event: FormEvent) => {
    event.preventDefault(); setSaving(true); setError("");
    const payload: Record<string, unknown> = {
      lead_name: form.lead_name.trim(),
      institution_id: form.institution_id ? Number(form.institution_id) : null,
      institution_name: form.institution_id ? null : (form.institution_name.trim() || null),
      institution_category: form.institution_category,
      contact_person: form.contact_person.trim() || null,
      contact_number: form.contact_number.trim() || null,
      email: form.email.trim() || null, lead_source: form.lead_source.trim() || null,
      priority: form.priority, expected_opportunity: form.expected_opportunity.trim() || null,
      expected_collaboration_date: form.expected_collaboration_date || null,
      next_follow_up_date: form.next_follow_up_date || null,
      remarks: form.remarks.trim() || null,
    };
    if (form.assigned_employee_id) payload.assigned_employee_id = Number(form.assigned_employee_id);
    else if (editing) payload.assigned_employee_id = null;
    try {
      if (editing) await api.put(`/leads/${editing.id}`, payload);
      else await api.post("/leads/", payload);
      setFormOpen(false); setEditing(null); await fetchLeads();
    } catch (err) { setError(messageFrom(err, "Unable to save lead. Check the entered information.")); }
    finally { setSaving(false); }
  };

  const changeStatus = async (event: FormEvent) => {
    event.preventDefault(); if (!statusLead) return;
    setStatusSaving(true);
    try {
      await api.patch(`/leads/${statusLead.id}/status`, {
        lead_status: nextStatus, lost_reason: nextStatus === "LOST" ? lostReason.trim() : null,
      });
      setStatusLead(null); setLostReason(""); await fetchLeads();
    } catch (err) { setError(messageFrom(err, "Unable to update lead status.")); }
    finally { setStatusSaving(false); }
  };

  const assignLead = async (event: FormEvent) => {
    event.preventDefault();
    if (!assignmentLead) return;
    const id = Number(assignmentUserId);
    if (!employees.some(employee => employee.id === id)) {
      setError("Select an employee from the available users.");
      return;
    }
    setAssignmentSaving(true);
    try {
      await api.patch(`/leads/${assignmentLead.id}/assign/${id}`);
      setAssignmentLead(null);
      setAssignmentUserId("");
      setSuccess(`Lead #${assignmentLead.id} assignment updated.`);
      await fetchLeads();
    } catch (err) {
      setError(messageFrom(err, "Unable to assign lead. Verify that the user is an active employee."));
    } finally {
      setAssignmentSaving(false);
    }
  };

  const openConversion = (lead: Lead) => {
    setConversionLead(lead);
    setConversionForm({
      institution_id: lead.institution_id?.toString() ?? "",
      institution_name: lead.institution_name ?? "",
      institution_category: lead.institution_category,
      city: "", address: "", state: "", pincode: "",
      conversion_date: crmToday(),
      start_date: crmToday(), end_date: "",
      collaboration_name: lead.institution_category === "SCHOOL" ? `${lead.institution_name || lead.lead_name} Partnership` : `${lead.institution_name || lead.lead_name} Engagement`,
      academic_year: "2026-2027", engagement_type: "WORKSHOP",
      description: lead.expected_opportunity ?? "", remarks: "",
    });
  };

  const institutionsForCategory = (category: Category) =>
    institutions.filter(institution => institution.institution_type === category);

  const convertLead = async (event: FormEvent) => {
    event.preventDefault();
    if (!conversionLead) return;
    if (!conversionForm.institution_id && !conversionForm.institution_name.trim()) {
      setError("Select an existing institution ID or enter an institution name.");
      return;
    }
    setConversionSaving(true);
    setError("");
    try {
      const payload: Record<string, unknown> = {
        institution_category: conversionForm.institution_category,
        conversion_date: conversionForm.conversion_date,
        start_date: conversionForm.start_date,
        end_date: conversionForm.end_date || null,
        collaboration_name: conversionForm.collaboration_name.trim(),
        academic_year: conversionForm.academic_year.trim(),
        description: conversionForm.description.trim() || null,
        remarks: conversionForm.remarks.trim() || null,
      };
      if (conversionForm.institution_id) {
        payload.institution_id = Number(conversionForm.institution_id);
      } else {
        payload.institution_name = conversionForm.institution_name.trim();
        payload.city = conversionForm.city.trim() || null;
        payload.address = conversionForm.address.trim() || null;
        payload.state = conversionForm.state.trim() || null;
        payload.pincode = conversionForm.pincode.trim() || null;
      }
      if (conversionForm.institution_category === "COLLEGE") {
        payload.engagement_type = conversionForm.engagement_type;
      }
      const result = await api.post(`/leads/${conversionLead.id}/convert`, payload);
      const collaborationLabel = result.data?.collaboration_type === "SchoolPartnership" ? "school partnership" : "college engagement";
      setConversionLead(null);
      setSuccess(`Lead #${conversionLead.id} converted successfully into a ${collaborationLabel}.`);
      await fetchLeads();
    } catch (err) {
      setError(messageFrom(err, "Unable to convert lead. The conversion was not completed."));
    } finally {
      setConversionSaving(false);
    }
  };

  const openFollowUps = async (lead: Lead) => {
    setFollowLead(lead); setFollowLoading(true); setFollowUps([]);
    setFollowFormOpen(false); setEditingFollowUpId(null);
    setFollowForm(createFollowUpFormState(lead.assigned_employee_id));
    try {
      const history: FollowUp[] = [];
      let totalCount = Number.POSITIVE_INFINITY;
      while (history.length < totalCount) {
        const response = await api.get<FollowUpListResponse>("/follow-ups/", {
          params: { lead_id: lead.id, skip: history.length, limit: 500 },
        });
        const page = response.data.follow_ups ?? [];
        history.push(...page);
        totalCount = response.data.total;
        if (page.length === 0) break;
      }
      setFollowUps(history);
    } catch (err) { setError(messageFrom(err, "Unable to load follow-ups.")); }
    finally { setFollowLoading(false); }
  };

  const editFollowUp = (item: FollowUp) => {
    setEditingFollowUpId(item.id);
    setFollowForm({
      interaction_type: item.interaction_type,
      interaction_date: crmDateTimeLocal(item.interaction_date),
      notes: item.notes ?? "",
      outcome: item.outcome ?? "",
      next_follow_up_date: item.next_follow_up_date
        ? crmDateTimeLocal(item.next_follow_up_date)
        : "",
      assigned_user_id: item.assigned_user_id?.toString() ?? "",
    });
    setFollowFormOpen(true);
  };

  const openLeadDetails = useCallback(async (lead: Lead) => {
    const requestId = ++detailRequestId.current;
    setDetailLead(lead);
    setDetailLoading(true);
    setDetailError("");
    setDetailFollowUps([]);
    setDetailFollowLoading(true);
    setDetailFollowError("");
    setDetailActivities([]);
    setDetailActivityLoading(canViewAudit);
    setDetailActivityError("");

    const fetchFollowUpHistory = async () => {
      const history: FollowUp[] = [];
      let totalCount = Number.POSITIVE_INFINITY;
      while (history.length < totalCount) {
        const response = await api.get<FollowUpListResponse>("/follow-ups/", {
          params: { lead_id: lead.id, skip: history.length, limit: 500 },
        });
        const page = response.data.follow_ups ?? [];
        history.push(...page);
        totalCount = response.data.total;
        if (page.length === 0) break;
      }
      return history;
    };
    const fetchActivityHistory = async () => {
      const history: AuditActivity[] = [];
      let totalCount = Number.POSITIVE_INFINITY;
      while (history.length < totalCount) {
        const response = await api.get<AuditActivityListResponse>(`/audit/entity/Lead/${lead.id}`, {
          params: { skip: history.length, limit: 200 },
        });
        const page = response.data.records ?? [];
        history.push(...page);
        totalCount = response.data.total;
        if (page.length === 0) break;
      }
      return history;
    };
    const requests = [
      api.get<Lead>(`/leads/${lead.id}`).then(response => response.data),
      fetchFollowUpHistory(),
      canViewAudit ? fetchActivityHistory() : Promise.resolve(null),
    ] as const;
    const [leadResult, followUpsResult, activitiesResult] = await Promise.allSettled(requests);
    if (requestId !== detailRequestId.current) return;

    if (leadResult.status === "fulfilled") setDetailLead(leadResult.value);
    else setDetailError(messageFrom(leadResult.reason, "Unable to load lead details."));
    setDetailLoading(false);

    if (followUpsResult.status === "fulfilled") setDetailFollowUps(followUpsResult.value);
    else setDetailFollowError(messageFrom(followUpsResult.reason, "Unable to load follow-up history."));
    setDetailFollowLoading(false);

    if (canViewAudit) {
      if (activitiesResult.status === "fulfilled" && activitiesResult.value) {
        setDetailActivities(activitiesResult.value);
      } else if (activitiesResult.status === "rejected") {
        setDetailActivityError(messageFrom(activitiesResult.reason, "Unable to load activity history."));
      }
      setDetailActivityLoading(false);
    }
  }, [canViewAudit]);

  useEffect(() => {
    const leadId = searchParams.get("leadId");
    if (!leadId) {
      handledLeadDeepLink.current = null;
      return;
    }
    if (loading || handledLeadDeepLink.current === leadId) return;

    const lead = leads.find((item) => item.id === Number(leadId));
    if (!lead) return;

    handledLeadDeepLink.current = leadId;
    void Promise.resolve().then(() => {
      void openLeadDetails(lead);
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete("leadId");
      setSearchParams(nextParams, { replace: true });
    });
  }, [leads, loading, openLeadDetails, searchParams, setSearchParams]);

  useEffect(() => {
    const followUpId = searchParams.get("followUpId");
    if (!followUpId) {
      handledFollowUpDeepLink.current = null;
      return;
    }
    if (!/^[1-9]\d*$/.test(followUpId) || handledFollowUpDeepLink.current === followUpId) {
      return;
    }

    handledFollowUpDeepLink.current = followUpId;
    let active = true;
    setLinkedFollowUp(null);
    setLinkedFollowUpError("");
    setLinkedFollowUpLoading(true);
    void api.get<FollowUp>(`/follow-ups/${followUpId}`)
      .then(response => {
        if (active) setLinkedFollowUp(response.data);
      })
      .catch(error => {
        if (active) setLinkedFollowUpError(messageFrom(error, "Unable to load this follow-up."));
      })
      .finally(() => {
        if (!active) return;
        setLinkedFollowUpLoading(false);
        const nextParams = new URLSearchParams(searchParams);
        nextParams.delete("followUpId");
        setSearchParams(nextParams, { replace: true });
      });

    return () => { active = false; };
  }, [searchParams, setSearchParams]);

  const closeLinkedFollowUp = () => {
    setLinkedFollowUp(null);
    setLinkedFollowUpError("");
    setLinkedFollowUpLoading(false);
    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("followUpId");
    setSearchParams(nextParams, { replace: true });
  };

  const closeLeadDetails = () => {
    detailRequestId.current += 1;
    setDetailLead(null);
  };

  const createFollowUp = async (event: FormEvent) => {
    event.preventDefault(); if (!followLead) return;
    setFollowSaving(true);
    try {
      const payload = {
        lead_id: followLead.id, interaction_type: followForm.interaction_type,
        assigned_user_id: followForm.assigned_user_id
          ? Number(followForm.assigned_user_id)
          : null,
        interaction_date: crmDateTimeToIso(followForm.interaction_date),
        notes: followForm.notes.trim() || null, outcome: followForm.outcome.trim() || null,
        next_follow_up_date: followForm.next_follow_up_date
          ? crmDateTimeToIso(followForm.next_follow_up_date)
          : null,
        follow_up_status: "SCHEDULED",
      };
      if (editingFollowUpId !== null) {
        await api.put(`/follow-ups/${editingFollowUpId}`, payload);
      } else {
        await api.post("/follow-ups/", payload);
      }
      setFollowFormOpen(false);
      setEditingFollowUpId(null);
      setPipelineRefreshKey(value => value + 1);
      await openFollowUps(followLead);
      await fetchLeads();
    } catch (err) { setError(messageFrom(err, "Unable to save follow-up.")); }
    finally { setFollowSaving(false); }
  };
  const updateFollowStatus = async (item: FollowUp, status: "COMPLETED" | "CANCELLED") => {
    let outcome: string | null = null;
    if (status === "COMPLETED") {
      outcome = window.prompt("Enter the outcome for this completed follow-up:");
      if (!outcome?.trim()) { setError("An outcome is required to complete a follow-up."); return; }
    }
    try {
      await api.patch(`/follow-ups/${item.id}/status`, { follow_up_status: status, outcome });
      setPipelineRefreshKey(value => value + 1);
      if (followLead) await openFollowUps(followLead);
    } catch (err) { setError(messageFrom(err, "Unable to update follow-up.")); }
  };

  const availableTransitions: Record<LeadStatus, LeadStatus[]> = {
    NEW: ["CONTACTED", "LOST"], CONTACTED: ["QUALIFIED", "LOST"],
    QUALIFIED: ["PROPOSAL", "LOST"], PROPOSAL: ["LOST"],
    CONVERTED: [], LOST: ["NEW"],
  };

  const moveLead = async (lead: Lead, targetStatus: LeadStatus) => {
    if (!canWrite || targetStatus === lead.lead_status) return;
    if (targetStatus === "CONVERTED") {
      setError("Use the Convert workflow to convert a lead.");
      return;
    }
    if (!availableTransitions[lead.lead_status].includes(targetStatus)) {
      setError(`Moving a ${statusLabels[lead.lead_status]} lead to ${statusLabels[targetStatus]} is not permitted.`);
      return;
    }
    if (targetStatus === "LOST") {
      setStatusLead(lead);
      setNextStatus("LOST");
      setLostReason("");
      return;
    }

    const previousStatus = lead.lead_status;
    setSavingStatusLeadId(lead.id);
    setError("");
    setLeads(current => current.map(item => item.id === lead.id ? { ...item, lead_status: targetStatus } : item));
    try {
      await api.patch(`/leads/${lead.id}/status`, { lead_status: targetStatus, lost_reason: null });
      setSuccess(`Lead #${lead.id} moved to ${statusLabels[targetStatus]}.`);
      await fetchLeads();
    } catch (err) {
      setLeads(current => current.map(item => item.id === lead.id ? { ...item, lead_status: previousStatus } : item));
      setError(messageFrom(err, "Unable to update lead status."));
    } finally {
      setSavingStatusLeadId(null);
      setDragLeadId(null);
      setDragOverStatus(null);
    }
  };

  const dropLeadOnStatus = (event: React.DragEvent<HTMLElement>, targetStatus: LeadStatus) => {
    event.preventDefault();
    setDragOverStatus(null);
    const lead = leads.find(item => item.id === dragLeadId);
    if (lead) void moveLead(lead, targetStatus);
  };

  return <div className="space-y-6">
    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
      <div><h1 className="text-2xl font-bold text-slate-900">Leads</h1><p className="mt-1 text-sm text-slate-500">Manage enquiries, prospective institutions and follow-ups.</p></div>
      <div className="flex flex-wrap gap-2">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1" role="group" aria-label="Lead view">
          <button type="button" onClick={()=>setViewMode("list")} className={`rounded-md px-3 py-1.5 text-sm font-medium ${viewMode==="list"?"bg-blue-600 text-white":"text-slate-600 hover:bg-slate-50"}`}>List</button>
          <button type="button" onClick={()=>setViewMode("pipeline")} className={`rounded-md px-3 py-1.5 text-sm font-medium ${viewMode==="pipeline"?"bg-blue-600 text-white":"text-slate-600 hover:bg-slate-50"}`}>Pipeline</button>
        </div>
        {canWrite && <button onClick={openCreate} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700"><Plus size={17}/> Add Lead</button>}
        <button onClick={() => {void fetchLeads();if(shouldLoadPipelineFollowUps)setPipelineRefreshKey(value=>value+1);}} disabled={loading || pipelineFollowUpsLoading} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"><RefreshCw size={16} className={loading || pipelineFollowUpsLoading ? "animate-spin" : ""}/> Refresh</button>
      </div>
    </div>

    {canImport && <LeadImportPanel onImported={count => { setSuccess(`${count} leads imported successfully.`); void fetchLeads(); }}/>}

    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Stat title="Total Leads" value={stats.total} icon={<Building2 size={20}/>} />
      <Stat title="Open Leads" value={stats.open} icon={<Clock3 size={20}/>} />
      <Stat title="Qualified / Proposal" value={stats.qualified} icon={<CheckCircle2 size={20}/>} />
      <Stat title="Converted Leads" value={stats.converted} icon={<ArrowRightLeft size={20}/>} />
    </div>

    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        <div className="relative"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"/><input className={`${inputClass} pl-9`} placeholder="Search leads, institution, contact..." value={search} onChange={e => {setLeadPage(0);setSearch(e.target.value);}}/></div>
        <select className={inputClass} value={statusFilter} onChange={e => {setLeadPage(0);setStatusFilter(e.target.value);}}><option value="ALL">All statuses</option>{statuses.map(s => <option key={s} value={s}>{statusLabels[s]}</option>)}</select>
        <select className={inputClass} value={categoryFilter} onChange={e => {setLeadPage(0);setCategoryFilter(e.target.value);}}><option value="ALL">All categories</option><option value="SCHOOL">School</option><option value="COLLEGE">College</option></select>
        <select className={inputClass} value={priorityFilter} onChange={e => {setLeadPage(0);setPriorityFilter(e.target.value);}}><option value="ALL">All priorities</option><option value="HIGH">High</option><option value="MEDIUM">Medium</option><option value="LOW">Low</option></select>
        <div><select className={inputClass} value={assignedEmployeeFilter} onChange={e=>{setLeadPage(0);setAssignedEmployeeFilter(e.target.value);}}><option value="ALL">All assigned employees</option><option value="UNASSIGNED">Unassigned</option>{employees.map(employee=><option key={employee.id} value={employee.id}>{employee.full_name}</option>)}</select>{employeesLoading&&<span className="mt-1 block text-xs text-slate-500">Loading employees...</span>}{employeesError&&<span className="mt-1 block text-xs text-red-600">{employeesError}</span>}</div>
        <input className={inputClass} maxLength={100} placeholder="Filter by lead source" value={leadSourceFilter} onChange={e=>{setLeadPage(0);setLeadSourceFilter(e.target.value);}}/>
        <input aria-label="Created from" title="Created from" type="date" className={inputClass} value={createdFromFilter} max={createdToFilter || undefined} onChange={e=>{setLeadPage(0);setCreatedFromFilter(e.target.value);}}/>
        <input aria-label="Created to" title="Created to" type="date" className={inputClass} value={createdToFilter} min={createdFromFilter || undefined} onChange={e=>{setLeadPage(0);setCreatedToFilter(e.target.value);}}/>
        <input aria-label="Next follow-up from" title="Next follow-up from" type="date" className={inputClass} value={nextFollowUpFromFilter} max={nextFollowUpToFilter || undefined} onChange={e=>{setLeadPage(0);setNextFollowUpFromFilter(e.target.value);}}/>
        <input aria-label="Next follow-up to" title="Next follow-up to" type="date" className={inputClass} value={nextFollowUpToFilter} min={nextFollowUpFromFilter || undefined} onChange={e=>{setLeadPage(0);setNextFollowUpToFilter(e.target.value);}}/>
        <select className={inputClass} value={followUpStatusFilter} onChange={e=>{setLeadPage(0);setFollowUpStatusFilter(e.target.value);}}><option value="ALL">Any follow-up status</option><option value="SCHEDULED">Scheduled follow-ups</option><option value="COMPLETED">Completed follow-ups</option><option value="CANCELLED">Cancelled follow-ups</option></select>
        <select className={inputClass} value={followUpDueFilter} onChange={e=>{setLeadPage(0);setFollowUpDueFilter(e.target.value);}}><option value="ALL">All follow-up dates</option><option value="UPCOMING">Upcoming follow-ups</option><option value="DUE_TODAY">Due today</option><option value="OVERDUE">Overdue follow-ups</option></select>
        <select className={inputClass} aria-label="Sort leads" value={sortBy} onChange={e=>{setLeadPage(0);setSortBy(e.target.value as typeof sortBy);}}><option value="NEWEST">Newest first</option><option value="OLDEST">Oldest first</option><option value="NAME">Name A-Z</option><option value="PRIORITY">Highest priority</option></select>
      </div>
    </div>

    {error && <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"><AlertCircle size={18} className="mt-0.5 shrink-0"/><span className="flex-1">{error}</span><button onClick={() => setError("")} aria-label="Dismiss"><X size={16}/></button></div>}
    {linkedFollowUpError && <div role="alert" className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"><AlertCircle size={18} className="mt-0.5 shrink-0"/><span className="flex-1">{linkedFollowUpError}</span><button onClick={() => setLinkedFollowUpError("")} aria-label="Dismiss"><X size={16}/></button></div>}
    {shouldLoadPipelineFollowUps && pipelineFollowUpsError && <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"><AlertCircle size={18} className="mt-0.5 shrink-0"/><span className="flex-1">{pipelineFollowUpsError}</span><button onClick={() => setPipelineRefreshKey(value=>value+1)} aria-label="Retry follow-up loading"><RefreshCw size={16}/></button></div>}
    {success && <div className="flex items-start gap-3 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700"><CheckCircle2 size={18} className="mt-0.5 shrink-0"/><span className="flex-1">{success}</span><button onClick={() => setSuccess("")} aria-label="Dismiss"><X size={16}/></button></div>}

    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">{viewMode==="pipeline"?"Lead Pipeline":"Lead Records"}</h2><span className="text-xs text-slate-500">{visibleLeads.length} visible · {leads.length} loaded{total>leads.length?` · ${total} total`:""}</span></div>
      {loading ? <div className="flex justify-center p-12 text-sm text-slate-500"><RefreshCw size={17} className="mr-2 animate-spin"/>Loading leads...</div>
        : shouldLoadPipelineFollowUps && pipelineFollowUpsLoading ? <div className="flex justify-center p-12 text-sm text-slate-500"><RefreshCw size={17} className="mr-2 animate-spin"/>Loading follow-up records...</div>
        : followUpFiltersUnavailable ? <div className="p-12 text-center text-sm text-red-700">Follow-up filters are unavailable until follow-up records load successfully.</div>
        : viewMode !== "pipeline" && visibleLeads.length === 0 ? <div className="p-12 text-center"><Filter size={34} className="mx-auto text-slate-300"/><p className="mt-3 font-medium text-slate-700">No leads found</p><p className="mt-1 text-sm text-slate-500">Try changing your search or filters.</p></div>
        : viewMode === "pipeline" ? <div className="p-4">
          <div className="mb-3 rounded-lg border border-blue-100 bg-blue-50/60 px-3 py-2 text-xs text-blue-800">{canWrite?"Drag cards between permitted statuses. Lost requires a reason; Converted must use the conversion workflow.":"Your role has read-only access to the lead pipeline."}</div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
          {statuses.map(status=>{
            const columnLeads=pageLeads.filter(lead=>lead.lead_status===status);
            return <section key={status} onDragOver={event=>{if(canWrite&&savingStatusLeadId===null){event.preventDefault();setDragOverStatus(status);}}} onDragLeave={event=>{if(event.currentTarget===event.target)setDragOverStatus(null);}} onDrop={event=>dropLeadOnStatus(event,status)} className={`min-h-72 rounded-lg border p-2.5 transition-colors ${dragOverStatus===status?"border-blue-400 bg-blue-50/60":"border-slate-200 bg-slate-50/70"}`}>
              <div className="mb-2 flex items-center justify-between px-1"><h3 className="text-sm font-semibold text-slate-800">{statusLabels[status]}</h3><span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-slate-600">{columnLeads.length}</span></div>
              {status==="CONVERTED"&&<p className="mb-2 px-1 text-[11px] leading-4 text-slate-500">Use the conversion workflow to move a lead here.</p>}
              <div className="space-y-2">
                {columnLeads.map(lead=>{
                  const leadFollowUps=followUpsByLead.get(lead.id)??[];
                  const followUp=summarizeFollowUps(leadFollowUps);
                  const assigned=employees.find(employee=>employee.id===lead.assigned_employee_id);
                  const followUpLabel=followUp.next?followUpDateTime(followUp.next.next_follow_up_date!):dateLabel(lead.next_follow_up_date);
                  return <article key={lead.id} draggable={canWrite&&savingStatusLeadId===null} onDragStart={event=>{setDragLeadId(lead.id);event.dataTransfer.effectAllowed="move";}} onDragEnd={()=>{setDragLeadId(null);setDragOverStatus(null);}} className={`rounded-lg border bg-white p-3 shadow-sm ${followUp.overdue.length>0?"border-l-4 border-l-red-500 border-y-slate-200 border-r-slate-200":lead.priority==="HIGH"?"border-l-4 border-l-rose-400 border-y-slate-200 border-r-slate-200":"border-slate-200"} ${canWrite?"cursor-grab active:cursor-grabbing":""} ${savingStatusLeadId===lead.id?"opacity-60":""}`}>
                    <div className="flex items-start justify-between gap-2"><button type="button" onClick={()=>void openLeadDetails(lead)} className="min-w-0 text-left text-sm font-semibold leading-5 text-slate-900 hover:text-blue-700 hover:underline">{lead.lead_name}</button><span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold ${lead.priority==="HIGH"?"bg-rose-50 text-rose-700":lead.priority==="LOW"?"bg-slate-100 text-slate-600":"bg-amber-50 text-amber-700"}`}>{lead.priority}</span></div>
                    <p className="mt-1 truncate text-xs text-slate-600">{lead.institution_name||"Prospect"} · {lead.institution_category}</p>
                    <p className="mt-2 truncate text-xs text-slate-700">{lead.contact_person||"No contact person"}{lead.contact_number?` · ${lead.contact_number}`:""}</p>
                    <p className="mt-1 truncate text-xs text-slate-500">Source: {lead.lead_source||"—"}</p>
                    <p className="mt-1 truncate text-xs text-slate-500">Assigned: {assigned?.full_name??(lead.assigned_employee_id?`User #${lead.assigned_employee_id}`:"Unassigned")}</p>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      {followUp.dueToday.length>0&&<span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700">Due today</span>}
                      {followUp.overdue.length>0&&<span className="rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-semibold text-red-700">Overdue · {followUpDateTime(followUp.overdue[followUp.overdue.length-1].next_follow_up_date!)}</span>}
                      {followUp.upcoming.length>0&&<span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700">Upcoming</span>}
                      <span className="text-[11px] text-slate-500">Next: {followUpLabel}</span>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1 border-t border-slate-100 pt-2">
                      <button onClick={()=>void openLeadDetails(lead)} title="View lead" className="rounded bg-slate-100 p-1.5 text-slate-700 hover:bg-slate-200"><Eye size={13}/></button>
                      {canWrite&&lead.lead_status!=="CONVERTED"&&<button onClick={()=>openEdit(lead)} title="Edit lead" className="rounded bg-blue-50 p-1.5 text-blue-700 hover:bg-blue-100"><Pencil size={13}/></button>}
                      {canWrite&&!["CONVERTED","LOST"].includes(lead.lead_status)&&<button onClick={()=>{setAssignmentLead(lead);setAssignmentUserId(lead.assigned_employee_id?.toString()??"");}} title="Assign lead" className="rounded bg-violet-50 p-1.5 text-violet-700 hover:bg-violet-100"><UserRound size={13}/></button>}
                      <button onClick={()=>void openFollowUps(lead)} title="Follow-ups" className="rounded bg-emerald-50 p-1.5 text-emerald-700 hover:bg-emerald-100"><CalendarDays size={13}/></button>
                      {canWrite&&availableTransitions[lead.lead_status].length>0&&<button onClick={()=>{setStatusLead(lead);setNextStatus(availableTransitions[lead.lead_status][0]);}} title="Change status" className="rounded bg-amber-50 p-1.5 text-amber-700 hover:bg-amber-100"><ArrowRightLeft size={13}/></button>}
                      {canWrite&&lead.lead_status==="PROPOSAL"&&<button onClick={()=>openConversion(lead)} title="Convert lead" className="rounded bg-green-50 p-1.5 text-green-700 hover:bg-green-100"><CheckCircle2 size={13}/></button>}
                    </div>
                    {savingStatusLeadId===lead.id&&<p className="mt-2 text-xs text-blue-700">Saving status...</p>}
                  </article>;
                })}
                {columnLeads.length===0&&<p className="rounded-md border border-dashed border-slate-200 bg-white/70 px-2 py-5 text-center text-xs text-slate-400">Drop a lead here</p>}
              </div>
            </section>;
          })}
          </div>
        </div>
        : <div className="overflow-x-auto"><table className="w-full min-w-[1120px] text-left"><thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr>{["Lead / Institution","Contact","Category","Priority","Status","Next follow-up","Assigned Employee","Actions"].map(x=><th key={x} className="px-4 py-4 font-semibold">{x}</th>)}</tr></thead><tbody className="divide-y divide-slate-100">{pageLeads.map(lead=><tr key={lead.id} className="hover:bg-slate-50">
        <td className="px-4 py-4"><button type="button" onClick={()=>void openLeadDetails(lead)} className="text-left font-semibold text-slate-900 hover:text-blue-700 hover:underline" aria-label={`View details for ${lead.lead_name}`}>{lead.lead_name}</button><div className="mt-1 text-xs text-slate-500">{lead.institution_name || (lead.institution_id ? `Institution #${lead.institution_id}` : "Institution not linked")}</div><div className="mt-1 text-xs text-slate-400">Lead #{lead.id}</div></td>
        <td className="px-4 py-4"><div className="text-sm text-slate-700">{lead.contact_person || "—"}</div>{lead.email && <div className="mt-1 flex items-center gap-1 text-xs text-slate-500"><Mail size={12}/>{lead.email}</div>}{lead.contact_number && <div className="mt-1 flex items-center gap-1 text-xs text-slate-500"><Phone size={12}/>{lead.contact_number}</div>}</td>
        <td className="px-4 py-4 text-sm text-slate-600">{lead.institution_category}</td><td className="px-4 py-4"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${lead.priority === "HIGH" ? "bg-red-50 text-red-700" : lead.priority === "LOW" ? "bg-slate-100 text-slate-600" : "bg-amber-50 text-amber-700"}`}>{lead.priority}</span></td>
        <td className="px-4 py-4"><StatusBadge status={lead.lead_status}/></td><td className="px-4 py-4 text-sm text-slate-600">{dateLabel(lead.next_follow_up_date)}</td><td className="px-4 py-4 text-sm text-slate-500">{lead.assigned_employee_id ? employees.find(employee=>employee.id===lead.assigned_employee_id)?.full_name ?? `User #${lead.assigned_employee_id}` : "Unassigned"}</td>
        <td className="px-4 py-4"><div className="flex flex-wrap gap-1.5"><button onClick={()=>void openLeadDetails(lead)} title="View lead details" className="rounded-md bg-slate-100 p-2 text-slate-700 hover:bg-slate-200"><Eye size={14}/></button>{canWrite && lead.lead_status !== "CONVERTED" && <button onClick={()=>openEdit(lead)} title="Edit lead" className="rounded-md bg-blue-50 p-2 text-blue-700 hover:bg-blue-100"><Pencil size={14}/></button>}{canWrite && !["CONVERTED","LOST"].includes(lead.lead_status) && <button onClick={()=>{setAssignmentLead(lead);setAssignmentUserId(lead.assigned_employee_id?.toString() ?? "");}} title="Assign lead" className="rounded-md bg-violet-50 p-2 text-violet-700 hover:bg-violet-100"><UserRound size={14}/></button>}<button onClick={()=>void openFollowUps(lead)} title="Follow-ups" className="rounded-md bg-emerald-50 p-2 text-emerald-700 hover:bg-emerald-100"><CalendarDays size={14}/></button>{canWrite && availableTransitions[lead.lead_status].length>0 && <button onClick={()=>{setStatusLead(lead);setNextStatus(availableTransitions[lead.lead_status][0]);}} title="Update status" className="rounded-md bg-amber-50 p-2 text-amber-700 hover:bg-amber-100"><ArrowRightLeft size={14}/></button>}{canWrite && lead.lead_status === "PROPOSAL" && <button onClick={()=>openConversion(lead)} title="Convert lead" className="rounded-md bg-green-50 p-2 text-green-700 hover:bg-green-100"><CheckCircle2 size={14}/></button>}</div></td>
      </tr>)}</tbody></table></div>}
    </div>

    {sortedVisibleLeads.length > leadPageSize && <nav aria-label="Lead pages" className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3">
      <span className="text-sm text-slate-600">Showing {leadPage * leadPageSize + 1} to {Math.min((leadPage + 1) * leadPageSize, sortedVisibleLeads.length)} of {sortedVisibleLeads.length} leads</span>
      <div className="flex gap-2">
        <button type="button" disabled={leadPage === 0} onClick={() => setLeadPage(page => page - 1)} className="rounded-md border border-slate-200 px-3 py-1.5 text-sm disabled:opacity-50">Previous</button>
        <span className="self-center text-sm text-slate-600">Page {leadPage + 1} of {leadPageCount}</span>
        <button type="button" disabled={leadPage + 1 >= leadPageCount} onClick={() => setLeadPage(page => page + 1)} className="rounded-md border border-slate-200 px-3 py-1.5 text-sm disabled:opacity-50">Next</button>
      </div>
    </nav>}

    {detailLead && <Modal title={`Lead details — ${detailLead.lead_name}`} onClose={closeLeadDetails} wide>
      <div className="space-y-5">
        {detailError && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{detailError}</div>}
        {detailLoading && <div className="flex items-center gap-2 text-sm text-slate-500"><RefreshCw size={15} className="animate-spin"/>Refreshing lead details...</div>}

        <section className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2"><Eye size={17} className="text-blue-600"/><h3 className="font-semibold text-slate-900">Overview</h3></div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <DetailItem label="Lead"><span>{detailLead.lead_name}</span></DetailItem>
            <DetailItem label="Status"><StatusBadge status={detailLead.lead_status}/></DetailItem>
            <DetailItem label="Priority"><span>{detailLead.priority}</span></DetailItem>
            <DetailItem label="Institution"><span>{detailLead.institution_name || (detailLead.institution_id ? `Institution #${detailLead.institution_id}` : "Not linked")}</span></DetailItem>
            <DetailItem label="Category"><span>{detailLead.institution_category}</span></DetailItem>
            <DetailItem label="Lead source"><span>{detailLead.lead_source || "—"}</span></DetailItem>
            <DetailItem label="Assigned employee ID"><span>{detailLead.assigned_employee_id ?? "Unassigned"}</span></DetailItem>
            <DetailItem label="Expected collaboration"><span>{dateLabel(detailLead.expected_collaboration_date)}</span></DetailItem>
            <DetailItem label="Last contact"><span>{dateLabel(detailLead.last_contact_date)}</span></DetailItem>
            <DetailItem label="Next follow-up"><span>{dateLabel(detailLead.next_follow_up_date)}</span></DetailItem>
            <DetailItem label="Created"><span>{followUpDateTime(detailLead.created_at)}</span></DetailItem>
            <DetailItem label="Last updated"><span>{followUpDateTime(detailLead.updated_at)}</span></DetailItem>
          </div>
          {detailLead.expected_opportunity && <div className="mt-4"><DetailItem label="Expected opportunity"><span className="whitespace-pre-wrap">{detailLead.expected_opportunity}</span></DetailItem></div>}
          {detailLead.conversion_date && <div className="mt-4"><DetailItem label="Conversion date"><span>{dateLabel(detailLead.conversion_date)}</span></DetailItem></div>}
          {detailLead.lost_reason && <div className="mt-4"><DetailItem label="Lost reason"><span className="whitespace-pre-wrap">{detailLead.lost_reason}</span></DetailItem></div>}
          {detailLead.remarks && <div className="mt-4"><DetailItem label="Remarks"><span className="whitespace-pre-wrap">{detailLead.remarks}</span></DetailItem></div>}
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2"><UserRound size={17} className="text-blue-600"/><h3 className="font-semibold text-slate-900">Contact Details</h3></div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <DetailItem label="Contact person"><span>{detailLead.contact_person || "—"}</span></DetailItem>
            <DetailItem label="Phone"><span>{detailLead.contact_number || "—"}</span></DetailItem>
            <DetailItem label="Email"><span>{detailLead.email || "—"}</span></DetailItem>
            <DetailItem label="Institution ID"><span>{detailLead.institution_id ?? "Not linked"}</span></DetailItem>
          </div>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2"><CalendarDays size={17} className="text-blue-600"/><h3 className="font-semibold text-slate-900">Follow-up History</h3></div>
          {detailFollowLoading ? <div className="flex items-center gap-2 py-4 text-sm text-slate-500"><RefreshCw size={15} className="animate-spin"/>Loading follow-ups...</div>
            : detailFollowError ? <p className="py-2 text-sm text-red-700">{detailFollowError}</p>
            : detailFollowUps.length === 0 ? <p className="py-2 text-sm text-slate-500">No follow-ups recorded for this lead.</p>
            : <div className="space-y-3">{[...detailFollowUps].sort((a,b)=>new Date(b.interaction_date).getTime()-new Date(a.interaction_date).getTime()).map(item=><article key={item.id} className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2"><h4 className="text-sm font-semibold text-slate-800">{item.interaction_type.replaceAll("_"," ")}</h4><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.follow_up_status==="SCHEDULED"?"bg-amber-50 text-amber-700":item.follow_up_status==="COMPLETED"?"bg-green-50 text-green-700":"bg-slate-200 text-slate-600"}`}>{item.follow_up_status}</span></div>
              <p className="mt-1 text-xs text-slate-500">{followUpDateTime(item.interaction_date)}{item.next_follow_up_date ? ` · Next follow-up: ${followUpDateTime(item.next_follow_up_date)}` : ""}</p>
              {item.notes && <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{item.notes}</p>}
              {item.outcome && <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600"><span className="font-medium">Outcome:</span> {item.outcome}</p>}
            </article>)}</div>}
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2"><Activity size={17} className="text-blue-600"/><h3 className="font-semibold text-slate-900">Activity Timeline</h3></div>
          {!canViewAudit ? <p className="py-2 text-sm text-slate-500">Activity history is available to Admin and Management roles.</p>
            : detailActivityLoading ? <div className="flex items-center gap-2 py-4 text-sm text-slate-500"><RefreshCw size={15} className="animate-spin"/>Loading activity history...</div>
            : detailActivityError ? <p className="py-2 text-sm text-red-700">{detailActivityError}</p>
            : detailActivities.length === 0 ? <p className="py-2 text-sm text-slate-500">No activity history is recorded for this lead.</p>
            : <div className="space-y-0">{detailActivities.map((activity,index)=><article key={activity.id} className="relative flex gap-3 pb-4 last:pb-0">
              <div className="relative flex w-4 shrink-0 justify-center"><span className="z-10 mt-1.5 h-2.5 w-2.5 rounded-full bg-blue-500"/>{index < detailActivities.length-1 && <span className="absolute top-4 h-full w-px bg-slate-200"/>}</div>
              <div className="min-w-0 flex-1 rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-semibold text-slate-800">{activity.description || `${activity.action.replaceAll("_"," ")} · ${activity.entity_type}`}</p><span className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700">{activity.action}</span></div>
                <p className="mt-1 text-xs text-slate-500">{activity.module_name}{activity.actor_id ? ` · User #${activity.actor_id}` : ""} · {followUpDateTime(activity.created_at)}</p>
              </div>
            </article>)}</div>}
        </section>
        <RecordDocumentsPanel module="LEAD" recordId={detailLead.id} recordName={detailLead.lead_name} />
      </div>
    </Modal>}

    {(linkedFollowUp || linkedFollowUpLoading) && <Modal
      title={linkedFollowUp ? `Follow-up #${linkedFollowUp.id}` : "Follow-up"}
      onClose={closeLinkedFollowUp}
    >
      {linkedFollowUpLoading ? (
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <RefreshCw size={15} className="animate-spin"/>Loading follow-up...
        </div>
      ) : linkedFollowUp && (
        <div className="space-y-3 text-sm text-slate-700">
          <p><strong>Activity:</strong> {linkedFollowUp.interaction_type.replaceAll("_", " ")}</p>
          <p><strong>Status:</strong> {linkedFollowUp.follow_up_status}</p>
          <p><strong>Scheduled:</strong> {followUpDateTime(linkedFollowUp.next_follow_up_date ?? linkedFollowUp.interaction_date)}</p>
          {linkedFollowUp.lead_id && <p><strong>Lead:</strong> #{linkedFollowUp.lead_id}</p>}
          {linkedFollowUp.institution_id && <p><strong>Institution:</strong> #{linkedFollowUp.institution_id}</p>}
          {linkedFollowUp.notes && <p className="whitespace-pre-wrap"><strong>Notes:</strong> {linkedFollowUp.notes}</p>}
          {linkedFollowUp.outcome && <p className="whitespace-pre-wrap"><strong>Outcome:</strong> {linkedFollowUp.outcome}</p>}
        </div>
      )}
    </Modal>}

    {formOpen && <Modal title={editing ? "Edit Lead" : "Create Lead"} onClose={()=>setFormOpen(false)}>
      <form onSubmit={saveLead} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Lead name" required><input required maxLength={200} className={inputClass} value={form.lead_name} onChange={e=>setForm({...form,lead_name:e.target.value})}/></Field>
          <Field label="Institution category" required><select className={inputClass} value={form.institution_category} onChange={e=>{setSelectedContactId("");setContacts([]);setContactsError("");setForm({...form,institution_category:e.target.value as Category,institution_id:"",institution_name:"",contact_person:"",contact_number:"",email:""});}}><option value="SCHOOL">School</option><option value="COLLEGE">College</option></select></Field>
          <Field label="Existing institution"><select className={inputClass} value={form.institution_id} onChange={e=>{setSelectedContactId("");setContacts([]);setContactsError("");setForm({...form,institution_id:e.target.value,institution_name:"",contact_person:"",contact_number:"",email:""});}}><option value="">New prospect / no linked institution</option>{institutionsForCategory(form.institution_category).map(institution=><option key={institution.id} value={institution.id}>{institution.name} · {institution.institution_type}{institution.city ? ` · ${institution.city}` : ""}</option>)}</select>{institutionsLoading && <span className="mt-1 block text-xs text-slate-500">Loading institutions...</span>}{institutionsError && <span className="mt-1 block text-xs text-red-600">{institutionsError}</span>}</Field>
          <Field label="Institution name"><input maxLength={200} className={inputClass} value={form.institution_name} onChange={e=>setForm({...form,institution_name:e.target.value})} disabled={!!form.institution_id}/></Field>
          {form.institution_id && <Field label="Institution contact"><select className={inputClass} value={selectedContactId} onChange={e=>{const contact=contacts.find(item=>String(item.id)===e.target.value);setSelectedContactId(e.target.value);if(contact)setForm(current=>({...current,contact_person:contact.full_name,contact_number:contact.phone??"",email:contact.email??""}));}}><option value="">Select contact or enter manually</option>{contacts.map(contact=><option key={contact.id} value={contact.id}>{contact.full_name}{contact.designation ? ` · ${contact.designation}` : ""}{contact.phone ? ` · ${contact.phone}` : ""}{contact.email ? ` · ${contact.email}` : ""}</option>)}</select>{contactsLoading && <span className="mt-1 block text-xs text-slate-500">Loading contacts...</span>}{contactsError && <span className="mt-1 block text-xs text-red-600">{contactsError}</span>}</Field>}
          <Field label="Contact person"><input className={inputClass} maxLength={150} value={form.contact_person} onChange={e=>setForm({...form,contact_person:e.target.value})}/></Field>
          <Field label="Contact number"><input className={inputClass} maxLength={20} value={form.contact_number} onChange={e=>setForm({...form,contact_number:e.target.value})}/></Field>
          <Field label="Email"><input type="email" className={inputClass} value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></Field>
          <Field label="Lead source"><input className={inputClass} maxLength={100} value={form.lead_source} onChange={e=>setForm({...form,lead_source:e.target.value})}/></Field>
          <Field label="Priority"><select className={inputClass} value={form.priority} onChange={e=>setForm({...form,priority:e.target.value as Priority})}><option>LOW</option><option>MEDIUM</option><option>HIGH</option></select></Field>
          <Field label="Assigned employee"><select className={inputClass} value={form.assigned_employee_id} onChange={e=>setForm({...form,assigned_employee_id:e.target.value})}><option value="">Unassigned</option>{employees.map(employee=><option key={employee.id} value={employee.id}>{employee.full_name} · {employee.role}</option>)}</select>{employeesLoading && <span className="mt-1 block text-xs text-slate-500">Loading employees...</span>}{employeesError && <span className="mt-1 block text-xs text-red-600">{employeesError}</span>}</Field>
          <Field label="Expected collaboration date"><input type="date" className={inputClass} value={form.expected_collaboration_date} onChange={e=>setForm({...form,expected_collaboration_date:e.target.value})}/></Field>
          <Field label="Next follow-up date"><input type="date" className={inputClass} value={form.next_follow_up_date} onChange={e=>setForm({...form,next_follow_up_date:e.target.value})}/></Field>
        </div>
        <Field label="Expected opportunity"><textarea rows={2} className="w-full rounded-lg border border-slate-200 p-3 text-sm outline-none focus:border-blue-400" value={form.expected_opportunity} onChange={e=>setForm({...form,expected_opportunity:e.target.value})}/></Field>
        <Field label="Remarks"><textarea rows={3} className="w-full rounded-lg border border-slate-200 p-3 text-sm outline-none focus:border-blue-400" value={form.remarks} onChange={e=>setForm({...form,remarks:e.target.value})}/></Field>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={()=>setFormOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-700">Cancel</button><button disabled={saving} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Saving..." : editing ? "Save changes" : "Create lead"}</button></div>
      </form>
    </Modal>}

    {statusLead && <Modal title={`Update status — ${statusLead.lead_name}`} onClose={()=>setStatusLead(null)}><form onSubmit={changeStatus} className="space-y-4"><Field label="New status"><select className={inputClass} value={nextStatus} onChange={e=>setNextStatus(e.target.value as LeadStatus)}>{availableTransitions[statusLead.lead_status].map(s=><option key={s}>{s}</option>)}</select></Field>{nextStatus==="LOST" && <Field label="Reason for loss" required><textarea required rows={3} className="w-full rounded-lg border border-slate-200 p-3 text-sm" value={lostReason} onChange={e=>setLostReason(e.target.value)}/></Field>}<p className="text-xs text-slate-500">Only valid transitions supported by the backend are offered. A PROPOSAL lead can be converted using the dedicated Convert action in the lead list.</p><div className="flex justify-end gap-2"><button type="button" onClick={()=>setStatusLead(null)} className="rounded-lg border px-4 py-2 text-sm">Cancel</button><button disabled={statusSaving} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{statusSaving?"Updating...":"Update status"}</button></div></form></Modal>}

    {assignmentLead && <Modal title={`Assign lead — ${assignmentLead.lead_name}`} onClose={()=>setAssignmentLead(null)}>
      <form onSubmit={assignLead} className="space-y-4">
        <div className="rounded-lg border border-blue-100 bg-blue-50 p-3 text-sm text-blue-800">Select an active user with an assignable role. The backend validates the selected user.</div>
        <Field label="Employee" required><select required className={inputClass} value={assignmentUserId} onChange={e=>setAssignmentUserId(e.target.value)}><option value="">Select an employee</option>{employees.map(employee=><option key={employee.id} value={employee.id}>{employee.full_name} · {employee.role}</option>)}</select>{employeesLoading && <span className="mt-1 block text-xs text-slate-500">Loading employees...</span>}{employeesError && <span className="mt-1 block text-xs text-red-600">{employeesError}</span>}</Field>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={()=>setAssignmentLead(null)} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-700">Cancel</button><button disabled={assignmentSaving} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{assignmentSaving?"Assigning...":"Save assignment"}</button></div>
      </form>
    </Modal>}

    {conversionLead && <Modal title={`Convert lead — ${conversionLead.lead_name}`} onClose={()=>setConversionLead(null)} wide>
      <form onSubmit={convertLead} className="space-y-4">
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">This action converts a PROPOSAL lead into a collaboration record. The operation is intended to create or link the institution, preserve the lead contact and record the conversion.</div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Institution category"><select className={inputClass} value={conversionForm.institution_category} disabled onChange={e=>setConversionForm({...conversionForm,institution_category:e.target.value as Category})}><option value="SCHOOL">School</option><option value="COLLEGE">College</option></select></Field>
          <Field label="Existing institution"><select className={inputClass} value={conversionForm.institution_id} onChange={e=>setConversionForm({...conversionForm,institution_id:e.target.value,institution_name:e.target.value?"":conversionForm.institution_name})}><option value="">New institution</option>{institutionsForCategory(conversionForm.institution_category).map(institution=><option key={institution.id} value={institution.id}>{institution.name} · {institution.institution_type}{institution.city ? ` · ${institution.city}` : ""}</option>)}</select>{institutionsLoading && <span className="mt-1 block text-xs text-slate-500">Loading institutions...</span>}{institutionsError && <span className="mt-1 block text-xs text-red-600">{institutionsError}</span>}</Field>
          <Field label="Institution name" required={!conversionForm.institution_id}><input maxLength={200} className={inputClass} value={conversionForm.institution_name} disabled={!!conversionForm.institution_id} onChange={e=>setConversionForm({...conversionForm,institution_name:e.target.value})} placeholder="Name used to find or create institution"/></Field>
          <Field label="City"><input className={inputClass} value={conversionForm.city} disabled={!!conversionForm.institution_id} onChange={e=>setConversionForm({...conversionForm,city:e.target.value})}/></Field>
          <Field label="Address"><input className={inputClass} value={conversionForm.address} disabled={!!conversionForm.institution_id} onChange={e=>setConversionForm({...conversionForm,address:e.target.value})}/></Field>
          <Field label="State"><input className={inputClass} value={conversionForm.state} disabled={!!conversionForm.institution_id} onChange={e=>setConversionForm({...conversionForm,state:e.target.value})}/></Field>
          <Field label="Pincode"><input className={inputClass} value={conversionForm.pincode} disabled={!!conversionForm.institution_id} onChange={e=>setConversionForm({...conversionForm,pincode:e.target.value})}/></Field>
          <Field label="Conversion date" required><input required type="date" className={inputClass} value={conversionForm.conversion_date} onChange={e=>setConversionForm({...conversionForm,conversion_date:e.target.value})}/></Field>
          <Field label="Collaboration start date" required><input required type="date" className={inputClass} value={conversionForm.start_date} onChange={e=>setConversionForm({...conversionForm,start_date:e.target.value})}/></Field>
          <Field label="Collaboration end date"><input type="date" min={conversionForm.start_date} className={inputClass} value={conversionForm.end_date} onChange={e=>setConversionForm({...conversionForm,end_date:e.target.value})}/></Field>
          <Field label="Collaboration name" required><input required maxLength={200} className={inputClass} value={conversionForm.collaboration_name} onChange={e=>setConversionForm({...conversionForm,collaboration_name:e.target.value})}/></Field>
          <Field label="Academic year" required><input required className={inputClass} value={conversionForm.academic_year} onChange={e=>setConversionForm({...conversionForm,academic_year:e.target.value})} placeholder="2026-2027"/></Field>
          {conversionForm.institution_category === "COLLEGE" && <Field label="Engagement type" required><select className={inputClass} value={conversionForm.engagement_type} onChange={e=>setConversionForm({...conversionForm,engagement_type:e.target.value})}>{["WORKSHOP","SEMINAR","INTERNSHIP","INDUSTRIAL_VISIT","PLACEMENT_DRIVE","TRAINING","OTHER"].map(x=><option key={x}>{x}</option>)}</select></Field>}
        </div>
        <Field label="Description"><textarea rows={2} className="w-full rounded-lg border border-slate-200 p-3 text-sm" value={conversionForm.description} onChange={e=>setConversionForm({...conversionForm,description:e.target.value})}/></Field>
        <Field label="Remarks"><textarea rows={2} className="w-full rounded-lg border border-slate-200 p-3 text-sm" value={conversionForm.remarks} onChange={e=>setConversionForm({...conversionForm,remarks:e.target.value})}/></Field>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" onClick={()=>setConversionLead(null)} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-700">Cancel</button><button disabled={conversionSaving} className="rounded-lg bg-green-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{conversionSaving?"Converting...":"Convert lead"}</button></div>
      </form>
    </Modal>}

    {followLead && <Modal title={`Follow-ups — ${followLead.lead_name}`} onClose={()=>{setFollowLead(null);setFollowFormOpen(false);setEditingFollowUpId(null);}} wide>
      <div className="mb-4 flex justify-end"><button onClick={()=>{if(followFormOpen){setFollowFormOpen(false);setEditingFollowUpId(null);}else{setEditingFollowUpId(null);setFollowForm(createFollowUpFormState(followLead.assigned_employee_id));setFollowFormOpen(true);}}} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white"><Plus size={15}/> {followFormOpen?"Close form":"Schedule follow-up"}</button></div>
      {followFormOpen && <form onSubmit={createFollowUp} className="mb-5 space-y-3 rounded-lg border border-blue-100 bg-blue-50/50 p-4"><p className="text-xs text-slate-500">Date and time values use Asia/Kolkata.</p><div className="grid grid-cols-1 gap-3 sm:grid-cols-2"><Field label="Interaction type" required><select className={inputClass} value={followForm.interaction_type} onChange={e=>setFollowForm({...followForm,interaction_type:e.target.value})}>{interactionTypes.map(x=><option key={x}>{x}</option>)}</select></Field><Field label="Interaction date & time" required><input required type="datetime-local" className={inputClass} value={followForm.interaction_date} onChange={e=>setFollowForm({...followForm,interaction_date:e.target.value})}/></Field><Field label="Next follow-up date"><input type="datetime-local" className={inputClass} value={followForm.next_follow_up_date} onChange={e=>setFollowForm({...followForm,next_follow_up_date:e.target.value})}/></Field><Field label="Assigned Employee"><select className={inputClass} value={followForm.assigned_user_id} onChange={e=>setFollowForm({...followForm,assigned_user_id:e.target.value})}><option value="">Unassigned</option>{employees.map(employee=><option key={employee.id} value={employee.id}>{employee.full_name} · {employee.role}</option>)}</select>{employeesLoading&&<span className="mt-1 block text-xs text-slate-500">Loading assignable employees...</span>}{employeesError&&<span className="mt-1 block text-xs text-red-600">{employeesError}</span>}</Field></div><Field label="Notes"><textarea rows={2} className="w-full rounded-lg border border-slate-200 p-2 text-sm" value={followForm.notes} onChange={e=>setFollowForm({...followForm,notes:e.target.value})}/></Field><Field label="Outcome (optional until completed)"><textarea rows={2} className="w-full rounded-lg border border-slate-200 p-2 text-sm" value={followForm.outcome} onChange={e=>setFollowForm({...followForm,outcome:e.target.value})}/></Field><div className="flex justify-end gap-2"><button type="button" onClick={()=>{setFollowFormOpen(false);setEditingFollowUpId(null);}} className="rounded-lg border px-3 py-2 text-sm">Cancel</button><button disabled={followSaving} className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white">{followSaving?"Saving...":editingFollowUpId===null?"Save follow-up":"Update follow-up"}</button></div></form>}
      {followLoading ? <div className="p-8 text-center text-sm text-slate-500">Loading follow-ups...</div> : followUps.length===0 ? <div className="p-8 text-center text-sm text-slate-500">No follow-up activities recorded for this lead.</div> : <div className="space-y-3">{followUps.map(item=>{const assignedEmployee=employees.find(employee=>employee.id===item.assigned_user_id);const assignedName=assignedEmployee?.full_name??(item.assigned_user_id===null?"Unassigned":`User #${item.assigned_user_id}`);return <div key={item.id} className="rounded-lg border border-slate-200 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div className="font-semibold text-slate-800">{item.interaction_type.replaceAll("_"," ")}</div><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.follow_up_status==="SCHEDULED"?"bg-amber-50 text-amber-700":item.follow_up_status==="COMPLETED"?"bg-green-50 text-green-700":"bg-slate-100 text-slate-600"}`}>{item.follow_up_status}</span></div><p className="mt-1 text-xs text-slate-500">{followUpDateTime(item.interaction_date)} {item.next_follow_up_date ? `• Next: ${followUpDateTime(item.next_follow_up_date)}` : ""}</p><p className="mt-1 text-xs text-slate-500">Assigned employee: {assignedName}</p>{item.notes && <p className="mt-2 text-sm text-slate-700">{item.notes}</p>}{item.outcome && <p className="mt-1 text-sm text-slate-500">Outcome: {item.outcome}</p>}{item.follow_up_status==="SCHEDULED" && <div className="mt-3 flex gap-2"><button onClick={()=>editFollowUp(item)} className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700"><Pencil size={12}/> Edit / Reschedule</button><button onClick={()=>void updateFollowStatus(item,"COMPLETED")} className="rounded-md bg-green-50 px-3 py-1.5 text-xs font-semibold text-green-700">Complete</button><button onClick={()=>void updateFollowStatus(item,"CANCELLED")} className="rounded-md bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700">Cancel</button></div>}</div>})}</div>}
    </Modal>}
  </div>;
}

function Stat({title,value,icon}:{title:string;value:number;icon:React.ReactNode}) {
  return <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex items-center justify-between"><p className="text-sm text-slate-500">{title}</p><div className="rounded-lg bg-blue-50 p-2.5 text-blue-600">{icon}</div></div><p className="mt-4 text-2xl font-bold text-slate-900">{value}</p></div>;
}
function DetailItem({label,children}:{label:string;children:React.ReactNode}) {
  return <div className="min-w-0"><p className="text-xs font-semibold text-slate-500">{label}</p><div className="mt-1 break-words text-sm text-slate-800">{children}</div></div>;
}
function Modal({title,children,onClose,wide=false}:{title:string;children:React.ReactNode;onClose:()=>void;wide?:boolean}) {
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-3 sm:p-6" onMouseDown={e=>{if(e.target===e.currentTarget)onClose();}}><div className={`max-h-[92vh] w-full ${wide?"max-w-3xl":"max-w-2xl"} overflow-y-auto rounded-xl bg-white shadow-2xl`}><div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-100 bg-white px-5 py-4"><h2 className="font-semibold text-slate-900">{title}</h2><button onClick={onClose} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100" aria-label="Close"><X size={18}/></button></div><div className="p-5">{children}</div></div></div>;
}
