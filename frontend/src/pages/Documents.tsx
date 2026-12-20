import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Archive,
  Download,
  Eye,
  FileText,
  Filter,
  History,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Upload,
  X,
} from "lucide-react";
import api from "../services/api";
import { getApiErrorMessage } from "../services/apiError";
import DocumentPreviewModal from "../components/documents/DocumentPreviewModal";
import DocumentVersionHistory from "../components/documents/DocumentVersionHistory";

type DocumentStatus =
  | "ACTIVE"
  | "ARCHIVED"
  | "PENDING_VERIFICATION"
  | "VERIFIED"
  | "REJECTED"
  | "EXPIRED"
  | "SUPERSEDED";

type RelatedModule =
  | "INSTITUTION"
  | "INSTITUTION_CONTACT"
  | "LEAD"
  | "TRAINER"
  | "SCHOOL_PARTNERSHIP"
  | "COLLEGE_ENGAGEMENT"
  | "TRAINING_PROGRAM"
  | "BATCH"
  | "TRAINING_SESSION";

interface CRMDocument {
  id: number;
  document_name: string;
  category: string;
  description: string | null;
  related_module: RelatedModule;
  related_record_id: number;
  original_filename: string;
  file_size: number;
  mime_type: string;
  status: DocumentStatus;
  uploaded_by_id: number;
  uploaded_at: string;
  archived_at: string | null;
}

const MODULES: { value: RelatedModule; label: string }[] = [
  { value: "INSTITUTION", label: "Institution" },
  { value: "INSTITUTION_CONTACT", label: "Institution contact" },
  { value: "LEAD", label: "Lead" },
  { value: "TRAINER", label: "Trainer" },
  { value: "SCHOOL_PARTNERSHIP", label: "School partnership" },
  { value: "COLLEGE_ENGAGEMENT", label: "College engagement" },
  { value: "TRAINING_PROGRAM", label: "Training program" },
  { value: "BATCH", label: "Batch" },
  { value: "TRAINING_SESSION", label: "Training session" },
];

