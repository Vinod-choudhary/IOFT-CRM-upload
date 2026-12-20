import { CalendarClock, UserRound } from "lucide-react";
export interface DashboardFollowUp {
  id: number;
  lead_id?: number | null;
  institution_id?: number | null;
  institution_name?: string | null;
  contact_name?: string | null;
  assigned_user_name?: string | null;
  interaction_type: string;
  next_follow_up_date: string;
  notes?: string | null;
}

const formatDate = (value: string) => new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Asia/Kolkata",
}).format(new Date(value));

export default function UpcomingFollowUps({ records, loading }: { records: DashboardFollowUp[]; loading: boolean }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-5 py-4"><h3 className="text-base font-semibold text-slate-900">Upcoming Follow-ups</h3><p className="mt-1 text-xs text-slate-500">Scheduled follow-up activities</p></div>
      {loading ? <div className="flex min-h-[220px] items-center justify-center px-5 text-sm text-slate-500">Loading follow-ups…</div> : records.length === 0 ? <div className="flex min-h-[220px] flex-col items-center justify-center px-5 py-8 text-center"><div className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-blue-600"><CalendarClock size={23} /></div><h4 className="mt-4 text-sm font-semibold text-slate-800">No upcoming follow-ups</h4><p className="mt-2 max-w-[220px] text-xs leading-5 text-slate-500">Scheduled follow-ups will appear here when they are recorded in the CRM.</p></div> : (
        <div className="divide-y divide-slate-100">{records.map((record) => <div key={record.id} className="space-y-2 px-5 py-4"><div className="flex items-start justify-between gap-2"><p className="text-sm font-semibold text-slate-800">{record.institution_name || (record.lead_id ? `Lead #${record.lead_id}` : `Follow-up #${record.id}`)}</p><span className="shrink-0 rounded-full bg-amber-50 px-2 py-1 text-[10px] font-semibold text-amber-700">Scheduled</span></div><p className="text-xs text-slate-500">{record.interaction_type.replaceAll("_", " ")}{record.contact_name ? ` · ${record.contact_name}` : ""}</p><div className="flex items-center gap-2 text-xs text-slate-600"><CalendarClock size={14} /><span>{formatDate(record.next_follow_up_date)}</span></div>{record.assigned_user_name && <div className="flex items-center gap-2 text-xs text-slate-500"><UserRound size={14} /><span>{record.assigned_user_name}</span></div>}{record.notes && <p className="line-clamp-2 text-xs text-slate-400">{record.notes}</p>}</div>)}</div>
      )}
    </section>
  );
}
