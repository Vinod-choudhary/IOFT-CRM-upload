import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Archive, Download, FileText, History, Loader2, Upload } from "lucide-react";
import api from "../../services/api";
import { getApiErrorMessage } from "../../services/apiError";
import DocumentVersionHistory from "./DocumentVersionHistory";

type DocumentStatus = "ACTIVE" | "ARCHIVED" | "PENDING_VERIFICATION" | "VERIFIED" | "REJECTED" | "EXPIRED" | "SUPERSEDED";
type RelatedModule = "INSTITUTION" | "INSTITUTION_CONTACT" | "LEAD" | "TRAINER" | "SCHOOL_PARTNERSHIP" | "COLLEGE_ENGAGEMENT" | "TRAINING_PROGRAM" | "BATCH" | "TRAINING_SESSION";
interface CRMDocument { id: number; document_name: string; category: string; description: string | null; related_module: RelatedModule; related_record_id: number; original_filename: string; file_size: number; mime_type: string; status: DocumentStatus; uploaded_at: string; }

export default function RecordDocumentsPanel({ module, recordId, recordName }: { module: RelatedModule; recordId: number; recordName: string }) {
  const [items, setItems] = useState<CRMDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("GENERAL");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [versionDocument, setVersionDocument] = useState<CRMDocument | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await api.get<CRMDocument[]>("/documents/", { params: { related_module: module, related_record_id: recordId } });
      setItems(response.data);
    } catch (err) { setError(getApiErrorMessage(err, "Unable to load documents for this record.")); }
    finally { setLoading(false); }
  }, [module, recordId]);
  useEffect(() => { void load(); }, [load]);

  const upload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError(""); setMessage("");
    if (!file || !name.trim() || !category.trim()) { setError("Document name, category and file are required."); return; }
    const data = new FormData();
    data.append("document_name", name.trim()); data.append("category", category.trim());
    data.append("related_module", module); data.append("related_record_id", String(recordId));
    if (description.trim()) data.append("description", description.trim());
    data.append("file", file); setBusy(true);
    try {
      await api.post("/documents/", data, { headers: { "Content-Type": "multipart/form-data" } });
      setName(""); setCategory("GENERAL"); setDescription(""); setFile(null);
      const input = event.currentTarget.querySelector<HTMLInputElement>('input[type="file"]'); if (input) input.value = "";
      setMessage("Document uploaded."); await load();
    } catch (err) { setError(getApiErrorMessage(err, "Document upload failed.")); }
    finally { setBusy(false); }
  };

  const download = async (item: CRMDocument) => {
    setBusy(true); setError("");
    try {
      const response = await api.get<Blob>(`/documents/${item.id}/download`, { responseType: "blob" });
      const url = URL.createObjectURL(response.data); const anchor = document.createElement("a");
      anchor.href = url; anchor.download = item.original_filename; document.body.appendChild(anchor); anchor.click(); anchor.remove(); URL.revokeObjectURL(url);
    } catch (err) { setError(getApiErrorMessage(err, "Unable to download this document.")); }
    finally { setBusy(false); }
  };
  const archive = async (item: CRMDocument) => {
    setBusy(true); setError("");
    try { await api.patch(`/documents/${item.id}/status`, null, { params: { status: "ARCHIVED" } }); setMessage("Document archived."); await load(); }
    catch (err) { setError(getApiErrorMessage(err, "Unable to archive this document.")); }
    finally { setBusy(false); }
  };
  const size = (bytes: number) => bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1048576).toFixed(2)} MB`;

  return <section className="mt-5 rounded-xl border border-slate-200 bg-white p-4">
    <div className="mb-3 flex items-center gap-2"><FileText size={17} className="text-blue-600"/><div><h3 className="font-semibold text-slate-900">Documents</h3><p className="text-xs text-slate-500">Files linked to {recordName}</p></div></div>
    {error && <p role="alert" className="mb-3 rounded-lg bg-red-50 p-2 text-sm text-red-700">{error}</p>}
    {message && <p role="status" className="mb-3 rounded-lg bg-emerald-50 p-2 text-sm text-emerald-700">{message}</p>}
    <form onSubmit={upload} className="mb-4 grid gap-2 rounded-lg bg-slate-50 p-3 sm:grid-cols-2">
      <input aria-label="Document name" required maxLength={200} value={name} onChange={e => setName(e.target.value)} placeholder="Document title" className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"/>
      <input aria-label="Document category" required maxLength={80} value={category} onChange={e => setCategory(e.target.value)} placeholder="Category (e.g. AGREEMENT)" className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"/>
      <input aria-label="Document description" maxLength={1000} value={description} onChange={e => setDescription(e.target.value)} placeholder="Description (optional)" className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"/>
      <div className="flex flex-wrap items-center gap-2"><input aria-label="Choose document file" required type="file" onChange={e => setFile(e.target.files?.[0] ?? null)} className="min-w-0 flex-1 text-xs"/><button disabled={busy} className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"><Upload size={13}/>{busy ? "Please wait" : "Upload"}</button></div>
    </form>
    {loading ? <div className="flex items-center gap-2 py-3 text-sm text-slate-500"><Loader2 size={15} className="animate-spin"/>Loading documents…</div> : items.length === 0 ? <p className="py-3 text-sm text-slate-500">No documents are linked to this record.</p> : <div className="space-y-2">{items.map(item => <article key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-100 p-3"><div className="min-w-0"><p className="truncate text-sm font-medium text-slate-800">{item.document_name}</p><p className="mt-1 text-xs text-slate-500">{item.original_filename} · {size(item.file_size)} · {item.category} · {item.status.replaceAll("_", " ")}</p>{item.description && <p className="mt-1 text-xs text-slate-500">{item.description}</p>}</div><div className="flex gap-2"><button type="button" disabled={busy} onClick={() => setVersionDocument(item)} className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1.5 text-xs text-slate-700 disabled:opacity-50"><History size={13}/>Versions</button><button type="button" disabled={busy} onClick={() => void download(item)} className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1.5 text-xs text-slate-700 disabled:opacity-50"><Download size={13}/>Download</button>{item.status !== "ARCHIVED" && <button type="button" disabled={busy} onClick={() => void archive(item)} className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1.5 text-xs text-slate-600 disabled:opacity-50"><Archive size={13}/>Archive</button>}</div></article>)}</div>}
    {versionDocument && <DocumentVersionHistory documentId={versionDocument.id} documentName={versionDocument.document_name} onClose={() => setVersionDocument(null)} />}
  </section>;
}
