import { Building2, Users, GraduationCap, ClipboardList, Activity } from "lucide-react";

export interface DashboardActivity {
  id: number;
  action: string;
  module_name: string;
  entity_type: string;
  entity_id?: string | null;
  description?: string | null;
  actor_name?: string | null;
  created_at: string;
}

const iconForModule = (moduleName: string) => {
  const module = moduleName.toLowerCase();
  if (module.includes("institution")) return Building2;
  if (module.includes("lead")) return ClipboardList;
  if (module.includes("train")) return GraduationCap;
  if (module.includes("user")) return Users;
  return Activity;
};

const formatDate = (value: string) => new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));

export default function RecentActivity({ activities, loading }: { activities: DashboardActivity[]; loading: boolean }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-5 py-4"><h3 className="text-base font-semibold text-slate-900">Recent Activity</h3><p className="mt-1 text-xs text-slate-500">Latest recorded CRM actions</p></div>
      {loading ? <div className="px-5 py-10 text-center text-sm text-slate-500">Loading recent activity…</div> : activities.length === 0 ? <div className="px-5 py-10 text-center text-sm text-slate-500">No recorded activities yet.</div> : (
        <div className="divide-y divide-slate-100">{activities.map((activity) => { const Icon = iconForModule(activity.module_name); return (
          <div key={activity.id} className="flex items-center justify-between gap-4 px-5 py-4 transition hover:bg-slate-50">
            <div className="flex min-w-0 items-center gap-3"><div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600"><Icon size={19} strokeWidth={1.8} /></div><div className="min-w-0"><p className="truncate text-sm font-medium text-slate-800">{activity.description || `${activity.action} ${activity.entity_type}`}</p><p className="mt-1 truncate text-xs text-slate-500">{activity.module_name}{activity.actor_name ? ` · ${activity.actor_name}` : ""}</p></div></div>
            <div className="shrink-0 text-right"><span className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700">{activity.action}</span><p className="mt-2 text-xs text-slate-400">{formatDate(activity.created_at)}</p></div>
          </div>
        ); })}</div>
      )}
    </section>
  );
}
