import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Building2,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  GraduationCap,
  Handshake,
  School,
  Users,
  UserCheck,
  type LucideIcon,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import api from "../services/api";
import RecentActivity, {
  type DashboardActivity,
} from "../components/dashboard/RecentActivity";
import UpcomingFollowUps, {
  type DashboardFollowUp,
} from "../components/dashboard/UpcomingFollowUps";

interface NumberStats {
  [key: string]: number | undefined;
}

interface TrainerDistribution {
  [key: string]: number;
}

interface DashboardStatistics {
  institutions?: NumberStats;
  leads?: NumberStats;
  collaborations?: NumberStats;
  trainers?: NumberStats & {
    trainers_by_domain?: TrainerDistribution;
    trainers_by_location?: TrainerDistribution;
  };
  training?: NumberStats;
  follow_ups?: NumberStats;
  users?: NumberStats;
  management?: NumberStats;
  trainer_coordination?: NumberStats;
}

interface DashboardResponse {
  role: string;
  user_id: number;
  user_name: string;
  message?: string | null;
  statistics: DashboardStatistics;
  recent_activities: DashboardActivity[];
  upcoming_follow_ups: DashboardFollowUp[];
}

interface Metric {
  label: string;
  value: number | undefined;
  helper: string;
  icon: LucideIcon;
  tone: "blue" | "violet" | "amber" | "green" | "cyan" | "rose";
}

type QuickAction = {
  label: string;
  description: string;
  path: string;
  icon: LucideIcon;
};

const ROLE_CONTENT: Record<string, { title: string; description: string }> = {
  ADMIN: {
    title: "Administrator Dashboard",
    description: "Monitor organization-wide CRM activity, users and operations.",
  },
  MANAGEMENT: {
    title: "Management Dashboard",
    description: "Monitor institutional relationships, business performance and training operations.",
  },
  REGIONAL_MANAGER: {
    title: "Regional Manager Dashboard",
    description: "Review regional institutional activity, opportunities and operational progress.",
  },
  INSTITUTIONAL_COORDINATOR: {
    title: "Institutional Coordinator Dashboard",
    description: "Coordinate institutional records, relationships and follow-up activity.",
  },
  EMPLOYEE: {
    title: "Employee Dashboard",
    description: "Manage assigned leads, linked institutions and follow-up activities.",
  },
  TRAINER_COORDINATOR: {
    title: "Training Coordinator Dashboard",
    description: "Coordinate trainer capacity, assignments and training delivery.",
  },
  TRAINER: {
    title: "Trainer Dashboard",
    description: "Review your assigned programs, batches, sessions and workload.",
  },
};

const QUICK_ACTIONS: Record<string, QuickAction[]> = {
  ADMIN: [
    { label: "Add Institution", description: "Register a school or college", path: "/institutions", icon: Building2 },
    { label: "Create Lead", description: "Register a potential opportunity", path: "/leads", icon: ClipboardList },
    { label: "Add Trainer", description: "Create a trainer profile", path: "/trainers", icon: Users },
    { label: "Manage Users", description: "Review CRM user accounts", path: "/users", icon: UserCheck },
  ],
  MANAGEMENT: [
    { label: "Institutions", description: "Review institutional records", path: "/institutions", icon: Building2 },
    { label: "Leads", description: "Review lead pipeline", path: "/leads", icon: ClipboardList },
    { label: "Collaborations", description: "Review partnerships and engagements", path: "/collaborations", icon: Handshake },
    { label: "Reports", description: "Review operational reports", path: "/reports", icon: Activity },
  ],
  REGIONAL_MANAGER: [
    { label: "My Profile", description: "View and update your personal profile", path: "/profile", icon: UserCheck },
    { label: "Settings", description: "Manage your account preferences", path: "/settings", icon: Activity },
  ],
  INSTITUTIONAL_COORDINATOR: [
    { label: "My Profile", description: "View and update your personal profile", path: "/profile", icon: UserCheck },
    { label: "Settings", description: "Manage your account preferences", path: "/settings", icon: Activity },
  ],
  EMPLOYEE: [
    { label: "My Leads", description: "Manage assigned leads", path: "/leads", icon: ClipboardList },
    { label: "Institutions", description: "Open institution records", path: "/institutions", icon: Building2 },
    { label: "Follow-ups", description: "Review follow-up activity", path: "/leads", icon: CalendarClock },
  ],
  TRAINER_COORDINATOR: [
    { label: "Trainers", description: "Manage trainer profiles", path: "/trainers", icon: Users },
    { label: "Training Programs", description: "Review training programs", path: "/training-programs", icon: GraduationCap },
    { label: "Assignments", description: "Coordinate trainer assignments", path: "/assignments", icon: ClipboardList },
  ],
  TRAINER: [
    { label: "My Programs", description: "View assigned training programs", path: "/training-programs", icon: BookOpen },
    { label: "My Assignments", description: "View your assignments", path: "/assignments", icon: ClipboardList },
  ],
};