const STATUSES: DocumentStatus[] = [
  "ACTIVE",
  "PENDING_VERIFICATION",
  "VERIFIED",
  "REJECTED",
  "EXPIRED",
  "ARCHIVED",
  "SUPERSEDED",
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function statusClasses(status: DocumentStatus): string {
  if (status === "VERIFIED") return "bg-emerald-50 text-emerald-700";
  if (status === "REJECTED" || status === "EXPIRED") return "bg-rose-50 text-rose-700";
  if (status === "ARCHIVED" || status === "SUPERSEDED") return "bg-slate-100 text-slate-600";
  if (status === "PENDING_VERIFICATION") return "bg-amber-50 text-amber-700";
  return "bg-blue-50 text-blue-700";
}

export default function Documents() {
  const [documents, setDocuments] = useState<CRMDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [moduleFilter, setModuleFilter] = useState("ALL");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showUpload, setShowUpload] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [actionId, setActionId] = useState<number | null>(null);
  const [notice, setNotice] = useState("");
  const [previewDocument, setPreviewDocument] = useState<CRMDocument | null>(null);
  const [versionDocument, setVersionDocument] = useState<CRMDocument | null>(null);
  const [formError, setFormError] = useState("");
  const [form, setForm] = useState({
    document_name: "",
    category: "",
    related_module: "INSTITUTION" as RelatedModule,
    related_record_id: "",
    description: "",
    file: null as File | null,
  });

  const fetchDocuments = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get<CRMDocument[]>("/documents/", {
        params: {
          ...(moduleFilter !== "ALL" ? { related_module: moduleFilter } : {}),
          ...(categoryFilter.trim() ? { category: categoryFilter.trim().toUpperCase() } : {}),
          ...(statusFilter !== "ALL" ? { status: statusFilter } : {}),
          ...(search.trim() ? { search: search.trim() } : {}),
        },
      });
      setDocuments(response.data);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to load documents."));
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, moduleFilter, search, statusFilter]);

  useEffect(() => {
    const timer = window.setTimeout(() => void fetchDocuments(), 250);
    return () => window.clearTimeout(timer);
  }, [fetchDocuments]);

  const moduleLabels = useMemo(
    () => new Map(MODULES.map((item) => [item.value, item.label])),
    []
  );

  const resetForm = () => {
    setForm({
      document_name: "",
      category: "",
      related_module: "INSTITUTION",
      related_record_id: "",
      description: "",
      file: null,
    });
    setFormError("");
  };

  const handleUpload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError("");
    if (!form.file) {
      setFormError("Select a file to upload.");
      return;
    }
    const recordId = Number(form.related_record_id);
    if (!Number.isInteger(recordId) || recordId <= 0) {
      setFormError("Enter a valid related CRM record ID.");
      return;
    }
    if (!form.document_name.trim() || !form.category.trim()) {
      setFormError("Document name and category are required.");
      return;
    }

    const payload = new FormData();
    payload.append("document_name", form.document_name.trim());
    payload.append("category", form.category.trim());
    payload.append("related_module", form.related_module);
    payload.append("related_record_id", String(recordId));
    if (form.description.trim()) payload.append("description", form.description.trim());
    payload.append("file", form.file);

    setUploading(true);
    try {
      await api.post<CRMDocument>("/documents/", payload, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setNotice("Document uploaded successfully.");
      setShowUpload(false);
      resetForm();
      await fetchDocuments();
    } catch (err) {
      setFormError(getApiErrorMessage(err, "Document upload failed."));
    } finally {
      setUploading(false);
    }
  };

  const handleExportMetadata = async () => {
    setError("");
    setNotice("");
    try {
      const response = await api.get<Blob>("/documents/export/metadata.csv", {
        responseType: "blob",
        params: {
          ...(moduleFilter !== "ALL" ? { related_module: moduleFilter } : {}),
          ...(categoryFilter.trim() ? { category: categoryFilter.trim().toUpperCase() } : {}),
          ...(statusFilter !== "ALL" ? { status: statusFilter } : {}),
          ...(search.trim() ? { search: search.trim() } : {}),
        },
      });
      const url = URL.createObjectURL(response.data);
      const anchor = window.document.createElement("a");
      anchor.href = url;
      anchor.download = "ioft-document-metadata.csv";
      window.document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setNotice("Visible document metadata exported successfully.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to export document metadata."));
    }
  };

  const handleDownload = async (document: CRMDocument) => {
    setActionId(document.id);
    setNotice("");
    try {
      const response = await api.get<Blob>(`/documents/${document.id}/download`, {
        responseType: "blob",
      });
      const url = URL.createObjectURL(response.data);
      const anchor = window.document.createElement("a");
      anchor.href = url;
      anchor.download = document.original_filename;
      window.document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to download this document."));
    } finally {
      setActionId(null);
    }
  };

  const handleArchive = async (document: CRMDocument) => {
    if (document.status === "ARCHIVED") return;
    setActionId(document.id);
    setNotice("");
    try {
      await api.patch(`/documents/${document.id}/status`, null, {
        params: { status: "ARCHIVED" },
      });
      setNotice("Document archived.");
      await fetchDocuments();
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to archive this document."));
    } finally {
      setActionId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-50 text-blue-700">
              <FileText size={22} />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900">Document Library</h1>
              <p className="mt-1 text-sm text-slate-500">Manage files attached to CRM records.</p>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void handleExportMetadata()}
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"
          >
            <Download size={17} /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => { resetForm(); setShowUpload(true); }}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
          >
            <Plus size={17} /> Upload document
          </button>
        </div>
      </div>

      {notice && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</div>}
      {error && <div role="alert" className="flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"><span>{error}</span><button type="button" onClick={() => setError("")} aria-label="Dismiss error"><X size={16} /></button></div>}

      <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-700"><Filter size={16} /> Search and filters</div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
          <label className="relative block">
            <span className="sr-only">Search documents</span>
            <Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name or filename" className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none transition focus:border-blue-400 focus:ring-2 focus:ring-blue-100" />
          </label>
          <select value={moduleFilter} onChange={(event) => setModuleFilter(event.target.value)} className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm text-slate-700 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100">
            <option value="ALL">All CRM modules</option>
            {MODULES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
          <input value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)} placeholder="Category (e.g. AGREEMENT)" className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" />
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-xl border border-slate-200 px-3 py-2.5 text-sm text-slate-700 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100">
            <option value="ALL">All statuses</option>
            {STATUSES.map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}
          </select>
        </div>
        <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
          <span>{loading ? "Updating results…" : `${documents.length} document${documents.length === 1 ? "" : "s"}`}</span>
          <button type="button" onClick={() => void fetchDocuments()} disabled={loading} className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-50"><RefreshCw size={13} className={loading ? "animate-spin" : ""} /> Refresh</button>
        </div>
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="flex min-h-48 items-center justify-center gap-2 text-sm text-slate-500"><Loader2 size={18} className="animate-spin" /> Loading documents…</div>
        ) : documents.length === 0 ? (
          <div className="flex min-h-56 flex-col items-center justify-center px-6 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-500"><FileText size={22} /></div>
            <h2 className="font-semibold text-slate-800">No documents found</h2>
            <p className="mt-1 max-w-md text-sm text-slate-500">Try changing the filters or upload a document linked to an existing CRM record.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="px-5 py-3 font-semibold">Document</th><th className="px-5 py-3 font-semibold">Related record</th><th className="px-5 py-3 font-semibold">Category</th><th className="px-5 py-3 font-semibold">Uploaded</th><th className="px-5 py-3 font-semibold">Status</th><th className="px-5 py-3 text-right font-semibold">Actions</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {documents.map((item) => (
                  <tr key={item.id} className="transition hover:bg-slate-50/70">
                    <td className="px-5 py-4"><div className="flex items-start gap-3"><div className="mt-0.5 rounded-lg bg-blue-50 p-2 text-blue-700"><FileText size={17} /></div><div className="min-w-0"><p className="font-semibold text-slate-800">{item.document_name}</p><p className="mt-0.5 max-w-[260px] truncate text-xs text-slate-500" title={item.original_filename}>{item.original_filename}</p><p className="mt-1 text-xs text-slate-400">{formatBytes(item.file_size)}</p></div></div></td>
                    <td className="px-5 py-4"><p className="font-medium text-slate-700">{moduleLabels.get(item.related_module) ?? item.related_module}</p><p className="mt-1 text-xs text-slate-500">Record #{item.related_record_id}</p></td>
                    <td className="px-5 py-4 text-slate-600">{item.category}</td>
                    <td className="px-5 py-4 text-slate-600">{formatDate(item.uploaded_at)}</td>
                    <td className="px-5 py-4"><span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${statusClasses(item.status)}`}>{item.status.replaceAll("_", " ")}</span></td>
                    <td className="px-5 py-4"><div className="flex justify-end gap-1"><button type="button" title="Preview" aria-label={`Preview ${item.document_name}`} disabled={actionId === item.id} onClick={() => setPreviewDocument(item)} className="rounded-lg p-2 text-slate-500 transition hover:bg-indigo-50 hover:text-indigo-700 disabled:opacity-40"><Eye size={16} /></button><button type="button" title="Version history" aria-label={`Version history ${item.document_name}`} disabled={actionId === item.id} onClick={() => setVersionDocument(item)} className="rounded-lg p-2 text-slate-500 transition hover:bg-violet-50 hover:text-violet-700 disabled:opacity-40"><History size={16} /></button><button type="button" title="Download" aria-label={`Download ${item.document_name}`} disabled={actionId === item.id} onClick={() => void handleDownload(item)} className="rounded-lg p-2 text-slate-500 transition hover:bg-blue-50 hover:text-blue-700 disabled:opacity-40"><Download size={16} /></button>{item.status !== "ARCHIVED" && <button type="button" title="Archive" aria-label={`Archive ${item.document_name}`} disabled={actionId === item.id} onClick={() => void handleArchive(item)} className="rounded-lg p-2 text-slate-500 transition hover:bg-amber-50 hover:text-amber-700 disabled:opacity-40"><Archive size={16} /></button>}</div></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {previewDocument && <DocumentPreviewModal title={previewDocument.document_name} filename={previewDocument.original_filename} mimeType={previewDocument.mime_type} endpoint={`/documents/${previewDocument.id}/preview`} onClose={() => setPreviewDocument(null)} />}
      {versionDocument && <DocumentVersionHistory documentId={versionDocument.id} documentName={versionDocument.document_name} onClose={() => setVersionDocument(null)} />}

      {showUpload && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center overflow-y-auto bg-slate-950/50 p-4" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !uploading) setShowUpload(false); }}>
          <div role="dialog" aria-modal="true" aria-labelledby="upload-document-title" className="my-auto w-full max-w-xl rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4"><div><h2 id="upload-document-title" className="text-lg font-bold text-slate-900">Upload document</h2><p className="mt-0.5 text-xs text-slate-500">Attach a file to an existing CRM record.</p></div><button type="button" disabled={uploading} onClick={() => setShowUpload(false)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-40" aria-label="Close upload form"><X size={18} /></button></div>
            <form onSubmit={handleUpload} className="space-y-4 px-6 py-5">
              {formError && <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{formError}</div>}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <label className="block sm:col-span-2"><span className="mb-1.5 block text-sm font-medium text-slate-700">Document name *</span><input required maxLength={200} value={form.document_name} onChange={(event) => setForm((current) => ({ ...current, document_name: event.target.value }))} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" placeholder="e.g. Signed collaboration agreement" /></label>
                <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700">Category *</span><input required maxLength={60} value={form.category} onChange={(event) => setForm((current) => ({ ...current, category: event.target.value }))} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" placeholder="e.g. AGREEMENT" /></label>
                <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700">Related module *</span><select value={form.related_module} onChange={(event) => setForm((current) => ({ ...current, related_module: event.target.value as RelatedModule }))} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100">{MODULES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
                <label className="block sm:col-span-2"><span className="mb-1.5 block text-sm font-medium text-slate-700">Related record ID *</span><input required type="number" min={1} step={1} value={form.related_record_id} onChange={(event) => setForm((current) => ({ ...current, related_record_id: event.target.value }))} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" placeholder="Enter the ID of the selected CRM record" /><span className="mt-1 block text-xs text-slate-400">The server validates that the selected record exists and that your account can use the document library.</span></label>
                <label className="block sm:col-span-2"><span className="mb-1.5 block text-sm font-medium text-slate-700">Description</span><textarea rows={3} maxLength={4000} value={form.description} onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))} className="w-full resize-y rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" placeholder="Optional details about this document" /></label>
                <label className="block sm:col-span-2"><span className="mb-1.5 block text-sm font-medium text-slate-700">File *</span><input required type="file" onChange={(event) => setForm((current) => ({ ...current, file: event.target.files?.[0] ?? null }))} className="block w-full rounded-xl border border-slate-200 p-2 text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-blue-700 hover:file:bg-blue-100" /><span className="mt-1 block text-xs text-slate-400">Maximum file size: 10 MB. Allowed formats are validated by the server.</span></label>
              </div>
              <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><button type="button" disabled={uploading} onClick={() => setShowUpload(false)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50">Cancel</button><button type="submit" disabled={uploading} className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60">{uploading ? <Loader2 size={16} className="animate-spin" /> : <Upload size={16} />}{uploading ? "Uploading…" : "Upload document"}</button></div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
