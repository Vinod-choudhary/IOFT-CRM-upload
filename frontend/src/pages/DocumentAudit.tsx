import { useCallback, useEffect, useState } from "react";
import { Activity, Download, RefreshCw, ShieldCheck } from "lucide-react";
import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";

type AuditRecord = {
  id: number;
  actor_id: number | null;
  action: string;
  module_name: string;
  entity_type: string;
  entity_id: string | null;
  description: string | null;
  created_at: string;
  ip_address: string | null;
};
type AuditList = { total: number; skip: number; limit: number; records: AuditRecord[] };
type AuditSummary = { total_events: number; by_action: Record<string, number> };

function dateLabel(value: string) {
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function DocumentAudit() {
  const [summary, setSummary] = useState<AuditSummary | null>(null);
  const [data, setData] = useState<AuditList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [summaryResponse, auditResponse] = await Promise.all([
        api.get<AuditSummary>("/audit/documents/summary"),
        api.get<AuditList>("/audit/", { params: { module_name: "Document Management", limit: 100 } }),
      ]);
      setSummary(summaryResponse.data);
      setData(auditResponse.data);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load document audit activity."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const exportCsv = async () => {
    try {
      const response = await api.get<Blob>("/audit/documents/export.csv", { responseType: "blob" });
      const url = URL.createObjectURL(response.data);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "ioft-document-audit.csv";
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to export document audit."));
    }
  };

  return (
    <div className="space-y-6 p-4 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><p className="text-sm font-medium text-slate-500">Governance / Documents</p><h1 className="mt-1 text-2xl font-bold text-slate-900">Document Audit</h1><p className="mt-1 text-sm text-slate-500">Trace document uploads, downloads, previews, lifecycle changes and access activity.</p></div>
        <div className="flex gap-2"><button onClick={() => void load()} className="inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm"><RefreshCw size={16}/> Refresh</button><button onClick={() => void exportCsv()} className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3 py-2 text-sm text-white"><Download size={16}/> Export CSV</button></div>
      </div>
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-xl border bg-white p-5"><div className="flex items-center gap-2 text-sm text-slate-500"><Activity size={17}/> Total document events</div><p className="mt-3 text-3xl font-bold">{summary?.total_events ?? (loading ? "…" : 0)}</p></div>
        <div className="rounded-xl border bg-white p-5"><div className="flex items-center gap-2 text-sm text-slate-500"><ShieldCheck size={17}/> Upload events</div><p className="mt-3 text-3xl font-bold">{summary?.by_action?.DOCUMENT_UPLOADED ?? 0}</p></div>
        <div className="rounded-xl border bg-white p-5"><div className="flex items-center gap-2 text-sm text-slate-500">Lifecycle and access events</div><p className="mt-3 text-3xl font-bold">{summary ? Object.entries(summary.by_action).filter(([key]) => key !== "DOCUMENT_UPLOADED").reduce((sum, [, value]) => sum + value, 0) : loading ? "…" : 0}</p></div>
      </div>
      <section className="overflow-hidden rounded-xl border bg-white">
        <div className="border-b px-5 py-4"><h2 className="font-semibold">Recent document activity</h2><p className="mt-1 text-xs text-slate-500">Latest 100 audit entries</p></div>
        {loading ? <p className="p-6 text-sm text-slate-500">Loading audit history…</p> : !data?.records.length ? <p className="p-6 text-sm text-slate-500">No document audit events found.</p> : <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Time</th><th className="px-5 py-3">Action</th><th className="px-5 py-3">Document / record</th><th className="px-5 py-3">Actor</th><th className="px-5 py-3">Details</th></tr></thead><tbody className="divide-y">{data.records.map((record) => <tr key={record.id}><td className="whitespace-nowrap px-5 py-3">{dateLabel(record.created_at)}</td><td className="px-5 py-3"><span className="rounded-full bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-700">{record.action}</span></td><td className="px-5 py-3">{record.entity_type} #{record.entity_id ?? "—"}</td><td className="px-5 py-3">{record.actor_id ?? "System"}</td><td className="max-w-sm px-5 py-3 text-slate-600">{record.description ?? "—"}</td></tr>)}</tbody></table></div>}
      </section>
    </div>
  );
}