const TONE_CLASSES: Record<Metric["tone"], { icon: string; accent: string }> = {
  blue: { icon: "bg-blue-50 text-blue-700", accent: "border-l-blue-500" },
  violet: { icon: "bg-violet-50 text-violet-700", accent: "border-l-violet-500" },
  amber: { icon: "bg-amber-50 text-amber-700", accent: "border-l-amber-500" },
  green: { icon: "bg-emerald-50 text-emerald-700", accent: "border-l-emerald-500" },
  cyan: { icon: "bg-cyan-50 text-cyan-700", accent: "border-l-cyan-500" },
  rose: { icon: "bg-rose-50 text-rose-700", accent: "border-l-rose-500" },
};

function normalizeRole(role?: string): string {
  return (role || "EMPLOYEE").trim().toUpperCase().replace(/[\s-]+/g, "_");
}

function MetricCard({ metric }: { metric: Metric }) {
  const Icon = metric.icon;
  const tone = TONE_CLASSES[metric.tone];

  return (
    <article className={`rounded-xl border border-slate-200 border-l-4 ${tone.accent} bg-white p-4 shadow-sm`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-slate-500">{metric.label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
            {metric.value === undefined ? "—" : metric.value.toLocaleString("en-IN")}
          </p>
          <p className="mt-1 text-xs text-slate-500">{metric.helper}</p>
        </div>
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${tone.icon}`}>
          <Icon size={19} />
        </div>
      </div>
    </article>
  );
}

function ProgressRow({
  label,
  value,
  total,
  tone = "bg-blue-600",
}: {
  label: string;
  value: number;
  total: number;
  tone?: string;
}) {
  const percentage = total > 0 ? Math.min(100, Math.round((value / total) * 100)) : 0;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3 text-sm">
        <span className="text-slate-600">{label}</span>
        <span className="font-semibold text-slate-800">{value.toLocaleString("en-IN")}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full rounded-full ${tone}`} style={{ width: `${percentage}%` }} />
      </div>
    </div>
  );
}

