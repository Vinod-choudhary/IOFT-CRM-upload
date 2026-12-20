import { useState } from "react";
import { AlertCircle, CheckCircle2, Download, FileUp, RefreshCw, X } from "lucide-react";
import api from "../../services/api";

type PreviewRow = {
  lead_name: string;
  institution_name: string | null;
  institution_id: number | null;
  institution_category: string;
  contact_person: string | null;
  email: string | null;
  priority: string;
};
type PreviewResponse = {
  import_type: "leads";
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  possible_duplicates: number;
  can_confirm: boolean;
  preview: PreviewRow[];
  errors: { row_number: number; error: unknown }[];
  message: string;
};

const template = [
  "lead_name,institution_id,institution_name,institution_category,contact_person,contact_number,email,lead_source,priority,expected_opportunity,expected_collaboration_date,next_follow_up_date,remarks,assigned_employee_id",
  'Demo Lead,,ABC Public School,SCHOOL,Principal,9876543210,principal@example.com,Website,MEDIUM,STEM training,2027-01-15,2027-01-05,Initial enquiry,',
].join("\n");

function errorMessage(error: unknown) {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => {
      if (!item || typeof item !== "object") return String(item);
      const issue = item as { loc?: unknown[]; msg?: unknown };
      const location = Array.isArray(issue.loc) ? issue.loc.map(String).join(" → ") : "";
      return [location, typeof issue.msg === "string" ? issue.msg : "Invalid request"].filter(Boolean).join(": ");
    }).join("; ");
  }
  if (detail && typeof detail === "object" && "message" in detail) return String((detail as { message: unknown }).message);
  return "The import failed. Check the CSV/XLSX file and try again.";
}

export default function LeadImportPanel({ onImported }: { onImported: (count: number) => void }) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState("");

  const downloadTemplate = () => {
    const url = URL.createObjectURL(new Blob([template], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "ioft-leads-import-template.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const runPreview = async () => {
    if (!file) return;
    setBusy(true); setError(""); setResult(""); setPreview(null);
    try {
      const body = new FormData(); body.append("file", file);
      const response = await api.post<PreviewResponse>("/leads/import/preview", body, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setPreview(response.data);
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const confirm = async () => {
    if (!file || !preview?.can_confirm) return;
    if (!window.confirm(`Import ${preview.valid_rows} new leads? Existing leads will not be updated.`)) return;
    setBusy(true); setError("");
    try {
      const body = new FormData(); body.append("file", file);
      const response = await api.post<{ created_count: number }>("/leads/import/confirm", body, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setResult(`${response.data.created_count} leads imported successfully.`);
      setPreview(null); setFile(null); onImported(response.data.created_count);
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  return <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
    <div className="flex flex-wrap items-center justify-between gap-3 p-4">
      <div><h2 className="font-semibold text-slate-900">Lead Import</h2><p className="mt-1 text-xs text-slate-500">Preview and validate leads before creating records.</p></div>
      <div className="flex gap-2"><button type="button" onClick={downloadTemplate} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-700"><Download size={15}/> Template</button><button type="button" onClick={() => setOpen(value => !value)} className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white"><FileUp size={15}/>{open ? "Close import" : "Import CSV / Excel"}</button></div>
    </div>
    {open && <div className="space-y-4 border-t border-slate-100 p-4">
      <div className="flex flex-wrap items-center gap-3"><input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={event => { setFile(event.target.files?.[0] ?? null); setPreview(null); setError(""); setResult(""); }} className="block max-w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-blue-700"/><button type="button" disabled={!file || busy} onClick={() => void runPreview()} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? <RefreshCw size={15} className="animate-spin"/> : <FileUp size={15}/>} Preview file</button></div>
      <p className="text-xs text-slate-500">CSV (UTF-8) or Excel (.xlsx) · maximum 5 MB and 1,000 rows. Preview does not save anything. Import creates new leads only; it never overwrites existing records.</p>
      {error && <div role="alert" className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle size={16} className="mt-0.5 shrink-0"/>{error}</div>}
      {result && <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-700"><CheckCircle2 size={16}/>{result}</div>}
      {preview && <div className="space-y-3">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4"><div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Total rows</p><p className="text-xl font-bold">{preview.total_rows}</p></div><div className="rounded-lg bg-green-50 p-3"><p className="text-xs text-green-700">Valid</p><p className="text-xl font-bold text-green-800">{preview.valid_rows}</p></div><div className="rounded-lg bg-red-50 p-3"><p className="text-xs text-red-700">Invalid</p><p className="text-xl font-bold text-red-800">{preview.invalid_rows}</p></div><div className="rounded-lg bg-amber-50 p-3"><p className="text-xs text-amber-700">Possible duplicates</p><p className="text-xl font-bold text-amber-800">{preview.possible_duplicates}</p></div></div>
        <div className="overflow-x-auto rounded-lg border border-slate-200"><table className="w-full min-w-[680px] text-left text-xs"><thead className="bg-slate-50 text-slate-500"><tr>{["Lead","Institution","Category","Contact","Email","Priority"].map(label => <th key={label} className="px-3 py-2 font-semibold">{label}</th>)}</tr></thead><tbody className="divide-y divide-slate-100">{preview.preview.slice(0, 20).map((row, index) => <tr key={`${row.lead_name}-${index}`}><td className="px-3 py-2 font-medium">{row.lead_name}</td><td className="px-3 py-2">{row.institution_name ?? (row.institution_id ? `#${row.institution_id}` : "—")}</td><td className="px-3 py-2">{row.institution_category}</td><td className="px-3 py-2">{row.contact_person ?? "—"}</td><td className="px-3 py-2">{row.email ?? "—"}</td><td className="px-3 py-2">{row.priority}</td></tr>)}</tbody></table></div>
        {preview.preview.length > 20 && <p className="text-xs text-slate-500">Showing first 20 valid rows.</p>}
        {preview.errors.length > 0 && <div className="max-h-48 space-y-2 overflow-y-auto rounded-lg border border-red-100 bg-red-50/50 p-3"><h3 className="text-sm font-semibold text-red-800">Row errors</h3>{preview.errors.map((item, index) => <p key={`${item.row_number}-${index}`} className="text-xs text-red-700">Row {item.row_number}: {typeof item.error === "string" ? item.error : JSON.stringify(item.error)}</p>)}</div>}
        <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-xs text-slate-500">{preview.can_confirm ? "All rows passed validation. Confirmation will create new lead records." : "Correct the errors in your CSV and preview it again before importing."}</p><button type="button" disabled={!preview.can_confirm || busy} onClick={() => void confirm()} className="rounded-lg bg-green-600 px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50">Confirm import ({preview.valid_rows})</button></div>
      </div>}
      <button type="button" onClick={() => { setOpen(false); setPreview(null); setFile(null); setError(""); }} className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800"><X size={13}/> Close panel</button>
    </div>}
  </section>;
}
