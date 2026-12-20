import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldAlert } from "lucide-react";
import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";

type SecurityEvent = {
  id: number;
  actor_id: number | null;
  action: string;
  entity_id: string | null;
  description: string | null;
  created_at: string;
  new_values: Record<string, unknown> | null;
};
type SecurityList = { total: number; skip: number; limit: number; records: SecurityEvent[] };
type SecuritySummary = { total_denied_attempts: number; by_actor_id: Record<string, number> };

export default function DocumentSecurity() {
  const [summary, setSummary] = useState<SecuritySummary | null>(null);
  const [events, setEvents] = useState<SecurityList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [summaryResponse, eventResponse] = await Promise.all([
        api.get<SecuritySummary>("/audit/documents/security/summary"),
        api.get<SecurityList>("/audit/documents/security", { params: { limit: 100 } }),
      ]);
      setSummary(summaryResponse.data); setEvents(eventResponse.data);
    } catch (err) { setError(getApiErrorMessage(err, "Unable to load document security events.")); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  return (
    <div className="space-y-6 p-4 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-sm font-medium text-slate-500">Governance / Documents</p><h1 className="mt-1 text-2xl font-bold text-slate-900">Document Security</h1><p className="mt-1 text-sm text-slate-500">Monitor denied document access attempts recorded by backend authorization checks.</p></div><button onClick={() => void load()} className="inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm"><RefreshCw size={16}/> Refresh</button></div>
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
      <div className="rounded-xl border bg-white p-5"><div className="flex items-center gap-2 text-sm text-slate-500"><ShieldAlert size={18}/> Denied access attempts</div><p className="mt-3 text-3xl font-bold">{summary?.total_denied_attempts ?? (loading ? "…" : 0)}</p><p className="mt-1 text-xs text-slate-500">Recorded authorization denials across document operations.</p></div>
      <section className="overflow-hidden rounded-xl border bg-white"><div className="border-b px-5 py-4"><h2 className="font-semibold">Security events</h2><p className="mt-1 text-xs text-slate-500">Latest 100 denied access attempts</p></div>{loading ? <p className="p-6 text-sm text-slate-500">Loading security events…</p> : !events?.records.length ? <p className="p-6 text-sm text-slate-500">No denied document access attempts recorded.</p> : <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Time</th><th className="px-5 py-3">User ID</th><th className="px-5 py-3">Record / document</th><th className="px-5 py-3">Operation</th><th className="px-5 py-3">Result</th></tr></thead><tbody className="divide-y">{events.records.map((event) => <tr key={event.id}><td className="whitespace-nowrap px-5 py-3">{new Date(event.created_at).toLocaleString()}</td><td className="px-5 py-3">{event.actor_id ?? "Unknown"}</td><td className="px-5 py-3">#{event.entity_id ?? "—"}</td><td className="px-5 py-3">{String(event.new_values?.operation ?? "—")}</td><td className="px-5 py-3"><span className="rounded-full bg-rose-50 px-2 py-1 text-xs font-semibold text-rose-700">DENIED</span></td></tr>)}</tbody></table></div>}</section>
    </div>
  );
}