function SectionCard({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-5">
        <h2 className="text-base font-semibold text-slate-900">{title}</h2>
        {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </section>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let isMounted = true;

    const loadDashboard = async () => {
      setLoading(true);
      setError(null);

      try {
        const response = await api.get<DashboardResponse>("/dashboard/summary");
        if (isMounted) setData(response.data);
      } catch (requestError: unknown) {
        if (!isMounted) return;
        const apiError = requestError as {
          response?: { data?: { detail?: string } };
          message?: string;
        };
        setError(
          apiError.response?.data?.detail ||
            apiError.message ||
            "Unable to load dashboard data. Please try again.",
        );
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    void loadDashboard();
    return () => {
      isMounted = false;
    };
  }, [refreshKey]);

  const stats = data?.statistics;
  const role = normalizeRole(data?.role || user?.role);
  const content = ROLE_CONTENT[role] || {
    title: "CRM Dashboard",
    description: "Review the CRM information available to your account.",
  };
  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "there";
  const actions = QUICK_ACTIONS[role] || [];

  const metrics = useMemo<Metric[]>(() => {
    const institutions = stats?.institutions;
    const leads = stats?.leads;
    const collaborations = stats?.collaborations;
    const trainers = stats?.trainers;
    const training = stats?.training;
    const followUps = stats?.follow_ups;
    const coordination = stats?.trainer_coordination;

    if (role === "ADMIN" || role === "MANAGEMENT") {
      const base: Metric[] = [
        { label: "Total Institutions", value: institutions?.total_institutions, helper: "Schools and colleges", icon: Building2, tone: "blue" },
        { label: "Total Schools", value: institutions?.total_schools, helper: "Registered schools", icon: School, tone: "cyan" },
        { label: "Total Colleges", value: institutions?.total_colleges, helper: "Registered colleges", icon: GraduationCap, tone: "violet" },
        { label: "Total Leads", value: leads?.total_leads, helper: "All recorded opportunities", icon: ClipboardList, tone: "amber" },
        { label: "Active School Partnerships", value: collaborations?.active_school_partnerships, helper: "Currently active", icon: School, tone: "green" },
        { label: "Active College Engagements", value: collaborations?.active_college_engagements, helper: "Currently active", icon: Handshake, tone: "violet" },
        { label: "Active Trainers", value: trainers?.active_trainers, helper: "Active trainer profiles", icon: Users, tone: "cyan" },
        { label: "Linked CRM Accounts", value: trainers?.linked_trainers, helper: "Trainer profiles with login access", icon: UserCheck, tone: "green" },
        { label: "Unlinked Profiles", value: trainers?.unlinked_trainers, helper: "Professional profiles without CRM access", icon: Users, tone: "amber" },
        { label: "Archived Trainers", value: trainers?.archived_trainers, helper: "Retained for historical access", icon: Activity, tone: "rose" },
        { label: "Active Training Programs", value: training?.active_training_programs, helper: "Programs marked active", icon: BookOpen, tone: "rose" },
      ];
      if (role === "ADMIN") {
        base.push({ label: "Total CRM Users", value: stats?.users?.total_users, helper: "Registered user accounts", icon: UserCheck, tone: "blue" });
        base.push({ label: "Overdue Follow-ups", value: followUps?.overdue_follow_ups, helper: "Scheduled follow-ups past due", icon: CalendarClock, tone: "rose" });
      }
      return base;
    }

    if (role === "REGIONAL_MANAGER") {
      return [
        { label: "Total Institutions", value: institutions?.total_institutions, helper: "Institutions in the available regional dataset", icon: Building2, tone: "blue" },
        { label: "Total Schools", value: institutions?.total_schools, helper: "Registered schools", icon: School, tone: "cyan" },
        { label: "Total Colleges", value: institutions?.total_colleges, helper: "Registered colleges", icon: GraduationCap, tone: "violet" },
        { label: "Total Leads", value: leads?.total_leads, helper: "Opportunities in the available dataset", icon: ClipboardList, tone: "amber" },
        { label: "Active School Partnerships", value: collaborations?.active_school_partnerships, helper: "Currently active", icon: Handshake, tone: "green" },
        { label: "Active College Engagements", value: collaborations?.active_college_engagements, helper: "Currently active", icon: Building2, tone: "violet" },
        { label: "Upcoming Follow-ups", value: followUps?.upcoming_follow_ups, helper: "Scheduled from today onward", icon: CalendarClock, tone: "cyan" },
        { label: "Overdue Follow-ups", value: followUps?.overdue_follow_ups, helper: "Require attention", icon: ArrowDownRight, tone: "rose" },
      ];
    }

    if (role === "INSTITUTIONAL_COORDINATOR") {
      return [
        { label: "Total Institutions", value: institutions?.total_institutions, helper: "Institutions available to your account", icon: Building2, tone: "blue" },
        { label: "Total Schools", value: institutions?.total_schools, helper: "Registered schools", icon: School, tone: "cyan" },
        { label: "Total Colleges", value: institutions?.total_colleges, helper: "Registered colleges", icon: GraduationCap, tone: "violet" },
        { label: "Total Leads", value: leads?.total_leads, helper: "Related opportunities available to your account", icon: ClipboardList, tone: "amber" },
        { label: "Active School Partnerships", value: collaborations?.active_school_partnerships, helper: "Currently active", icon: Handshake, tone: "green" },
        { label: "Active College Engagements", value: collaborations?.active_college_engagements, helper: "Currently active", icon: Building2, tone: "violet" },
        { label: "Upcoming Follow-ups", value: followUps?.upcoming_follow_ups, helper: "Scheduled from today onward", icon: CalendarClock, tone: "cyan" },
        { label: "Overdue Follow-ups", value: followUps?.overdue_follow_ups, helper: "Require attention", icon: ArrowDownRight, tone: "rose" },
      ];
    }

    if (role === "EMPLOYEE") {
      return [
        { label: "My Assigned Leads", value: leads?.total_leads, helper: "Leads assigned to you", icon: ClipboardList, tone: "amber" },
        { label: "New Leads", value: leads?.new_leads, helper: "Awaiting initial progress", icon: Activity, tone: "blue" },
        { label: "Linked Institutions", value: institutions?.institutions_linked_to_assigned_leads, helper: "Linked through assigned leads", icon: Building2, tone: "violet" },
        { label: "Upcoming Follow-ups", value: followUps?.upcoming_follow_ups, helper: "Scheduled from today onward", icon: CalendarClock, tone: "green" },
        { label: "Overdue Follow-ups", value: followUps?.overdue_follow_ups, helper: "Require attention", icon: ArrowDownRight, tone: "rose" },
        { label: "Converted Leads", value: leads?.converted_leads, helper: "Successfully converted", icon: CheckCircle2, tone: "cyan" },
      ];
    }

    if (role === "TRAINER_COORDINATOR") {
      return [
        { label: "Total Trainers", value: trainers?.total_trainers, helper: "Registered trainer profiles", icon: Users, tone: "blue" },
        { label: "Active Trainers", value: coordination?.active_trainers ?? trainers?.active_trainers, helper: "Active trainer profiles", icon: UserCheck, tone: "green" },
        { label: "Linked CRM Accounts", value: trainers?.linked_trainers, helper: "Trainer profiles with login access", icon: UserCheck, tone: "cyan" },
        { label: "Trainers With Available Slots", value: coordination?.trainers_with_available_slots, helper: "Have at least one available slot", icon: CalendarClock, tone: "cyan" },
        { label: "Trainers With Active Assignments", value: coordination?.trainers_with_active_assignments, helper: "Assigned or in progress", icon: ClipboardList, tone: "violet" },
        { label: "Pending Assignments", value: coordination?.pending_trainer_assignments, helper: "Awaiting assignment progress", icon: Activity, tone: "amber" },
        { label: "Active Programs", value: training?.active_training_programs, helper: "Programs marked active", icon: BookOpen, tone: "rose" },
      ];
    }

    if (role === "TRAINER") {
      return [
        { label: "My Training Programs", value: training?.total_training_programs, helper: "Programs linked to your assignments", icon: BookOpen, tone: "blue" },
        { label: "Active Batches", value: training?.active_batches, helper: "Batches linked to your assignments", icon: GraduationCap, tone: "violet" },
        { label: "Upcoming Sessions", value: training?.upcoming_training_sessions, helper: "Scheduled sessions from today onward", icon: CalendarClock, tone: "green" },
        { label: "Ongoing Sessions", value: training?.ongoing_training_sessions, helper: "Currently marked ongoing", icon: Activity, tone: "amber" },
        { label: "Active Assignments", value: training?.active_trainer_assignments, helper: "Assigned or in progress", icon: ClipboardList, tone: "cyan" },
        { label: "Completed Assignments", value: training?.completed_trainer_assignments, helper: "Marked completed", icon: CheckCircle2, tone: "rose" },
      ];
    }

    return [];
  }, [stats, role]);

  const leadTotal = stats?.leads?.total_leads ?? 0;
  const leadStages = [
    { label: "New", value: stats?.leads?.new_leads ?? 0, tone: "bg-blue-500" },
    { label: "Contacted", value: stats?.leads?.contacted_leads ?? 0, tone: "bg-cyan-500" },
    { label: "Qualified", value: stats?.leads?.qualified_leads ?? 0, tone: "bg-violet-500" },
    { label: "Proposal", value: stats?.leads?.proposal_leads ?? 0, tone: "bg-amber-500" },
    { label: "Converted", value: stats?.leads?.converted_leads ?? 0, tone: "bg-emerald-500" },
    { label: "Lost", value: stats?.leads?.lost_leads ?? 0, tone: "bg-rose-500" },
  ];

  const trainingTotal =
    (stats?.training?.active_training_programs ?? 0) +
    (stats?.training?.completed_training_programs ?? 0) +
    (stats?.training?.draft_training_programs ?? 0);

  const showInstitutionalOverview =
    role === "MANAGEMENT" ||
    role === "REGIONAL_MANAGER" ||
    role === "INSTITUTIONAL_COORDINATOR";

  return (
    <div className="space-y-7">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm font-semibold text-blue-600">{content.title}</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
            Welcome back, {firstName}!
          </h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-500">{content.description}</p>
        </div>
        <button
          type="button"
          onClick={() => setRefreshKey((value) => value + 1)}
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Activity size={16} />
          {loading ? "Refreshing…" : "Refresh dashboard"}
        </button>
      </section>

      <section>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {role === "EMPLOYEE"
                ? "My Performance"
                : role === "TRAINER"
                  ? "My Training Overview"
                  : role === "INSTITUTIONAL_COORDINATOR"
                    ? "Institutional Overview"
                    : role === "REGIONAL_MANAGER"
                      ? "Regional Performance"
                      : "Key Performance Indicators"}
            </h2>
            <p className="mt-1 text-xs text-slate-500">Statistics are calculated from permitted CRM records.</p>
          </div>
          <span className={`rounded-full px-3 py-1 text-xs font-semibold ${error ? "bg-rose-50 text-rose-700" : loading ? "bg-amber-50 text-amber-700" : "bg-emerald-50 text-emerald-700"}`}>
            {error ? "Data unavailable" : loading ? "Loading data" : "Live data"}
          </span>
        </div>

        {error && (
          <div role="alert" className="mb-4 flex flex-col gap-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 sm:flex-row sm:items-center sm:justify-between">
            <span>{error}</span>
            <button type="button" onClick={() => setRefreshKey((value) => value + 1)} className="font-semibold underline underline-offset-2">Try again</button>
          </div>
        )}

        {data?.message && (
          <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">{data.message}</p>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
          {metrics.map((metric) => (
            <MetricCard key={metric.label} metric={{ ...metric, value: loading ? undefined : metric.value }} />
          ))}
          {!loading && metrics.length === 0 && (
            <div className="col-span-full rounded-xl border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-500">
              No dashboard metrics are configured for this role yet.
            </div>
          )}
        </div>
      </section>

      {(role === "ADMIN" || role === "MANAGEMENT") && (
        <SectionCard title="Trainer distribution" subtitle="Live counts from trainer skills and location records">
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Technical domains</p>
              <div className="mt-3 space-y-2">
                {Object.entries(stats?.trainers?.trainers_by_domain || {}).length
                  ? Object.entries(stats?.trainers?.trainers_by_domain || {}).map(([domain, count]) => (
                      <div key={domain} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-sm">
                        <span className="text-slate-600">{domain}</span><span className="font-semibold text-slate-900">{count}</span>
                      </div>
                    ))
                  : <p className="text-sm text-slate-500">No technical domains recorded.</p>}
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Trainer locations</p>
              <div className="mt-3 space-y-2">
                {Object.entries(stats?.trainers?.trainers_by_location || {}).length
                  ? Object.entries(stats?.trainers?.trainers_by_location || {}).map(([location, count]) => (
                      <div key={location} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-sm">
                        <span className="text-slate-600">{location}</span><span className="font-semibold text-slate-900">{count}</span>
                      </div>
                    ))
                  : <p className="text-sm text-slate-500">No trainer locations recorded.</p>}
              </div>
            </div>
          </div>
        </SectionCard>
      )}

      {role === "MANAGEMENT" && (
        <>
          <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <SectionCard title="Lead pipeline" subtitle="Current distribution across lead statuses">
              <div className="mb-4 flex items-end justify-between gap-3">
                <div>
                  <p className="text-3xl font-bold text-slate-900">{loading ? "—" : leadTotal.toLocaleString("en-IN")}</p>
                  <p className="mt-1 text-xs text-slate-500">Total recorded leads</p>
                </div>
                <div className="rounded-lg bg-emerald-50 px-3 py-2 text-right">
                  <p className="text-lg font-bold text-emerald-700">{loading ? "—" : `${stats?.management?.lead_conversion_rate_percent ?? stats?.leads?.conversion_rate_percent ?? 0}%`}</p>
                  <p className="text-[11px] text-emerald-700">Conversion rate</p>
                </div>
              </div>
              <div className="space-y-4">
                {leadStages.map((stage) => (
                  <ProgressRow key={stage.label} label={stage.label} value={loading ? 0 : stage.value} total={leadTotal} tone={stage.tone} />
                ))}
              </div>
            </SectionCard>

            <SectionCard title="Training operations" subtitle="Program and session status overview">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg bg-blue-50 p-4"><p className="text-xs font-medium text-blue-700">Upcoming sessions</p><p className="mt-2 text-2xl font-bold text-blue-900">{loading ? "—" : stats?.management?.upcoming_training_sessions ?? stats?.training?.upcoming_training_sessions ?? 0}</p></div>
                <div className="rounded-lg bg-amber-50 p-4"><p className="text-xs font-medium text-amber-700">Ongoing sessions</p><p className="mt-2 text-2xl font-bold text-amber-900">{loading ? "—" : stats?.management?.ongoing_training_sessions ?? stats?.training?.ongoing_training_sessions ?? 0}</p></div>
                <div className="rounded-lg bg-emerald-50 p-4"><p className="text-xs font-medium text-emerald-700">Completed programs</p><p className="mt-2 text-2xl font-bold text-emerald-900">{loading ? "—" : stats?.management?.completed_training_programs ?? stats?.training?.completed_training_programs ?? 0}</p></div>
                <div className="rounded-lg bg-violet-50 p-4"><p className="text-xs font-medium text-violet-700">Total batches</p><p className="mt-2 text-2xl font-bold text-violet-900">{loading ? "—" : stats?.training?.total_batches ?? 0}</p></div>
              </div>
              <div className="mt-5 space-y-4">
                <ProgressRow label="Active programs" value={loading ? 0 : stats?.training?.active_training_programs ?? 0} total={trainingTotal} tone="bg-blue-600" />
                <ProgressRow label="Completed programs" value={loading ? 0 : stats?.training?.completed_training_programs ?? 0} total={trainingTotal} tone="bg-emerald-600" />
                <ProgressRow label="Draft programs" value={loading ? 0 : stats?.training?.draft_training_programs ?? 0} total={trainingTotal} tone="bg-amber-500" />
              </div>
            </SectionCard>
          </section>

          <section className="grid grid-cols-1 gap-5 xl:grid-cols-3">
            <SectionCard title="Institutional relationships" subtitle="School and college collaboration status">
              <div className="space-y-4">
                <ProgressRow label="Active school partnerships" value={loading ? 0 : stats?.collaborations?.active_school_partnerships ?? 0} total={stats?.collaborations?.total_school_partnerships ?? 0} tone="bg-emerald-600" />
                <ProgressRow label="Paused school partnerships" value={loading ? 0 : stats?.collaborations?.paused_school_partnerships ?? 0} total={stats?.collaborations?.total_school_partnerships ?? 0} tone="bg-amber-500" />
                <ProgressRow label="Active college engagements" value={loading ? 0 : stats?.collaborations?.active_college_engagements ?? 0} total={stats?.collaborations?.total_college_engagements ?? 0} tone="bg-blue-600" />
                <ProgressRow label="Completed college engagements" value={loading ? 0 : stats?.collaborations?.completed_college_engagements ?? 0} total={stats?.collaborations?.total_college_engagements ?? 0} tone="bg-violet-600" />
              </div>
            </SectionCard>

            <SectionCard title="Trainer utilization" subtitle="Active trainers with current assignments">
              <div className="flex items-center gap-4">
                <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full border-8 border-blue-100 text-xl font-bold text-blue-700">
                  {loading ? "—" : `${stats?.management?.active_trainer_assignment_utilization_percent ?? 0}%`}
                </div>
                <div>
                  <p className="text-sm font-semibold text-slate-800">Assignment utilization</p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">Share of active trainers who have at least one assigned or in-progress assignment.</p>
                </div>
              </div>
              <div className="mt-5 grid grid-cols-2 gap-3">
                <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Active trainers assigned</p><p className="mt-1 text-xl font-bold text-slate-900">{loading ? "—" : stats?.management?.active_trainers_with_assignments ?? 0}</p></div>
                <div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Active trainers total</p><p className="mt-1 text-xl font-bold text-slate-900">{loading ? "—" : stats?.trainers?.active_trainers ?? 0}</p></div>
              </div>
            </SectionCard>

            <SectionCard title="Follow-up health" subtitle="Organization-wide follow-up activity">
              <div className="space-y-3">
                <div className="flex items-center justify-between rounded-lg bg-amber-50 p-3"><span className="text-sm text-amber-800">Pending follow-ups</span><span className="text-lg font-bold text-amber-900">{loading ? "—" : stats?.follow_ups?.pending_follow_ups ?? 0}</span></div>
                <div className="flex items-center justify-between rounded-lg bg-blue-50 p-3"><span className="text-sm text-blue-800">Upcoming follow-ups</span><span className="text-lg font-bold text-blue-900">{loading ? "—" : stats?.follow_ups?.upcoming_follow_ups ?? 0}</span></div>
                <div className="flex items-center justify-between rounded-lg bg-rose-50 p-3"><span className="text-sm text-rose-800">Overdue follow-ups</span><span className="text-lg font-bold text-rose-900">{loading ? "—" : stats?.follow_ups?.overdue_follow_ups ?? 0}</span></div>
                <div className="flex items-center justify-between rounded-lg bg-emerald-50 p-3"><span className="text-sm text-emerald-800">Completed follow-ups</span><span className="text-lg font-bold text-emerald-900">{loading ? "—" : stats?.follow_ups?.completed_follow_ups ?? 0}</span></div>
              </div>
            </SectionCard>
          </section>
        </>
      )}

      {showInstitutionalOverview && role !== "MANAGEMENT" && (
        <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <SectionCard
            title={role === "REGIONAL_MANAGER" ? "Regional lead pipeline" : "Institutional lead pipeline"}
            subtitle="Lead distribution using the statistics returned for your account"
          >
            <div className="mb-4">
              <p className="text-3xl font-bold text-slate-900">{loading ? "—" : leadTotal.toLocaleString("en-IN")}</p>
              <p className="mt-1 text-xs text-slate-500">Total leads in the available dataset</p>
            </div>
            <div className="space-y-4">
              {leadStages.map((stage) => (
                <ProgressRow key={stage.label} label={stage.label} value={loading ? 0 : stage.value} total={leadTotal} tone={stage.tone} />
              ))}
            </div>
          </SectionCard>
          <SectionCard title="Institutional relationship status" subtitle="School partnerships and college engagements">
            <div className="space-y-4">
              <ProgressRow label="Active school partnerships" value={loading ? 0 : stats?.collaborations?.active_school_partnerships ?? 0} total={stats?.collaborations?.total_school_partnerships ?? 0} tone="bg-emerald-600" />
              <ProgressRow label="Paused school partnerships" value={loading ? 0 : stats?.collaborations?.paused_school_partnerships ?? 0} total={stats?.collaborations?.total_school_partnerships ?? 0} tone="bg-amber-500" />
              <ProgressRow label="Active college engagements" value={loading ? 0 : stats?.collaborations?.active_college_engagements ?? 0} total={stats?.collaborations?.total_college_engagements ?? 0} tone="bg-blue-600" />
              <ProgressRow label="Completed college engagements" value={loading ? 0 : stats?.collaborations?.completed_college_engagements ?? 0} total={stats?.collaborations?.total_college_engagements ?? 0} tone="bg-violet-600" />
            </div>
          </SectionCard>
        </section>
      )}

      {role === "ADMIN" && (
        <SectionCard title="User account overview" subtitle="CRM account status">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg bg-blue-50 p-4"><p className="text-xs text-blue-700">Total users</p><p className="mt-2 text-2xl font-bold text-blue-900">{loading ? "—" : stats?.users?.total_users ?? 0}</p></div>
            <div className="rounded-lg bg-emerald-50 p-4"><p className="text-xs text-emerald-700">Active users</p><p className="mt-2 text-2xl font-bold text-emerald-900">{loading ? "—" : stats?.users?.active_users ?? 0}</p></div>
            <div className="rounded-lg bg-rose-50 p-4"><p className="text-xs text-rose-700">Inactive users</p><p className="mt-2 text-2xl font-bold text-rose-900">{loading ? "—" : stats?.users?.inactive_users ?? 0}</p></div>
          </div>
        </SectionCard>
      )}

      {role === "TRAINER_COORDINATOR" && (
        <SectionCard title="Trainer capacity overview" subtitle="Availability records are weekly slots, not leave records">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg bg-emerald-50 p-4"><p className="text-xs text-emerald-700">Trainers with available slots</p><p className="mt-2 text-2xl font-bold text-emerald-900">{loading ? "—" : stats?.trainer_coordination?.trainers_with_available_slots ?? 0}</p></div>
            <div className="rounded-lg bg-amber-50 p-4"><p className="text-xs text-amber-700">Trainers with unavailable slots</p><p className="mt-2 text-2xl font-bold text-amber-900">{loading ? "—" : stats?.trainer_coordination?.trainers_with_unavailable_slots ?? 0}</p></div>
            <div className="rounded-lg bg-blue-50 p-4"><p className="text-xs text-blue-700">Total availability slots</p><p className="mt-2 text-2xl font-bold text-blue-900">{loading ? "—" : stats?.trainer_coordination?.total_availability_slots ?? 0}</p></div>
          </div>
        </SectionCard>
      )}

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <RecentActivity activities={data?.recent_activities ?? []} loading={loading} />
        </div>
        {role !== "TRAINER" && (
          <UpcomingFollowUps records={data?.upcoming_follow_ups ?? []} loading={loading} />
        )}
      </section>

      {actions.length > 0 && (
        <section>
          <div className="mb-4">
            <h2 className="text-base font-semibold text-slate-900">Quick Actions</h2>
            <p className="mt-1 text-xs text-slate-500">Frequently used operations for your role</p>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {actions.map((action) => {
              const Icon = action.icon;
              return (
                <button
                  key={action.label}
                  type="button"
                  onClick={() => navigate(action.path)}
                  className="group flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-blue-200 hover:shadow-md"
                >
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600 transition group-hover:bg-blue-600 group-hover:text-white"><Icon size={19} /></span>
                  <span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-slate-800">{action.label}</span><span className="mt-1 block text-xs leading-5 text-slate-500">{action.description}</span></span>
                  <ArrowRight size={16} className="mt-1 shrink-0 text-slate-300 transition group-hover:translate-x-1 group-hover:text-blue-600" />
                </button>
              );
            })}
          </div>
        </section>
      )}

      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-4 text-xs text-slate-400">
        <span className="inline-flex items-center gap-2"><CheckCircle2 size={14} /> Dashboard values are retrieved from CRM records.</span>
        <span className="inline-flex items-center gap-1"><ArrowUpRight size={13} /> Role: {role.replaceAll("_", " ")}</span>
      </footer>
    </div>
  );
}
